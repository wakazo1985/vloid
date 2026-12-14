$ErrorActionPreference = 'Stop'
$r = $PSScriptRoot
$rt = Join-Path $r 'runtime'
$node = Join-Path $rt 'node-v22.16.0-win-x64'
if (!(Test-Path (Join-Path $node 'node.exe'))) { throw 'VRoid setup must prepare portable Node first' }
$dest = Join-Path $rt 'vrm-check'
foreach ($d in @($dest,(Join-Path $rt 'npm-cache'),(Join-Path $rt 'npm-config'),(Join-Path $rt 'temp'))) {
    New-Item -ItemType Directory -Force -Path $d | Out-Null
}
$env:PATH = "$node;$env:PATH"
$env:npm_config_cache = Join-Path $rt 'npm-cache'
$env:npm_config_userconfig = Join-Path $rt 'npm-config/user.npmrc'
$env:npm_config_globalconfig = Join-Path $rt 'npm-config/global.npmrc'
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $dest 'browsers'
$env:TEMP = Join-Path $rt 'temp'
$env:TMP = $env:TEMP
foreach ($name in @('vrm-runtime-check.mjs','vrm-expression-check.mjs','vrm-rig-check.mjs','vrm-spring-check.mjs','vrm-mesh-check.mjs','vrm-streaming-check.mjs')) {
    Copy-Item -LiteralPath (Join-Path $r $name) -Destination $dest -Force
}
Push-Location $dest
try {
    & (Join-Path $node 'npm.cmd') install --no-audit --no-fund --save-exact three@0.186.0 '@pixiv/three-vrm@3.6.1' playwright@1.56.1 three-mesh-bvh@0.9.8
    if ($LASTEXITCODE) { throw 'VRM runtime npm install failed' }
    & (Join-Path $node 'node.exe') (Join-Path $dest 'node_modules/playwright/cli.js') install chromium
    if ($LASTEXITCODE) { throw 'Local Chromium download failed' }
} finally { Pop-Location }
