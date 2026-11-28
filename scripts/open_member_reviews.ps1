$ErrorActionPreference = 'Stop'
$reviewProject = Split-Path -Parent $PSScriptRoot
$reviewPython = Join-Path $reviewProject '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $reviewPython)) { throw 'Set up the project virtual environment first.' }
Push-Location -LiteralPath $reviewProject
try {
    & $reviewPython scripts/start_review.py
    if ($LASTEXITCODE -ne 0) { throw 'The local review service did not start.' }
    & $reviewPython scripts/renew_review.py
    if ($LASTEXITCODE -ne 0) { throw 'The existing approved review connection could not be renewed.' }
    & $reviewPython scripts/prepare_member_reviews.py
    if ($LASTEXITCODE -ne 0) { throw 'Member queues could not be prepared.' }
    Get-Content -LiteralPath (Join-Path $reviewProject 'private\Member_Review_Links.txt')
} finally {
    Pop-Location
}
