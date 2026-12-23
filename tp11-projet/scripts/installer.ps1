$ErrorActionPreference = 'Stop'
$racineTP = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $racineTP
if (-not (Test-Path '.venv\Scripts\python.exe')) { python -m venv .venv }
& '.\.venv\Scripts\python.exe' -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Installation Python echouee.' }
if (-not (Test-Path 'api\.env')) { Copy-Item 'api\.env.example' 'api\.env' }
& '.\.venv\Scripts\python.exe' web_django\manage.py migrate
if ($LASTEXITCODE -ne 0) { throw 'Migration Django echouee.' }
Push-Location app_mobile
try { npm.cmd ci; if ($LASTEXITCODE -ne 0) { throw 'Installation npm echouee.' } }
finally { Pop-Location }
Write-Host 'Installation terminee. Voir README.md pour les lancements et le compte administrateur.'
