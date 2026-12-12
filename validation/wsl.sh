#!/usr/bin/env bash
set -euo pipefail
phase=$1
mounted="$PWD/wsl-test-volume"
local_root=/var/tmp/scoper-test-volume
if [[ $phase == write ]]; then
  mkdir "$mounted" "$local_root"
  cp fixture-bin/scoper /var/tmp/scoper-test-cli
  chmod +x /var/tmp/scoper-test-cli
fi
uname -a
for volume in "$local_root" "$mounted"; do
  findmnt -T "$volume" -o TARGET,SOURCE,FSTYPE,OPTIONS
  for item in state recovery database; do
    if [[ $volume == "$local_root" ]]; then location=local; else location=mounted; fi
    receipt="$PWD/wsl-$location-$item.json"
    probe=(python3 validation/filesystem.py /var/tmp/scoper-test-cli "$volume" "$item")
    if [[ $phase == write ]]; then
      "${probe[@]}" seed "$receipt"
      "${probe[@]}" ack "$receipt"
    else
      "${probe[@]}" verify "$receipt"
    fi
  done
done
