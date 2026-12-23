param([string]$SdkRoot = 'C:\Android\Sdk', [switch]$SkipWebExport, [switch]$DebugEmulator)
$ErrorActionPreference = 'Stop'
$mobile = Split-Path $PSScriptRoot -Parent
$project = Split-Path $mobile -Parent
$work = Join-Path $project 'tmp/mobile-android'
$buildTools = Join-Path $SdkRoot 'build-tools/36.0.0'
$androidJar = Join-Path $SdkRoot 'platforms/android-36/android.jar'
$source = Join-Path $mobile 'android-app'
$output = Join-Path $project 'output/mobile'
New-Item -ItemType Directory -Force $work,$output | Out-Null

function Assert-Exit([string]$Operation) {
    if ($LASTEXITCODE -ne 0) { throw "$Operation a échoué (code $LASTEXITCODE)." }
}
if (-not (Test-Path $androidJar)) { throw "SDK Android 36 introuvable : $androidJar" }
if (-not $SkipWebExport) {
    Push-Location $mobile
    try { npm.cmd run export; Assert-Exit 'Export Expo Web' } finally { Pop-Location }
}

# Every build gets a private work directory so old assets cannot survive a rebuild.
$job = Join-Path $work ('build-' + [Guid]::NewGuid().ToString('N'))
$classes = Join-Path $job 'classes'
$dex = Join-Path $job 'dex'
$assets = Join-Path $job 'assets'
$web = Join-Path $assets 'web'
New-Item -ItemType Directory -Force $classes,$dex,$web | Out-Null
Copy-Item -Path (Join-Path $mobile 'dist/*') -Destination $web -Recurse -Force
# Compile Android resources and Java activity against the installed platform.
$compiled = Join-Path $job 'resources.zip'
$unsigned = Join-Path $job 'unsigned.apk'
$aligned = Join-Path $job 'aligned.apk'
$manifest = Join-Path $source 'AndroidManifest.xml'
if ($DebugEmulator) {
    $manifestText = (Get-Content -LiteralPath $manifest -Raw).Replace('<application ', '<application android:debuggable="true" ')
    $manifest = Join-Path $job 'AndroidManifest.xml'
    [System.IO.File]::WriteAllText($manifest, $manifestText, [System.Text.UTF8Encoding]::new($false))
}
& (Join-Path $buildTools 'aapt2.exe') compile --dir (Join-Path $source 'res') -o $compiled
Assert-Exit 'Compilation des ressources'
& (Join-Path $buildTools 'aapt2.exe') link -o $unsigned -I $androidJar --manifest $manifest $compiled
Assert-Exit 'Assemblage des ressources'
$javaFiles = @(Get-ChildItem -LiteralPath (Join-Path $source 'src') -Recurse -Filter '*.java' | Select-Object -ExpandProperty FullName)
& javac -encoding UTF-8 -source 8 -target 8 -bootclasspath $androidJar -d $classes @javaFiles
Assert-Exit 'Compilation Java'
$classFiles = @(Get-ChildItem -LiteralPath $classes -Filter '*.class' -Recurse | Select-Object -ExpandProperty FullName)
& (Join-Path $buildTools 'd8.bat') --release --min-api 26 --lib $androidJar --output $dex @classFiles
Assert-Exit 'Compilation DEX'
# Windows aapt2 writes backslashes for nested assets. Android expects slashes
# inside the APK ZIP. Insert DEX and web files explicitly with POSIX ZIP paths.
Add-Type -AssemblyName System.IO.Compression.FileSystem
$archive = [System.IO.Compression.ZipFile]::Open($unsigned, [System.IO.Compression.ZipArchiveMode]::Update)
try {
    [void][System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($archive, (Join-Path $dex 'classes.dex'), 'classes.dex')
    foreach ($file in Get-ChildItem -LiteralPath $assets -Recurse -File) {
        $relative = $file.FullName.Substring($assets.Length + 1).Replace('\','/')
        [void][System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($archive, $file.FullName, ('assets/' + $relative))
    }
} finally { $archive.Dispose() }
& (Join-Path $buildTools 'zipalign.exe') -p -f 4 $unsigned $aligned
Assert-Exit 'Alignement APK'

# Local development signature. The key is outside the deliverable and is reused.
$keyStore = Join-Path $work 'local-debug.keystore'
if (-not (Test-Path $keyStore)) {
    & keytool -genkeypair -keystore $keyStore -storepass android -keypass android -alias androiddebugkey -keyalg RSA -keysize 2048 -validity 10000 -dname 'CN=Maroc Connect Demo,O=Local Android Development,C=MA'
    Assert-Exit 'Création de la clé locale'
}
$final = Join-Path $output 'Maroc_Connect.apk'
if ($DebugEmulator) { $final = Join-Path $work 'Maroc_Connect_debug.apk' }
$signed = Join-Path $job 'Maroc_Connect.apk'
& (Join-Path $buildTools 'apksigner.bat') sign --ks $keyStore --ks-key-alias androiddebugkey --ks-pass pass:android --key-pass pass:android --out $signed $aligned
Assert-Exit 'Signature APK'
& (Join-Path $buildTools 'apksigner.bat') verify --verbose $signed
Assert-Exit 'Vérification de signature APK'
& (Join-Path $buildTools 'zipalign.exe') -c -p 4 $signed
Assert-Exit 'Vérification alignement APK'
Copy-Item -LiteralPath $signed -Destination $final -Force
Write-Output "APK prêt : $final"

