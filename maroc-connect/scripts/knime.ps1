param([ValidateSet('open','run','export')][string]$Action = 'open')
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$taskProject = (Get-Location).Path
$taskKnimeHome = Join-Path $taskProject '.storage/tools/knime-5.8.5/knime_5.8.5'
if ($env:KNIME_HOME) { $taskKnimeHome = $env:KNIME_HOME }
if (-not (Test-Path -LiteralPath (Join-Path $taskKnimeHome 'knime.exe'))) {
    throw 'KNIME absent. Installer KNIME 5.8.5 ou définir KNIME_HOME vers son dossier.'
}
$taskWorkflow = Join-Path $taskProject 'workflows/knime/MarocConnect'
$taskGuiWorkspace = Join-Path $taskProject '.storage/knime-gui'
$taskGuiRunning = Get-CimInstance Win32_Process -Filter "Name='knime.exe'" | Where-Object { $_.CommandLine -like ('*' + $taskGuiWorkspace + '*') }
switch ($Action) {
    'open' {
        if ($taskGuiRunning) { Write-Host 'KNIME est déjà ouvert : sélectionner MarocConnect.'; return }
        Start-Process -FilePath (Join-Path $taskKnimeHome 'knime.exe') -ArgumentList @('-data',('"' + $taskGuiWorkspace + '"'),'-nosplash') -WorkingDirectory $taskKnimeHome -WindowStyle Normal
    }
    'run' {
        if ($taskGuiRunning) { throw "Fermer l'interface KNIME avant une nouvelle exécution batch pour éviter un conflit de configuration." }
        & (Join-Path $taskKnimeHome 'knimec.exe') -nosplash -consoleLog -application org.knime.product.KNIME_BATCH_APPLICATION -data (Join-Path $taskProject '.storage/knime-batch') "-workflowDir=$taskWorkflow" -reset
        if ($LASTEXITCODE -ne 0) { throw 'Exécution KNIME échouée.' }
        & ./.venv/Scripts/python.exe ./scripts/validate_knime.py
        if ($LASTEXITCODE -ne 0) { throw 'Validation des sorties KNIME échouée.' }
    }
    'export' {
        & ./.venv/Scripts/python.exe -c "from pathlib import Path; import zipfile; root=Path('workflows/knime/MarocConnect'); out=Path('workflows/maroc-connect.knwf'); z=zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED); [z.write(p,Path('MarocConnect')/p.relative_to(root)) for p in root.rglob('*') if p.is_file() and '.artifacts' not in p.parts and p.name!='.lock']; z.close(); print(out)"
        if ($LASTEXITCODE -ne 0) { throw 'Export KNIME échoué.' }
    }
}
