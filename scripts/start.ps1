$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$pythonExe = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonExe)) { throw 'Create .venv and install the project first. See README.' }
$recordPath = Join-Path $projectRoot 'runtime\services.json'
if (Test-Path -LiteralPath $recordPath) {
    $previousServices = Get-Content -Raw -LiteralPath $recordPath | ConvertFrom-Json
    foreach ($previousService in $previousServices) {
        $previousProcess = Get-Process -Id ([int]$previousService.pid) -ErrorAction SilentlyContinue
        if ($previousProcess -and $previousProcess.Path -eq $pythonExe) {
            throw 'Recorded services are already running. Use scripts/restart.ps1 instead.'
        }
    }
}
& $pythonExe scripts/setup_local.py
& $pythonExe scripts/init_db.py
$services = @(
    @{Name='backend'; Args=@('-m','uvicorn','app.api.main:app','--host','127.0.0.1','--port','8000','--workers','1')},
    @{Name='web'; Args=@('-m','streamlit','run','web/streamlit_app.py','--server.headless','true','--server.address','127.0.0.1','--server.port','8501','--browser.gatherUsageStats','false')},
    @{Name='scheduler'; Args=@('-m','app.scheduler.jobs')}
)
$record = @()
foreach ($service in $services) {
    $outPath = Join-Path $projectRoot ('runtime\' + $service.Name + '.out.log')
    $errPath = Join-Path $projectRoot ('runtime\' + $service.Name + '.err.log')
    $process = Start-Process -FilePath $pythonExe -ArgumentList $service.Args -WorkingDirectory $projectRoot -WindowStyle Hidden -RedirectStandardOutput $outPath -RedirectStandardError $errPath -PassThru
    $record += @{name=$service.Name; pid=$process.Id; executable=$pythonExe; started=$process.StartTime.ToUniversalTime().ToString('o')}
}
$record | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $projectRoot 'runtime\services.json')
Write-Output 'Anchor: http://127.0.0.1:8501 | API: http://127.0.0.1:8000/docs'
