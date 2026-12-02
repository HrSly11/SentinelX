param(
    [ValidateSet("run", "gui", "report")]
    [string]$Mode = "run",
    [int]$UsersSoc = 20,
    [int]$UsersIngest = 12,
    [int]$UsersAi = 8,
    [int]$RampUp = 4,
    [int]$Loops = 5,
    [switch]$OpenBrowser
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$JMeterHome = Join-Path $RepoRoot "infra\jmeter-runtime\apache-jmeter-5.6.3"
$JMeterBat = Join-Path $JMeterHome "bin\jmeter.bat"
$PerfDir = Join-Path $RepoRoot "performance\jmeter"
$PlanFile = Join-Path $PerfDir "SentinelX_LoadTest_Plan.jmx"
$ResultsDir = Join-Path $PerfDir "results"
$JtlFile = Join-Path $ResultsDir "results.jtl"
$SummaryJson = Join-Path $ResultsDir "summary.json"
$ReportDir = Join-Path $PerfDir "report"
$ParserScript = Join-Path $PerfDir "scripts\parse_jtl_summary.py"

if (-not (Test-Path $JMeterBat)) {
    throw "Apache JMeter no esta instalado en $JMeterHome. Descarga apache-jmeter-5.6.3 primero."
}

$env:HEAP = "-Xms512m -Xmx1024m -XX:MaxMetaspaceSize=256m"

if ($Mode -eq "gui") {
    Write-Host "[SentinelX JMeter] Abriendo Apache JMeter 5.6.3 GUI con $PlanFile ..." -ForegroundColor Cyan
    Start-Process -FilePath $JMeterBat -ArgumentList @("-t", "`"$PlanFile`"") -WorkingDirectory $PerfDir
    exit 0
}

if ($Mode -eq "report") {
    $indexHtml = Join-Path $ReportDir "index.html"
    if (-not (Test-Path $indexHtml)) {
        throw "No existe el reporte HTML en $indexHtml. Ejecuta primero -Mode run."
    }
    Write-Host "[SentinelX JMeter] Abriendo Dashboard HTML Oficial: $indexHtml" -ForegroundColor Green
    Start-Process $indexHtml
    exit 0
}

# Mode == run (Non-GUI professional execution + HTML Dashboard generation)
New-Item -ItemType Directory -Force -Path $ResultsDir | Out-Null
if (Test-Path $JtlFile) { Remove-Item $JtlFile -Force }
if (Test-Path $ReportDir) { Remove-Item $ReportDir -Recurse -Force }

Write-Host "[SentinelX JMeter] Ejecutando prueba de carga profesional (SOC=$UsersSoc, Ingest=$UsersIngest, AI=$UsersAi, RampUp=${RampUp}s, Loops=$Loops)..." -ForegroundColor Cyan

Push-Location $PerfDir
try {
    & $JMeterBat `
        -n `
        -t $PlanFile `
        -l $JtlFile `
        -e `
        -o $ReportDir `
        "-JUSERS_SOC=$UsersSoc" `
        "-JUSERS_INGEST=$UsersIngest" `
        "-JUSERS_AI=$UsersAi" `
        "-JRAMP_UP=$RampUp" `
        "-JLOOPS=$Loops" `
        "-Jjmeter.reportgenerator.report_title=SentinelX SOC + Motor IA - Dashboard de Rendimiento (Apache JMeter 5.6.3)"
    if ($LASTEXITCODE -ne 0) {
        throw "JMeter finalizo con codigo de error $LASTEXITCODE"
    }
} finally {
    Pop-Location
}

$PythonExe = Join-Path $RepoRoot "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) { $PythonExe = "python" }
& $PythonExe $ParserScript $JtlFile $SummaryJson
if ($LASTEXITCODE -ne 0) {
    throw "parse_jtl_summary.py finalizo con codigo de error $LASTEXITCODE"
}

Write-Host "[SentinelX JMeter] Dashboard HTML generado en: $ReportDir\index.html" -ForegroundColor Green
if ($OpenBrowser) {
    Start-Process (Join-Path $ReportDir "index.html")
}
