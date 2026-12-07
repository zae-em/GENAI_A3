$ErrorActionPreference = 'Stop'
$moduleRoot = Split-Path -Parent $PSScriptRoot
$modulePython = Join-Path $moduleRoot '.venv\Scripts\python.exe'
Set-Location -LiteralPath $moduleRoot
Add-Type -TypeDefinition @'
using System.Runtime.InteropServices;
public static class AnchorMemoryModulePower {
    [DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint state);
}
'@
if ([AnchorMemoryModulePower]::SetThreadExecutionState([uint32]2147483649) -eq 0) {
    throw 'Could not request awake time for the memory module'
}
try {
    & $modulePython -X utf8 -m eval.memory_module_bounded run
    if ($LASTEXITCODE -ne 0) { throw 'Memory module capture stopped; preserve saved observations' }
    & $modulePython -X utf8 -m scripts.analyze_memory_module
    if ($LASTEXITCODE -ne 0) { throw 'Memory module analysis failed; inspect the saved evidence' }
}
finally { [void][AnchorMemoryModulePower]::SetThreadExecutionState([uint32]2147483648) }
