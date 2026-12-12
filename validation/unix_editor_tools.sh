#!/usr/bin/env bash
# Shared by the native matrix and the historical reference suite.
set -euo pipefail
version=${1:?expected a Neovim version}
case "$RUNNER_OS-$RUNNER_ARCH" in
  Linux-X64)   archive=nvim-linux-x86_64 ;;
  macOS-ARM64) archive=nvim-macos-arm64 ;;
  *) echo "Unsupported runner: $RUNNER_OS-$RUNNER_ARCH" >&2; exit 1 ;;
esac
case "$archive/$version" in
  nvim-linux-x86_64/v0.12.6) sha=474430d53e6264f6d6dd18db42d6dc9df3a1b56ca9e88a325bbf860e1a811d87 ;;
  nvim-linux-x86_64/v0.13.0) sha=c5729f72f4e1928b5a986237f6b9e0751471724734389c3d6110dab857a805a0 ;;
  nvim-macos-arm64/v0.12.6)  sha=1dbd148222b051ba6c307c4d17a318ed083df018a4f6a5a0ce46955ffc9ab87b ;;
  nvim-macos-arm64/v0.13.0)  sha=e7370c530d093f0e3091fb49a0251f541bfa2dcadc09f39acc78521e0f011c47 ;;
  *) echo "Unsupported Neovim version: $version" >&2; exit 1 ;;
esac

cd "$RUNNER_TEMP"
curl --fail --location --retry 3 --retry-all-errors --max-time 90 -o "$archive.tar.gz" \
  "https://github.com/neovim/neovim/releases/download/$version/$archive.tar.gz"
echo "$sha  $archive.tar.gz" | shasum -a 256 -c -
tar -xzf "$archive.tar.gz"
"$RUNNER_TEMP/$archive/bin/nvim" --version
echo "$RUNNER_TEMP/$archive/bin" >> "$GITHUB_PATH"

if [[ $RUNNER_OS == Linux ]]; then
  if ! command -v clangd || ! command -v rg; then
    sudo apt-get update
    sudo apt-get install -y clangd ripgrep
  fi
else
  command -v rg || HOMEBREW_NO_AUTO_UPDATE=1 brew install ripgrep
  # The reference fixtures compare tempname() with the physical cwd on macOS.
  echo "TMPDIR=$(cd "$TMPDIR" && pwd -P)" >> "$GITHUB_ENV"
fi
