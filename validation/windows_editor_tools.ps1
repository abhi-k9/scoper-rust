# The historical reference stays on its original editor.
param([ValidateSet('v0.12.6', 'v0.13.0')][string]$Version = 'v0.12.6')
$ErrorActionPreference = 'Stop'
$checksums = @{
    'v0.12.6' = '4e12b7103b601ffc8f25954b4da100f339faa73dccb69a5b135e897fa3d893ed'
    'v0.13.0' = '9d740f043722c2c400d36d8ca3fd2e56b8b4438c2dc52e4070111a91194537b8'
}
$zip = Join-Path $env:RUNNER_TEMP 'nvim-win64.zip'
curl.exe --fail --location --retry 3 --retry-all-errors --max-time 90 --output $zip "https://github.com/neovim/neovim/releases/download/$Version/nvim-win64.zip"
if ($LASTEXITCODE -ne 0) { throw 'Could not download Neovim' }
if ((Get-FileHash $zip -Algorithm SHA256).Hash -ne $checksums[$Version]) { throw 'Invalid Neovim checksum' }
Expand-Archive -LiteralPath $zip -DestinationPath $env:RUNNER_TEMP
$editor = Join-Path $env:RUNNER_TEMP 'nvim-win64/bin'
& (Join-Path $editor 'nvim.exe') --version
$editor >> $env:GITHUB_PATH

$release = "ripgrep-15.1.0-x86_64-pc-windows-msvc"
$zip = Join-Path $env:RUNNER_TEMP "$release.zip"
curl.exe --fail --location --retry 3 --retry-all-errors --max-time 90 --output $zip "https://github.com/BurntSushi/ripgrep/releases/download/15.1.0/$release.zip"
if ($LASTEXITCODE -ne 0) { throw "Could not download reference ripgrep" }
if ((Get-FileHash $zip -Algorithm SHA256).Hash -ne "124510b94b6baa3380d051fdf4650eaa80a302c876d611e9dba0b2e18d87493a") { throw "Invalid reference ripgrep checksum" }
Expand-Archive -LiteralPath $zip -DestinationPath $env:RUNNER_TEMP
$bin = Join-Path $env:RUNNER_TEMP $release
& (Join-Path $bin 'rg.exe') --version
$bin >> $env:GITHUB_PATH
