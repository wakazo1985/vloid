$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$r = $PSScriptRoot
$rt = Join-Path $r 'runtime'
$uv = Join-Path $rt 'uv/uv.exe'
if (!(Test-Path $uv)) { throw 'Run setup.cmd first' }
foreach ($d in @('engine','models/huggingface','models/torch','runtime/temp','runtime/cache','runtime/python','runtime/state','logs','output')) {
    New-Item -ItemType Directory -Force -Path (Join-Path $r $d) | Out-Null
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
$env:HF_HOME = Join-Path $r 'models/huggingface'
$env:TORCH_HOME = Join-Path $r 'models/torch'
$env:HF_HUB_DISABLE_TELEMETRY = '1'
$env:XDG_CACHE_HOME = Join-Path $rt 'cache'
$up = Join-Path $r 'engine/see-through'
if (!(Test-Path $up)) {
    $sha = (Invoke-RestMethod -Uri 'https://api.github.com/repos/shitagaki-lab/see-through/commits/main').sha
    if ($sha -notmatch '^[0-9a-f]{40}$') { throw 'Cannot resolve upstream commit' }
    $zip = Join-Path $rt "temp/see-through-$sha.zip"
    Invoke-WebRequest -UseBasicParsing -Uri "https://github.com/shitagaki-lab/see-through/archive/$sha.zip" -OutFile $zip
    Expand-Archive -LiteralPath $zip -DestinationPath (Join-Path $r 'engine') -Force
    Move-Item -LiteralPath (Join-Path $r "engine/see-through-$sha") -Destination $up
    Set-Content -LiteralPath (Join-Path $up 'VLOID_UPSTREAM_COMMIT.txt') -Value $sha
}
& $uv python install 3.12 --no-bin
if ($LASTEXITCODE) { throw 'Python installation failed' }
& $uv venv --managed-python --python 3.12 (Join-Path $rt 'seethrough-venv')
if ($LASTEXITCODE) { throw 'Environment creation failed' }
$py = Join-Path $rt 'seethrough-venv/Scripts/python.exe'
& $uv pip install --python $py 'torch==2.8.0+cu128' 'torchvision==0.23.0+cu128' 'torchaudio==2.8.0+cu128' --index-url https://download.pytorch.org/whl/cu128
if ($LASTEXITCODE) { throw 'CUDA PyTorch installation failed' }
Push-Location -LiteralPath $up
try {
    & $uv pip install --python $py -r requirements.txt
    if ($LASTEXITCODE) { throw 'Upstream dependencies failed' }
    if (!(Test-Path 'assets')) { Copy-Item -LiteralPath 'common/assets' -Destination 'assets' -Recurse }
    & $py -c "import torch; assert torch.cuda.is_available(), 'CUDA unavailable'; print(torch.cuda.get_device_name(0))"
    if ($LASTEXITCODE) { throw 'CUDA check failed' }
    & $py inference/scripts/inference_psd.py --help
    if ($LASTEXITCODE) { throw 'Upstream CLI check failed' }
} finally { Pop-Location }
Write-Host 'See-through installed. Model weights download on first inference.'
