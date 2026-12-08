param()
$ErrorActionPreference = 'Stop'
$pilotRoot = Split-Path -Parent $PSScriptRoot
$pilotPython = Join-Path $pilotRoot '.venv\Scripts\python.exe'
Set-Location -LiteralPath $pilotRoot
foreach ($pilotStage in @('faithful', 'history', 'memory')) {
    Write-Output "Resuming frozen publication pilot stage: $pilotStage"
    & $pilotPython -m research.pilot_v1.study --stage $pilotStage
    if ($LASTEXITCODE -ne 0) { throw "Pilot stage failed: $pilotStage. Preserve its existing rows." }
}
& $pilotPython -m research.pilot_v1.verify_capture --results-dir 'results/publication/pilot_v1'
if ($LASTEXITCODE -ne 0) { throw 'Capture consistency check failed' }
& $pilotPython -m research.pilot_v1.analyze
if ($LASTEXITCODE -ne 0) { throw 'Pilot scoring failed' }
& $pilotPython -m research.pilot_v1.compare --results-dir 'results/publication/pilot_v1'
if ($LASTEXITCODE -ne 0) { throw 'Paired exploratory analysis failed' }
