param([Parameter(Mandatory=$true)][int]$WaitForProcess)
$ErrorActionPreference = 'Stop'
$evaluationRoot = Split-Path -Parent $PSScriptRoot
$evaluationPython = Join-Path $evaluationRoot '.venv\Scripts\python.exe'
$queueState = Join-Path $evaluationRoot 'runtime\retained-development-queue.json'
Set-Location -LiteralPath $evaluationRoot
function Write-QueueState([string]$Phase, [string]$Detail) {
    @{ phase=$Phase; detail=$Detail; checked_at=[DateTimeOffset]::UtcNow.ToString('o');
       waiting_for_process=$WaitForProcess; held_out_study=$false } |
        ConvertTo-Json | Set-Content -LiteralPath $queueState -Encoding utf8
}
function Invoke-EvaluationPython([string[]]$CommandArguments) {
    & $evaluationPython -X utf8 @CommandArguments
    if ($LASTEXITCODE -ne 0) { throw ('Stopped: python '+($CommandArguments -join ' ')) }
}
Add-Type -TypeDefinition @'
using System.Runtime.InteropServices;
public static class AnchorRetainedQueuePower {
    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern uint SetThreadExecutionState(uint state);
}
'@
if ([AnchorRetainedQueuePower]::SetThreadExecutionState([uint32]2147483649) -eq 0) {
    throw 'Could not keep the local evaluation awake.'
}
try {
    Write-QueueState 'waiting' 'Existing full-history candidates retain priority; no concurrent inference.'
    while (Get-Process -Id $WaitForProcess -ErrorAction SilentlyContinue) { Start-Sleep -Seconds 15 }
    Invoke-EvaluationPython -CommandArguments @('-m','scripts.report_timed_development','--require-available-complete')
    Write-QueueState 'development_calibration' 'Accepted development data only; no model-gate waiver or held-out pilot.'
    Invoke-EvaluationPython -CommandArguments @('-m','eval.retained_development','run')
    Invoke-EvaluationPython -CommandArguments @('-m','scripts.update_knowledge')
    Write-QueueState 'completed' 'Registered development calibration completed; document verification and packaging follow separately.'
}
catch {
    Write-QueueState 'failed' $_.Exception.Message
    throw
}
finally {
    [void][AnchorRetainedQueuePower]::SetThreadExecutionState([uint32]2147483648)
}
