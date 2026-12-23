param([ValidateSet('deploy','forward','scale','rollback','status')][string]$Action = 'status')
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$env:KUBECONFIG = Join-Path (Get-Location) 'kubeconfig-local'
$imageTag = 'local'
$tagLine = Select-String -LiteralPath '.env' -Pattern '^IMAGE_TAG=' -ErrorAction SilentlyContinue
if ($tagLine) { $imageTag = $tagLine.Line.Substring(10).Trim() }
$kind = Join-Path (Split-Path (Get-Location) -Parent) 'tp9/.tools/kind.exe'
if (-not (Test-Path $kind)) { $kind = 'kind' }
function Check-Exit { if ($LASTEXITCODE -ne 0) { throw 'Commande Kubernetes échouée.' } }
switch ($Action) {
    'deploy' {
        $clusters = & $kind get clusters
        if ($clusters -notcontains 'maroc-connect') { & $kind create cluster --name maroc-connect --kubeconfig $env:KUBECONFIG; Check-Exit }
        else { & $kind export kubeconfig --name maroc-connect --kubeconfig $env:KUBECONFIG; Check-Exit }
        & $kind load docker-image "maroc-connect-api:$imageTag" --name maroc-connect; Check-Exit
        kubectl apply -f deploy/k8s/namespace.yaml; Check-Exit
        kubectl -n maroc-connect create secret generic app-secrets --from-env-file=.env --dry-run=client -o yaml | kubectl apply -f -; Check-Exit
        kubectl apply -f deploy/k8s/redis.yaml; Check-Exit
        $apiManifest = (Get-Content -LiteralPath 'deploy/k8s/api.yaml' -Raw).Replace('image: maroc-connect-api:local', "image: maroc-connect-api:$imageTag")
        $apiManifest | kubectl apply -f -; Check-Exit
        kubectl -n maroc-connect rollout status deployment/api --timeout=180s; Check-Exit
    }
    'forward' { kubectl -n maroc-connect port-forward service/api 8080:8000 --address 127.0.0.1 }
    'scale' { kubectl -n maroc-connect scale deployment/api --replicas=3; Check-Exit; kubectl -n maroc-connect rollout status deployment/api --timeout=120s; Check-Exit }
    'rollback' { kubectl -n maroc-connect rollout undo deployment/api; Check-Exit; kubectl -n maroc-connect rollout status deployment/api --timeout=120s; Check-Exit }
    'status' { kubectl -n maroc-connect get deployments,pods,services,hpa,networkpolicies }
}
