param(
    [switch]$BackendOnly,
    [switch]$FrontendOnly
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")

if (-not $FrontendOnly) {
    Write-Host "=== Ejecutando pruebas automatizadas del backend (pytest) ===" -ForegroundColor Cyan
    Push-Location (Join-Path $RepoRoot "backend")
    try {
        .\.venv\Scripts\python.exe -m pytest -v
    } finally {
        Pop-Location
    }
}

if (-not $BackendOnly) {
    $FrontendPkg = Join-Path $RepoRoot "frontend\package.json"
    if (Test-Path $FrontendPkg) {
        Write-Host "=== Ejecutando pruebas automatizadas del frontend (vitest) ===" -ForegroundColor Cyan
        Push-Location (Join-Path $RepoRoot "frontend")
        try {
            npm test -- --run
        } finally {
            Pop-Location
        }
    }
}
