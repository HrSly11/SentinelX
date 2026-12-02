param(
    [int]$Port = 8501
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $RepoRoot

Write-Host "[SentinelX AI Engine] Verificando dependencias de Python..." -ForegroundColor Cyan
python -m pip install -q -r "ai_engine\requirements.txt"

Write-Host "[SentinelX AI Engine] Iniciando Streamlit en http://localhost:$Port ..." -ForegroundColor Green
python -m streamlit run "ai_engine\app.py" --server.port $Port
