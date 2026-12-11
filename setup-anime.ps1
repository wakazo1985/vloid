$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$rt = Join-Path $PSScriptRoot 'runtime'
$uv = Join-Path $rt 'uv/uv.exe'
if (!(Test-Path $uv)) { throw 'Run setup.cmd first' }
foreach ($d in @('runtime/temp','runtime/cache','runtime/python','runtime/state','models/huggingface','models/torch')) {
    New-Item -ItemType Directory -Force -Path (Join-Path $PSScriptRoot $d) | Out-Null
}
$env:TEMP = Join-Path $rt 'temp'
$env:TMP = $env:TEMP
$env:UV_CACHE_DIR = Join-Path $rt 'cache'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $rt 'python'
$env:UV_PYTHON_BIN_DIR = Join-Path $rt 'bin'
$env:UV_STATE_DIR = Join-Path $rt 'state'
$env:UV_NO_CONFIG = '1'
$env:UV_NO_MODIFY_PATH = '1'
$env:PYTHONNOUSERSITE = '1'
$env:HF_HOME = Join-Path $PSScriptRoot 'models/huggingface'
$env:TORCH_HOME = Join-Path $PSScriptRoot 'models/torch'
$env:HF_HUB_DISABLE_TELEMETRY = '1'
& $uv python install 3.12 --no-bin
if ($LASTEXITCODE) { throw 'Python 3.12 installation failed' }
& $uv venv --managed-python --python 3.12 (Join-Path $rt 'anime-venv')
if ($LASTEXITCODE) { throw 'Anime environment creation failed' }
$py = Join-Path $rt 'anime-venv/Scripts/python.exe'
& $uv pip install --python $py 'anime-face-detector==0.1.0'
if ($LASTEXITCODE) { throw 'Anime Face Detector install failed' }
& $py (Join-Path $PSScriptRoot 'anime_worker.py') --check
if ($LASTEXITCODE) { throw 'Anime Face Detector model load failed' }
