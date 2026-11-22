$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$recordPath = Join-Path $projectRoot 'runtime\services.json'
$expectedExe = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (Test-Path -LiteralPath $recordPath) {
    $records = Get-Content -Raw -LiteralPath $recordPath | ConvertFrom-Json
    foreach ($record in $records) {
        $serviceProcess = Get-Process -Id ([int]$record.pid) -ErrorAction SilentlyContinue
        if (-not $serviceProcess) { continue }
        $expectedStart = [datetime]::Parse($record.started).ToUniversalTime()
        $sameStart = [math]::Abs(($serviceProcess.StartTime.ToUniversalTime() - $expectedStart).TotalSeconds) -lt 2
        if ($serviceProcess.Path -ne $expectedExe -or -not $sameStart) {
            throw "Process identity changed for $($record.name). Refusing to stop an unrelated process."
        }
        $snapshot = @(Get-CimInstance Win32_Process)
        $ownedIds = @([int]$record.pid)
        do {
            $children = @($snapshot | Where-Object { $_.ParentProcessId -in $ownedIds -and $_.ProcessId -notin $ownedIds })
            $ownedIds += @($children | ForEach-Object { [int]$_.ProcessId })
        } while ($children.Count -gt 0)
        foreach ($ownedId in ($ownedIds | Sort-Object -Descending)) {
            Stop-Process -Id $ownedId -ErrorAction SilentlyContinue
        }
    }
}
& (Join-Path $PSScriptRoot 'start.ps1')
