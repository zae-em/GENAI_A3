param([switch]$PublicProfile)
$ErrorActionPreference = 'Stop'
$demoRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $demoRoot
$demoRecordFile = Join-Path $demoRoot 'runtime\a4-demo-services.json'
if (Test-Path -LiteralPath $demoRecordFile) {
    $demoRecords = Get-Content -Raw -LiteralPath $demoRecordFile | ConvertFrom-Json
    foreach ($demoRecord in $demoRecords) {
        $demoParent = Get-CimInstance Win32_Process -Filter "ProcessId=$($demoRecord.pid)"
        if ($demoParent -and $demoParent.ExecutablePath -eq $demoRecord.executable) {
            $demoChildren = Get-CimInstance Win32_Process -Filter "ParentProcessId=$($demoRecord.pid)"
            foreach ($demoChild in $demoChildren) {
                if ($demoChild.CommandLine -match 'app.api.main:app|web/streamlit_app.py|app.scheduler.jobs') {
                    Stop-Process -Id $demoChild.ProcessId
                }
            }
            Stop-Process -Id $demoParent.ProcessId -ErrorAction SilentlyContinue
        }
    }
}
$demoPython = Join-Path $demoRoot '.venv\Scripts\python.exe'
if ($PublicProfile) { & $demoPython -m scripts.start_a4_demo --public-profile }
else { & $demoPython -m scripts.start_a4_demo }
if ($LASTEXITCODE -ne 0) { throw 'Demo startup failed; inspect the local logs.' }
