$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$r = $PSScriptRoot
$rt = Join-Path $r 'runtime'
$uv = Join-Path $rt 'uv/uv.exe'
if (!(Test-Path $uv)) { throw 'Run setup.cmd first' }
foreach ($d in @('runtime/temp','runtime/cache','runtime/python','runtime/state','runtime/ollama','runtime/ai-home','models/ollama','logs','output')) {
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
$ollama = Join-Path $rt 'ollama/ollama.exe'
if (!(Test-Path $ollama)) {
    $zip = Join-Path $rt 'temp/ollama.zip'
    Invoke-WebRequest -UseBasicParsing -Uri 'https://github.com/ollama/ollama/releases/latest/download/ollama-windows-amd64.zip' -OutFile $zip
    Expand-Archive -LiteralPath $zip -DestinationPath (Join-Path $rt 'ollama') -Force
    if (!(Test-Path $ollama)) { throw 'Ollama executable not found' }
}
& $uv venv --managed-python --python 3.11 (Join-Path $rt 'ai-venv')
if ($LASTEXITCODE) { throw 'AI environment creation failed' }
$py = Join-Path $rt 'ai-venv/Scripts/python.exe'
& $uv pip install --python $py 'pydantic-ai-slim[openai,mcp]==2.80.0' 'Pillow==11.3.0' 'psd-tools==1.27.0' 'scikit-image==0.25.2' 'jsonschema==4.25.1' 'psutil==7.2.2'
if ($LASTEXITCODE) { throw 'AI dependencies failed' }
& (Join-Path $r 'setup-vrm-check.ps1')
if ($LASTEXITCODE) { throw 'VRM validation setup failed' }
& $py (Join-Path $r 'auto_generate.py') --setup
if ($LASTEXITCODE) { throw 'Local AI setup failed' }
