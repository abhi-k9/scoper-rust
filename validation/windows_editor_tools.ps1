# Pin the same editor and rg in the reference and installed-runtime suites.
$ErrorActionPreference = 'Stop'
$zip = Join-Path $env:RUNNER_TEMP 'nvim-win64.zip'
curl.exe --fail --location --retry 3 --output $zip 'https://github.com/neovim/neovim/releases/download/v0.12.6/nvim-win64.zip'
if ($LASTEXITCODE -ne 0) { throw 'Could not download Neovim' }
if ((Get-FileHash $zip -Algorithm SHA256).Hash -ne '4e12b7103b601ffc8f25954b4da100f339faa73dccb69a5b135e897fa3d893ed') { throw 'Invalid Neovim checksum' }
Expand-Archive -LiteralPath $zip -DestinationPath $env:RUNNER_TEMP
$editor = Join-Path $env:RUNNER_TEMP 'nvim-win64/bin'
& (Join-Path $editor 'nvim.exe') --version
$editor >> $env:GITHUB_PATH

$release = "ripgrep-15.1.0-x86_64-pc-windows-msvc"
$zip = Join-Path $env:RUNNER_TEMP "$release.zip"
curl.exe --fail --location --retry 3 --output $zip "https://github.com/BurntSushi/ripgrep/releases/download/15.1.0/$release.zip"
if ($LASTEXITCODE -ne 0) { throw "Could not download reference ripgrep" }
if ((Get-FileHash $zip -Algorithm SHA256).Hash -ne "124510b94b6baa3380d051fdf4650eaa80a302c876d611e9dba0b2e18d87493a") { throw "Invalid reference ripgrep checksum" }
Expand-Archive -LiteralPath $zip -DestinationPath $env:RUNNER_TEMP
$bin = Join-Path $env:RUNNER_TEMP $release
& (Join-Path $bin 'rg.exe') --version
$bin >> $env:GITHUB_PATH
