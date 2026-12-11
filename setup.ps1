$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$root = $PSScriptRoot
$runtime = Join-Path $root 'runtime'
foreach ($d in @('runtime','runtime/temp','runtime/cache','runtime/python','runtime/uv','runtime/state','models','output','logs','engine')) {
    New-Item -ItemType Directory -Force -Path (Join-Path $root $d) | Out-Null
}
$env:TEMP = Join-Path $runtime 'temp'
$env:TMP = $env:TEMP
$env:UV_CACHE_DIR = Join-Path $runtime 'cache'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $runtime 'python'
$env:UV_PYTHON_BIN_DIR = Join-Path $runtime 'bin'
$env:UV_STATE_DIR = Join-Path $runtime 'state'
$env:UV_NO_CONFIG = '1'
$env:UV_NO_MODIFY_PATH = '1'
$env:PYTHONNOUSERSITE = '1'
$uv = Join-Path $runtime 'uv/uv.exe'
if (!(Test-Path -LiteralPath $uv)) {
    $zip = Join-Path $runtime 'temp/uv.zip'
    Invoke-WebRequest -UseBasicParsing -Uri 'https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip' -OutFile $zip
    Expand-Archive -LiteralPath $zip -DestinationPath (Join-Path $runtime 'uv') -Force
    $found = Get-ChildItem -Path (Join-Path $runtime 'uv') -Filter uv.exe -Recurse | Select-Object -First 1
    if (!$found) { throw 'uv.exe missing' }
    if ($found.FullName -ne $uv) { Copy-Item -LiteralPath $found.FullName -Destination $uv }
}
& $uv python install 3.11 --no-bin
if ($LASTEXITCODE) { throw 'Python download failed' }
& $uv venv --managed-python --python 3.11 (Join-Path $runtime 'venv')
if ($LASTEXITCODE) { throw 'Virtual environment creation failed' }
$python = Join-Path $runtime 'venv/Scripts/python.exe'
& $uv pip install --python $python -r (Join-Path $root 'requirements.txt')
if ($LASTEXITCODE) { throw 'Dependency installation failed' }
$models = @{
    'selfie_multiclass_256x256.tflite' = 'https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_multiclass_256x256/float32/latest/selfie_multiclass_256x256.tflite'
    'face_landmarker.task' = 'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task'
    'pose_landmarker_full.task' = 'https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/1/pose_landmarker_full.task'
}
foreach ($name in $models.Keys) {
    $dest = Join-Path $root "models/$name"
    if (!(Test-Path -LiteralPath $dest)) {
        Invoke-WebRequest -UseBasicParsing -Uri $models[$name] -OutFile "$dest.partial"
        Move-Item -LiteralPath "$dest.partial" -Destination $dest -Force
    }
}
& $python (Join-Path $root 'app.py') --check
if ($LASTEXITCODE) { throw 'Runtime or model check failed' }
Write-Host 'Setup complete. Run start.cmd.'
