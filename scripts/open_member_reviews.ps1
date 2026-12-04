$ErrorActionPreference = 'Stop'
$reviewProject = Split-Path -Parent $PSScriptRoot
$cloudLinks = Join-Path $reviewProject 'private\Cloud_Review_Links.txt'
if (-not (Test-Path -LiteralPath $cloudLinks)) { throw 'Cloud review publication is not configured yet. Do not substitute a temporary laptop tunnel.' }
Get-Content -LiteralPath $cloudLinks
