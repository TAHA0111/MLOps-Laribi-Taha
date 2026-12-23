param([switch]$Install)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (-not (Test-Path '.env')) {
    $apiBytes = New-Object byte[] 32
    $djangoBytes = New-Object byte[] 48
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($apiBytes)
    $rng.GetBytes($djangoBytes)
    $rng.Dispose()
    $apiSecret = [Convert]::ToBase64String($apiBytes)
    $djangoSecret = [Convert]::ToBase64String($djangoBytes)
    @("API_KEY=$apiSecret", "DJANGO_SECRET_KEY=$djangoSecret", 'IMAGE_TAG=local') | Set-Content -LiteralPath '.env' -Encoding ascii
    Write-Host 'Secrets locaux générés dans .env (ignoré par Git).'
}
if ($Install) {
    if (-not (Test-Path '.venv/Scripts/python.exe')) { python -m venv .venv }
    & .venv/Scripts/python.exe -m pip install uv==0.9.17
    & .venv/Scripts/python.exe -m uv sync --frozen --extra train --extra ops --extra web --extra dev
    if ($LASTEXITCODE -ne 0) { throw 'Installation échouée.' }
}
Write-Host 'Prêt : voir README.md pour entraîner et démarrer les services.'
