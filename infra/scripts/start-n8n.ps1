param(
    [int]$Port = 5678,
    [switch]$ForceBootstrap
)

# Starts the local (non-Docker) n8n runtime and makes the SentinelX workflow operational:
#   1. builds the "SentinelX PostgreSQL" credential from backend/.env (never stored in git),
#   2. imports the workflow (stable id "sentinelx-correlation"),
#   3. publishes it so the Schedule Trigger runs every 15 minutes.
# Re-running is idempotent.

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$RuntimeDir = Join-Path $RepoRoot "infra\n8n-runtime"
$EnvFile = Join-Path $RepoRoot "backend\.env"
$DatabaseUrl = $null

if (Test-Path $EnvFile) {
    Get-Content $EnvFile | ForEach-Object {
        if ($_ -match "^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$") {
            $name = $Matches[1]
            $val = $Matches[2].Trim('"').Trim("'")
            if ($name -in @("SERVICE_API_KEY", "SLACK_WEBHOOK_URL", "LANGFLOW_BASE_URL")) {
                [System.Environment]::SetEnvironmentVariable($name, $val, "Process")
            }
            if ($name -eq "DATABASE_URL") { $DatabaseUrl = $val }
        }
    }
}

$env:N8N_PORT = "$Port"
$env:GENERIC_TIMEZONE = "UTC"
$env:N8N_BLOCK_ENV_ACCESS_IN_NODE = "false"
$env:N8N_DIAGNOSTICS_ENABLED = "false"
$env:N8N_PERSONALIZATION_ENABLED = "false"
$env:NODE_OPTIONS = "--dns-result-order=ipv4first"
$DataDir = Join-Path $RepoRoot "infra\.n8n-data"
New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
$env:N8N_USER_FOLDER = $DataDir
if (-not $env:SENTINELX_API_URL) {
    $env:SENTINELX_API_URL = "http://127.0.0.1:8000"
}

$WorkflowFile = Join-Path $RepoRoot "n8n\workflows\sentinelx-correlation.json"
$WorkflowId = "sentinelx-correlation"
$LocalN8n = Join-Path $RuntimeDir "node_modules\.bin\n8n.cmd"

function Invoke-N8nCli {
    param([string[]]$CliArgs)
    # n8n CLI commands can linger after finishing; bound them and surface failures.
    $out = Join-Path $DataDir "cli.out"
    $err = Join-Path $DataDir "cli.err"
    $p = Start-Process -FilePath $LocalN8n -ArgumentList $CliArgs -NoNewWindow -PassThru `
        -RedirectStandardOutput $out -RedirectStandardError $err
    $null = $p.Handle  # cache the handle so ExitCode is readable after WaitForExit
    if (-not $p.WaitForExit(240000)) { $p.Kill(); throw "n8n CLI timeout: $($CliArgs -join ' ')" }
    $p.WaitForExit()
    if ($null -ne $p.ExitCode -and $p.ExitCode -ne 0) {
        throw "n8n CLI failed ($($p.ExitCode)): $(Get-Content $err -Raw)"
    }
}

function New-PostgresCredentialFile {
    # postgresql+psycopg://user:password@host:port/database
    if (-not $DatabaseUrl -or $DatabaseUrl -notmatch "^postgres(?:ql)?(?:\+\w+)?://([^:]+):([^@]+)@([^:/]+):?(\d*)/(.+)$") {
        Write-Warning "DATABASE_URL not found in backend/.env; the PostgreSQL credential must be created manually in n8n."
        return $null
    }
    $cred = @(@{
        id = "sentinelx-postgres"
        name = "SentinelX PostgreSQL"
        type = "postgres"
        data = @{
            host = $Matches[3]
            port = $(if ($Matches[4]) { [int]$Matches[4] } else { 5432 })
            database = $Matches[5]
            user = [uri]::UnescapeDataString($Matches[1])
            password = [uri]::UnescapeDataString($Matches[2])
            ssl = "disable"
            allowUnauthorizedCerts = $false
            maxConnections = 3
        }
    })
    $file = Join-Path $DataDir "sentinelx-postgres.credential.json"
    $json = ConvertTo-Json -InputObject $cred -Depth 6
    # n8n rejects a UTF-8 BOM, so write without one.
    [System.IO.File]::WriteAllText($file, $json, (New-Object System.Text.UTF8Encoding($false)))
    return $file
}

$BootstrapStamp = Join-Path $DataDir "bootstrap.done"
if (Test-Path $LocalN8n) {
    if ($ForceBootstrap -or -not (Test-Path $BootstrapStamp)) {
        try {
            $credFile = New-PostgresCredentialFile
            if ($credFile) {
                Invoke-N8nCli @("import:credentials", "--input=`"$credFile`"")
                Remove-Item $credFile -Force
            }
            if (Test-Path $WorkflowFile) {
                Invoke-N8nCli @("import:workflow", "--input=`"$WorkflowFile`"")
                Invoke-N8nCli @("publish:workflow", "--id=$WorkflowId")
                Invoke-N8nCli @("execute", "--id=$WorkflowId")
                Set-Content -Path $BootstrapStamp -Value (Get-Date -Format o) -Encoding ascii
                Write-Host "[n8n] Workflow '$WorkflowId' imported, published, and executed."
            }
        } catch {
            Write-Warning "n8n bootstrap incomplete: $_"
        }
    }
    & $LocalN8n start
} else {
    npx n8n start
}
