param(
    [int]$Port = 7860
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$BackendDir = Join-Path $RepoRoot "backend"
$PythonExe = Join-Path $BackendDir ".venv\Scripts\python.exe"

Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | ForEach-Object {
    Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue
}

Push-Location $BackendDir
try {
    & $PythonExe -m uvicorn scripts.integrations_server:app --host 0.0.0.0 --port "$Port"
} finally {
    Pop-Location
}
