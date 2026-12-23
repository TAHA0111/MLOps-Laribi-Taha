param([ValidateSet('api','flask','flask-v1','django','mobile','muet')][string]$Service = 'api')
$ErrorActionPreference = 'Stop'
$racineTP = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $racineTP
$pythonTP = Join-Path $racineTP '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonTP)) { throw 'Executer scripts\installer.ps1 avant le lancement.' }
switch ($Service) {
    'api' { Set-Location api; & $pythonTP -m uvicorn api.main:app --host 0.0.0.0 --port 8000 --env-file .env }
    'flask' { & $pythonTP -m flask --app web_flask.app run --port 5000 }
    'flask-v1' { & $pythonTP -m flask --app web_flask.app_v1 run --port 5000 }
    'django' { & $pythonTP web_django\manage.py migrate; & $pythonTP web_django\manage.py runserver 8080 }
    'mobile' { Set-Location app_mobile; npm.cmd run web }
    'muet' { & $pythonTP muet.py }
}
