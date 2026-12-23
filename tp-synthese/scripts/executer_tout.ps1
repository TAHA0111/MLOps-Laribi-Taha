# Redemarrage propre du serveur MLflow + execution complete des phases A a D.
# Les sorties de terminal sont capturees dans captures/ pour le compte rendu.

$ErrorActionPreference = "Continue"
$proj = "C:\Users\Nitro V 15\Documents\9raya\s9\MLops\projet-medicaments"
$py = "$proj\.venv\Scripts\python.exe"
$mlflow = "$proj\.venv\Scripts\mlflow.exe"
$env:PYTHONIOENCODING = "utf-8"

New-Item -ItemType Directory -Force -Path "$proj\captures" | Out-Null

function Run-Capture($fichier, $bloc) {
    Write-Host "`n########## $fichier ##########" -ForegroundColor Cyan
    & $bloc 2>&1 | Where-Object { $_ -notmatch "INFO mlflow|WARNING mlflow|UserWarning|warnings.warn|^  warnings" } | Tee-Object -FilePath "$proj\captures\$fichier"
    Write-Host "### code de sortie : $LASTEXITCODE" -ForegroundColor Yellow
    Add-Content -Path "$proj\captures\$fichier" -Value "`n### code de sortie : $LASTEXITCODE"
}

# ---------------------------------------------------------------- 0. arret
# On arrete le serveur MLflow (parent + workers uvicorn orphelins) puis on
# purge la base SQLite et les artefacts pour repartir d'un historique propre.
Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty OwningProcess -Unique | ForEach-Object {
        Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue
    }
Get-CimInstance Win32_Process | Where-Object {
    $_.CommandLine -like "*spawn_main*" -or $_.CommandLine -like "*mlflow*server*"
} | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Get-Process -Name mlflow -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Seconds 6
Remove-Item -Force "$proj\mlflow.db" -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force "$proj\mlartifacts" -ErrorAction SilentlyContinue
Remove-Item -Force "$proj\mlflow_server.log","$proj\mlflow_server.err" -ErrorAction SilentlyContinue
if (Test-Path "$proj\mlflow.db") { Write-Host "ATTENTION : mlflow.db n'a pas pu etre supprime" -ForegroundColor Red } else { Write-Host "base mlflow.db purgee" -ForegroundColor Green }

# ---------------------------------------------------------------- 1. serveur
Start-Process -FilePath $mlflow -ArgumentList "server","--host","127.0.0.1","--port","5000","--backend-store-uri","sqlite:///mlflow.db","--default-artifact-root","./mlartifacts" -WorkingDirectory $proj -RedirectStandardOutput "$proj\mlflow_server.log" -RedirectStandardError "$proj\mlflow_server.err" -WindowStyle Hidden
Start-Sleep -Seconds 15
$ok = $false
for ($i=0; $i -lt 20; $i++) {
    try { $r = Invoke-WebRequest -Uri "http://127.0.0.1:5000" -UseBasicParsing -TimeoutSec 10; $ok = $true; break } catch { Start-Sleep -Seconds 3 }
}
if (-not $ok) { Write-Host "LE SERVEUR MLFLOW N'A PAS DEMARRE" -ForegroundColor Red; exit 1 }
Write-Host "Serveur MLflow pret : http://127.0.0.1:5000" -ForegroundColor Green

# ---------------------------------------------------------------- 2. Phase A
Run-Capture "01_exploration.txt" { & $py "src\explorer.py" }

# ---------------------------------------------------------------- 3. Phase B
Run-Capture "02_comparaison.txt" { & $py "src\comparer.py" }

# ---------------------------------------------------------------- 4. Phase C
# 4a. pipeline accepte (boosting) : cree la version 1 du registre
Write-Host "`n########## 03_pipeline_accepte_hgb.txt ##########" -ForegroundColor Cyan
& $py "pipeline.py" 2>&1 | Where-Object { $_ -notmatch "INFO mlflow|WARNING mlflow|UserWarning|warnings.warn|^  warnings" } | Tee-Object -FilePath "$proj\captures\03_pipeline_accepte_hgb.txt"
Add-Content -Path "$proj\captures\03_pipeline_accepte_hgb.txt" -Value "`n### code de sortie : $LASTEXITCODE"

# 4b. algorithme plus simple : cree la version 2 du registre
(Get-Content "$proj\params.yaml" -Raw) -replace "algorithme: hgb", "algorithme: arbre" | Set-Content "$proj\params.yaml" -Encoding UTF8
Run-Capture "04_pipeline_accepte_arbre.txt" { & $py "pipeline.py" }

# 4c. algorithme faible -> REFUS
(Get-Content "$proj\params.yaml" -Raw) -replace "algorithme: arbre", "algorithme: gnb" | Set-Content "$proj\params.yaml" -Encoding UTF8
Run-Capture "05_pipeline_refuse_gnb.txt" { & $py "pipeline.py" }
(Get-Content "$proj\params.yaml" -Raw) -replace "algorithme: gnb", "algorithme: hgb" | Set-Content "$proj\params.yaml" -Encoding UTF8

# 4d. mlflow run : le pipeline est relance par MLflow, pas par python
$env:MLFLOW_TRACKING_URI = "http://127.0.0.1:5000"
$env:VIRTUAL_ENV = "$proj\.venv"
$env:PATH = "$proj\.venv\Scripts;" + $env:PATH
Run-Capture "06_mlflow_run.txt" { mlflow run . --env-manager local --experiment-name medicaments-pipeline -P algorithme=hgb -P seuil=0.75 }

# ---------------------------------------------------------------- 5. Phase D
Run-Capture "07_registre.txt" { & $py "src\registre.py" }

Write-Host "`nTOUT EST TERMINE" -ForegroundColor Green
