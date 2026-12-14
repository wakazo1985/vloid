$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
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
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
function Stage([string]$Message) {
    $line = "[{0}] {1}" -f [DateTimeOffset]::UtcNow.ToString('o'),$Message
    Write-Host $line
    Add-Content -LiteralPath (Join-Path $r 'logs/setup-ai.log') -Value $line -Encoding UTF8
}
$ollama = Join-Path $rt 'ollama/ollama.exe'
if (!(Test-Path $ollama)) {
    $zip = Join-Path $rt 'temp/ollama-v0.40.22.zip'
    $partial = "$zip.partial"
    $digest = '8c07d3b7cdc20d8d5a5e129b44f2001e1bd55a06623c448ddcfa91673103f0a8'
    $url = 'https://github.com/ollama/ollama/releases/download/v0.40.22/ollama-windows-amd64.zip'
    if ((Test-Path -LiteralPath $zip) -and (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToLowerInvariant() -ne $digest) {
        Remove-Item -LiteralPath $zip
    }
    if (!(Test-Path -LiteralPath $zip)) {
        Stage 'Ollama download start (v0.40.22, 1770695005 bytes)'
        & curl.exe --fail --location --retry 2 --connect-timeout 30 --max-time 900 --show-error --output $partial $url
        if ($LASTEXITCODE) { throw "Ollama download failed ($LASTEXITCODE)" }
        Stage 'Ollama download complete; checking size and SHA256'
        if ((Get-Item -LiteralPath $partial).Length -ne 1770695005 -or (Get-FileHash -LiteralPath $partial -Algorithm SHA256).Hash.ToLowerInvariant() -ne $digest) {
            throw 'Ollama archive integrity check failed'
        }
        Move-Item -LiteralPath $partial -Destination $zip -Force
    }
    Stage 'Ollama extraction start'
    $staging = Join-Path $rt ('temp/ollama-extract-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $staging | Out-Null
    try {
        & tar.exe -xf $zip -C $staging
        if ($LASTEXITCODE) { throw "Ollama archive extraction failed ($LASTEXITCODE)" }
        if (!(Test-Path -LiteralPath (Join-Path $staging 'ollama.exe'))) { throw 'Ollama executable not found in verified archive' }
        $dest = Join-Path $rt 'ollama'
        if (Test-Path -LiteralPath $dest) {
            if (@(Get-ChildItem -LiteralPath $dest -Force).Count -eq 0) { Remove-Item -LiteralPath $dest }
            else { Move-Item -LiteralPath $dest -Destination (Join-Path $rt ('ollama-incomplete-' + [guid]::NewGuid().ToString('N'))) }
        }
        Move-Item -LiteralPath $staging -Destination $dest
        Stage 'Ollama extraction complete'
        Remove-Item -LiteralPath $zip
    } finally {
        if (Test-Path -LiteralPath $staging) { Remove-Item -LiteralPath $staging -Recurse -Force }
    }
} else { Stage 'Existing local Ollama executable retained' }
Stage 'Ollama version check'
& $ollama --version
if ($LASTEXITCODE) { throw 'Ollama executable check failed' }
Stage 'AI Python environment creation start'
& $uv venv --managed-python --python 3.11 (Join-Path $rt 'ai-venv')
if ($LASTEXITCODE) { throw 'AI environment creation failed' }
$py = Join-Path $rt 'ai-venv/Scripts/python.exe'
Stage 'AI dependency install start'
& $uv pip install --python $py 'pydantic-ai-slim[openai,mcp]==2.80.0' 'Pillow==11.3.0' 'psd-tools==1.27.0' 'scikit-image==0.25.2' 'jsonschema==4.25.1' 'psutil==7.2.2'
if ($LASTEXITCODE) { throw 'AI dependencies failed' }
Stage 'AI dependency import and MCP constructor check'
& $py (Join-Path $r 'auto_generate.py') --check-imports
if ($LASTEXITCODE) { throw 'AI dependency import check failed' }
Stage 'VRM validation runtime setup start'
& (Join-Path $r 'setup-vrm-check.ps1')
if ($LASTEXITCODE) { throw 'VRM validation setup failed' }
Stage 'Qwen3-VL 8B local model pull start'
& $py (Join-Path $r 'auto_generate.py') --setup
if ($LASTEXITCODE) { throw 'Local AI setup failed' }

Stage 'AI setup completed'
