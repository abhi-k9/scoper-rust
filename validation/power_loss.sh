#!/usr/bin/env bash
# On a disposable Linux runner, cut only a fresh file-backed block device.
set -euo pipefail
cli=$(realpath "$1")
stage=$(mktemp -d)
mnt="$stage/client"
mkdir "$mnt"
uname -sr
for item in state recovery database; do
  image="$stage/$item.img"
  truncate -s 128M "$image"
  mkfs.ext4 -q -E lazy_itable_init=0,lazy_journal_init=0 "$image"
  loop=$(sudo losetup --find --show --direct-io=on "$image")
  sectors=$(sudo blockdev --getsz "$loop")
  name="scoper-$item-$$"
  sudo dmsetup create "$name" --table "0 $sectors linear $loop 0"
  sudo mount -o data=ordered,commit=60 "/dev/mapper/$name" "$mnt"
  sudo chown "$(id -u):$(id -g)" "$mnt"
  findmnt -T "$mnt" -o SOURCE,FSTYPE,OPTIONS
  python3 validation/filesystem.py "$cli" "$mnt" "$item" seed "$stage/$item.json"
  sync -f "$mnt"
  # Prepare the inactive table. No sync, freeze or clean unmount between
  # receiving the application acknowledgement and severing block I/O.
  sudo dmsetup load "$name" --table "0 $sectors error"
  python3 validation/filesystem.py "$cli" "$mnt" "$item" ack "$stage/$item.json"
  sudo dmsetup suspend --noflush --nolockfs "$name"
  sudo dmsetup resume "$name"
  sudo umount "$mnt"
  sudo dmsetup remove "$name"
  sudo losetup -d "$loop"
  # A fresh block device/mount replays the ext4 journal on the surviving bytes.
  sudo mount -o loop "$image" "$mnt"
  python3 validation/filesystem.py "$cli" "$mnt" "$item" verify "$stage/$item.json"
  sudo umount "$mnt"
done
