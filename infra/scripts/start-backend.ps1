param(
    [int]$Port = 8000,
    [switch]$Reload
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$BackendDir = Join-Path $RepoRoot "backend"
$PythonExe = Join-Path $BackendDir ".venv\Scripts\python.exe"

if (-not (Test-Path $PythonExe)) {
    throw "No se encontró el entorno virtual en $PythonExe. Ejecute: python -m venv backend/.venv && backend/.venv/Scripts/pip install -r backend/requirements.txt"
}

Push-Location $BackendDir
try {
    & $PythonExe scripts/wait_for_db.py
    & $PythonExe -m alembic upgrade head
    & $PythonExe scripts/seed.py

    $UvicornArgs = @("-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "$Port")
    if ($Reload) {
        $UvicornArgs += "--reload"
    }
    & $PythonExe @UvicornArgs
} finally {
    Pop-Location
}
