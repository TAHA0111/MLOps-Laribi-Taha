param([ValidateSet('train','start','stop','check','dvc','ops')][string]$Action = 'check')
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$env:PATH = (Join-Path (Get-Location) '.venv/Scripts') + ';' + $env:PATH
$env:MLFLOW_DISABLE_AGENT_HINT = '1'
switch ($Action) {
    'train' { python -m dvc repro; if ($LASTEXITCODE -ne 0) { throw 'Pipeline échoué.' } }
    'start' { docker compose up --build -d; if ($LASTEXITCODE -ne 0) { throw 'Démarrage échoué.' } }
    'stop' { docker compose down }
    'ops' { & ./scripts/control-services.ps1 start; docker compose up -d node-red; if ($LASTEXITCODE -ne 0) { throw 'Node-RED indisponible.' } }
    'dvc' { python -m dvc repro; python -m dvc push }
    'check' { python -m ruff check src tests web; if ($LASTEXITCODE -ne 0) { throw 'Lint échoué.' }; python -m pytest -q; if ($LASTEXITCODE -ne 0) { throw 'Tests échoués.' } }
}
