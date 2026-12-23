param([ValidateSet('start','flow')][string]$Action = 'start')
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$projectRoot = (Get-Location).Path
$env:PATH = (Join-Path $projectRoot '.venv/Scripts') + ';' + $env:PATH
$env:PREFECT_HOME = Join-Path $projectRoot '.storage/prefect'
$env:PREFECT_SERVER_ANALYTICS_ENABLED = 'false'
$env:PREFECT_API_URL = 'http://127.0.0.1:4200/api'
$env:MLFLOW_DISABLE_AGENT_HINT = '1'
New-Item -ItemType Directory -Force logs | Out-Null
if ($Action -eq 'flow') {
    python -m maroc_connect.flow
} else {
    if (-not (Get-NetTCPConnection -State Listen -LocalPort 5000 -ErrorAction SilentlyContinue)) {
        Start-Process -FilePath (Join-Path $projectRoot '.venv/Scripts/mlflow.exe') -ArgumentList @('server','--host','127.0.0.1','--port','5000','--backend-store-uri','sqlite:///mlflow.db') -WorkingDirectory $projectRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $projectRoot 'logs/mlflow.out.log') -RedirectStandardError (Join-Path $projectRoot 'logs/mlflow.err.log')
    }
    if (-not (Get-NetTCPConnection -State Listen -LocalPort 4200 -ErrorAction SilentlyContinue)) {
        Start-Process -FilePath (Join-Path $projectRoot '.venv/Scripts/prefect.exe') -ArgumentList @('server','start','--host','127.0.0.1') -WorkingDirectory $projectRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $projectRoot 'logs/prefect.out.log') -RedirectStandardError (Join-Path $projectRoot 'logs/prefect.err.log')
    }
    Write-Host 'Services de contrôle demandés : MLflow 5000 et Prefect 4200. Journaux dans logs/.'
}
