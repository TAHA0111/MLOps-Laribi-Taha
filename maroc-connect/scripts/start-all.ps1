param([switch]$OpenPages, [switch]$SkipOrange)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$taskProjectRoot = (Get-Location).Path
$taskPython = Join-Path $taskProjectRoot '.venv/Scripts/python.exe'
New-Item -ItemType Directory -Force logs | Out-Null

function Test-LocalPort([int]$Port) {
    $taskSocket = [System.Net.Sockets.TcpClient]::new()
    try { return $taskSocket.ConnectAsync('127.0.0.1', $Port).Wait(500) -and $taskSocket.Connected }
    catch { return $false }
    finally { $taskSocket.Dispose() }
}
function Start-PythonService([int]$Port, [string]$Name, [string[]]$Arguments) {
    if (Test-LocalPort $Port) { Write-Host "$Name : déjà démarré"; return }
    Start-Process -FilePath $taskPython -ArgumentList $Arguments -WorkingDirectory $taskProjectRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $taskProjectRoot "logs/$Name.out.log") -RedirectStandardError (Join-Path $taskProjectRoot "logs/$Name.err.log")
    Write-Host "$Name : démarrage demandé"
}

docker info --format '{{.ServerVersion}}' 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    Start-Process -FilePath 'C:/Program Files/Docker/Docker/Docker Desktop.exe' -WindowStyle Hidden
    Write-Host 'Démarrage de Docker Desktop...'
    $taskDockerReady = $false
    for ($taskAttempt = 0; $taskAttempt -lt 60; $taskAttempt++) {
        Start-Sleep -Seconds 2
        docker info --format '{{.ServerVersion}}' 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { $taskDockerReady = $true; break }
    }
    if (-not $taskDockerReady) { throw 'Docker ne répond pas. Vérifier Docker Desktop.' }
}
docker compose up -d --no-build api web redis node-red
if ($LASTEXITCODE -ne 0) { throw 'Démarrage Docker Compose échoué.' }
& ./scripts/control-services.ps1 start
Start-PythonService 5001 'flask' @('-m','flask','--app','web_flask.app','run','--host','127.0.0.1','--port','5001')

$taskMobileDist = Join-Path $taskProjectRoot 'mobile/dist'
if (-not (Test-Path -LiteralPath (Join-Path $taskMobileDist 'index.html'))) {
    Push-Location mobile
    try { npm.cmd run export; if ($LASTEXITCODE -ne 0) { throw 'Compilation Expo web échouée.' } }
    finally { Pop-Location }
}
Start-PythonService 8082 'expo-web' @('-m','http.server','8082','--bind','127.0.0.1','--directory',('"' + $taskMobileDist + '"'))
Start-PythonService 55001 'h2o-demo' @('scripts/h2o_demo.py')

$env:PREFECT_HOME = Join-Path $taskProjectRoot '.storage/prefect'
$env:PREFECT_API_URL = 'http://127.0.0.1:4200/api'
$env:PREFECT_SERVER_ANALYTICS_ENABLED = 'false'
$taskFlow = Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -match '-m maroc_connect\.flow' }
if (-not $taskFlow) {
    Start-Process -FilePath $taskPython -ArgumentList @('-m','maroc_connect.flow') -WorkingDirectory $taskProjectRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $taskProjectRoot 'logs/flow.out.log') -RedirectStandardError (Join-Path $taskProjectRoot 'logs/flow.err.log')
}

