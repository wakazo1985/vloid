param([string]$Source)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$r = $PSScriptRoot
$rt = Join-Path $r 'runtime'
$uv = Join-Path $rt 'uv/uv.exe'
if (!(Test-Path $uv)) { throw 'Run setup.cmd first' }
if (!$Source) { $Source = Read-Host 'Installed VRoid Studio directory (supported 2.14.0 / signed 2.16.0)' }
$Source = (Resolve-Path -LiteralPath $Source).Path
foreach ($d in @('engine','runtime/temp','runtime/cache','runtime/python','runtime/state','runtime/npm-cache','runtime/npm-config','logs')) {
    New-Item -ItemType Directory -Force -Path (Join-Path $r $d) | Out-Null
}
$env:TEMP = Join-Path $rt 'temp'
$env:TMP = $env:TEMP
$env:UV_CACHE_DIR = Join-Path $rt 'cache'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $rt 'python'
$env:UV_STATE_DIR = Join-Path $rt 'state'
$env:UV_PYTHON_BIN_DIR = Join-Path $rt 'bin'
$env:UV_NO_CONFIG = '1'
$env:UV_NO_MODIFY_PATH = '1'
$env:PYTHONNOUSERSITE = '1'
$env:npm_config_cache = Join-Path $rt 'npm-cache'
$env:npm_config_userconfig = Join-Path $rt 'npm-config/user.npmrc'
$env:npm_config_globalconfig = Join-Path $rt 'npm-config/global.npmrc'
$up = Join-Path $r 'engine/VRoid-Character-MCP'
$lab = Join-Path $r 'engine/vroid-lab'
# Pinned to the exact revision that passed roadmap 02 upstream checks.
$sha = 'a7fe1d0945b4691727cfabd7c0915dbaac64025f'
if (Test-Path $up) {
    $record = Join-Path $up 'VLOID_UPSTREAM_COMMIT.txt'
    if (!(Test-Path $record)) { throw 'Existing upstream version unknown. Use a new VLOID folder; existing files have not been changed.' }
    if ((Get-Content -LiteralPath $record -Raw).Trim() -ne $sha) {
        throw 'Existing upstream revision differs from validated revision. Use a new VLOID folder; existing files have not been changed.'
    }
}
if (!(Test-Path $up)) {
    $zip = Join-Path $rt "temp/vroid-$sha.zip"
    Invoke-WebRequest -UseBasicParsing -Uri "https://github.com/froz3ncore/VRoid-Character-MCP/archive/$sha.zip" -OutFile $zip
    Expand-Archive -LiteralPath $zip -DestinationPath (Join-Path $r 'engine') -Force
    Move-Item -LiteralPath (Join-Path $r "engine/VRoid-Character-MCP-$sha") -Destination $up
    Set-Content -LiteralPath (Join-Path $up 'VLOID_UPSTREAM_COMMIT.txt') -Value $sha
}
$node = Join-Path $rt 'node-v22.16.0-win-x64'
if (!(Test-Path (Join-Path $node 'node.exe'))) {
    $zip = Join-Path $rt 'temp/node.zip'
    Invoke-WebRequest -UseBasicParsing -Uri 'https://nodejs.org/dist/v22.16.0/node-v22.16.0-win-x64.zip' -OutFile $zip
    Expand-Archive -LiteralPath $zip -DestinationPath $rt -Force
}
$env:PATH = "$node;$env:PATH"
& $uv venv --managed-python --python 3.11 (Join-Path $up '.venv')
if ($LASTEXITCODE) { throw 'VRoid environment creation failed' }
$py = Join-Path $up '.venv/Scripts/python.exe'
& $uv pip install --python $py -r (Join-Path $up 'requirements.txt')
if ($LASTEXITCODE) { throw 'VRoid dependencies failed' }
Push-Location -LiteralPath $up
try {
    if (Test-Path 'package-lock.json') { & (Join-Path $node 'npm.cmd') ci } else { & (Join-Path $node 'npm.cmd') install }
    if ($LASTEXITCODE) { throw 'Upstream npm installation failed' }
    if (!(Test-Path $lab)) {
        & $py prepare_lab.py --source $Source --lab $lab
        if ($LASTEXITCODE) { throw 'Upstream lab preparation failed' }
    }
    & $py tools/doctor.py --lab $lab
    if ($LASTEXITCODE) { throw 'Upstream doctor check failed' }
} finally { Pop-Location }
Write-Host 'Upstream lab prepared. Native editing and image conversion remain unverified.'
