$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
foreach ($script in @('setup.ps1','setup-anime.ps1','setup-seethrough.ps1','setup-vroid.ps1','setup-ai.ps1')) {
    Write-Host "=== $script ==="
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot $script)
    if ($LASTEXITCODE) { throw "$script failed" }
}
Write-Host 'All setup scripts finished. Run start.cmd. Real generation still requires verification.'