$env:KUBECONFIG = Join-Path $taskProjectRoot 'kubeconfig-local'
if ((kubectl config current-context) -ne 'kind-maroc-connect') { throw 'Contexte Kubernetes dédié introuvable.' }
Write-Host 'Vérification du cluster Kubernetes dédié...'
kubectl -n maroc-connect rollout status deployment/api --timeout=120s
if ($LASTEXITCODE -ne 0) { throw "Le déploiement Kubernetes API n'est pas disponible." }
if (-not (Test-LocalPort 8080)) {
    Start-Process -FilePath (Get-Command kubectl).Source -ArgumentList @('-n','maroc-connect','port-forward','service/api','8080:8000','--address','127.0.0.1') -WorkingDirectory $taskProjectRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $taskProjectRoot 'logs/k8s-forward.out.log') -RedirectStandardError (Join-Path $taskProjectRoot 'logs/k8s-forward.err.log')
}
& ./scripts/knime.ps1 open
$taskOrange = Join-Path (Split-Path $taskProjectRoot -Parent) 'tp8/.venv/Scripts/orange-canvas.exe'
$taskOrangeRunning = Get-CimInstance Win32_Process -Filter "Name='orange-canvas.exe'"
if (-not $SkipOrange -and (Test-Path -LiteralPath $taskOrange) -and -not $taskOrangeRunning) {
    $env:QT_QPA_PLATFORM = 'windows'
    Start-Process -FilePath $taskOrange -ArgumentList @(('"' + (Join-Path $taskProjectRoot 'workflows/maroc-connect.ows') + '"')) -WorkingDirectory $taskProjectRoot -WindowStyle Normal -RedirectStandardOutput (Join-Path $taskProjectRoot 'logs/orange-ui.out.log') -RedirectStandardError (Join-Path $taskProjectRoot 'logs/orange-ui.err.log')
}

$taskInterfaces = @(
    @{name='Tableau de bord Django'; url='http://127.0.0.1:8001/'; probe='http://127.0.0.1:8001/'},
    @{name='API Docker'; url='http://127.0.0.1:8000/ready'; probe='http://127.0.0.1:8000/ready'},
    @{name='MLflow'; url='http://127.0.0.1:5000/'; probe='http://127.0.0.1:5000/'},
    @{name='Prefect'; url='http://127.0.0.1:4200/'; probe='http://127.0.0.1:4200/api/health'},
    @{name='Node-RED'; url='http://127.0.0.1:1880/'; probe='http://127.0.0.1:1880/'},
    @{name='Prototype Flask'; url='http://127.0.0.1:5001/'; probe='http://127.0.0.1:5001/'},
    @{name='Expo web'; url='http://127.0.0.1:8082/'; probe='http://127.0.0.1:8082/'},
    @{name='H2O Flow'; url='http://127.0.0.1:55001/'; probe='http://127.0.0.1:55001/3/Cloud'},
    @{name='API Kubernetes'; url='http://127.0.0.1:8080/ready'; probe='http://127.0.0.1:8080/ready'}
)
$taskResults = foreach ($taskInterface in $taskInterfaces) {
    $taskStatus = 0
    for ($taskAttempt = 0; $taskAttempt -lt 4; $taskAttempt++) {
        try { $taskStatus = [int](Invoke-WebRequest -Uri $taskInterface.probe -UseBasicParsing -TimeoutSec 5).StatusCode; break }
        catch { Start-Sleep -Seconds 2 }
    }
    [pscustomobject]@{name=$taskInterface.name; url=$taskInterface.url; http_status=$taskStatus; available=($taskStatus -eq 200)}
}
[ordered]@{checked_at_utc=[DateTime]::UtcNow.ToString('o'); interfaces=@($taskResults); scope='Services locaux et interfaces de démonstration ; aucun nouvel entraînement principal ni promotion'} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath reports/services-status.json -Encoding utf8
$taskResults | Format-Table -AutoSize
if ($OpenPages) { foreach ($taskInterface in $taskInterfaces) { if (($taskResults | Where-Object name -eq $taskInterface.name).available) { Start-Process $taskInterface.url } } }
if ($taskResults | Where-Object { -not $_.available }) { throw 'Une interface ne répond pas ; voir reports/services-status.json et logs/.' }
Write-Host 'Toutes les interfaces web répondent.'
