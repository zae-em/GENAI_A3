$ErrorActionPreference = 'Stop'
$evaluationRoot = Split-Path -Parent $PSScriptRoot
$evaluationPython = Join-Path $evaluationRoot '.venv\Scripts\python.exe'
Set-Location -LiteralPath $evaluationRoot
Add-Type -TypeDefinition @'
using System.Runtime.InteropServices;
public static class AnchorEvaluationPower {
    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern uint SetThreadExecutionState(uint state);
}
'@
if ([AnchorEvaluationPower]::SetThreadExecutionState([uint32]2147483649) -eq 0) {
    throw 'Could not keep the local evaluation awake.'
}
try {
    & $evaluationPython -X utf8 -m eval.development_author_format run --model qwen
    if ($LASTEXITCODE -ne 0) { throw 'Qwen development stopped; inspect the saved error.' }
    & $evaluationPython -X utf8 -m eval.development_author_format run --model alif
    if ($LASTEXITCODE -ne 0) { throw 'Alif development stopped; inspect the saved error.' }
    & $evaluationPython -X utf8 -m scripts.report_timed_development --require-available-complete
    if ($LASTEXITCODE -ne 0) { throw 'Development coverage is incomplete.' }
    & $evaluationPython -X utf8 -m scripts.update_knowledge
    if ($LASTEXITCODE -ne 0) { throw 'Knowledge snapshot could not be refreshed.' }
}
finally {
    [void][AnchorEvaluationPower]::SetThreadExecutionState([uint32]2147483648)
}
