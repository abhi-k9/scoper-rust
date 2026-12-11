#!/usr/bin/env bash
# Disposable Ubuntu runner, loopback clients and an export scoped to localhost.
set -euo pipefail
protocol=$1
cli=$(realpath "$2")
stage=$(mktemp -d)
export_dir="$stage/export"
mnt="$stage/client"
mkdir "$export_dir" "$mnt"
chmod 711 "$stage"
case "$protocol" in
  smb)
    sudo apt-get install -y samba cifs-utils
    cat > "$stage/smb.conf" <<EOF
[global]
interfaces = lo
bind interfaces only = yes
map to guest = Bad User
server min protocol = SMB3
[fixture]
path = $export_dir
guest ok = yes
read only = no
force user = $(id -un)
EOF
    sudo systemctl stop smbd
    sudo smbd -D -s "$stage/smb.conf"
    mount_share() { sudo mount -t cifs //127.0.0.1/fixture "$mnt" -o "guest,vers=3.1.1,uid=$(id -u),gid=$(id -g),cache=strict"; }
    smbd --version
    ;;
  nfs)
    sudo apt-get install -y nfs-kernel-server nfs-common strace
    sudo systemctl start nfs-kernel-server
    sudo exportfs -i -o rw,sync,no_subtree_check "127.0.0.1:$export_dir"
    mount_share() { sudo mount -t nfs -o vers=4.2,proto=tcp "127.0.0.1:$export_dir" "$mnt"; }
    ;;
  *) exit 2 ;;
esac
mount_share
if [[ $protocol == nfs ]]; then
  # A newly started NFSv4 server can defer LOCK while clients reclaim state.
  # Wait for the kernel's reported end of grace before timing CLI operations.
  timeout 150 bash -c 'until [[ $(cat /proc/fs/nfsd/v4_end_grace) == Y ]]; do sleep 1; done'
fi
findmnt -T "$export_dir" -o SOURCE,FSTYPE,OPTIONS
findmnt -T "$mnt" -o SOURCE,FSTYPE,OPTIONS
uname -sr
for item in state recovery database; do
  python3 validation/filesystem.py "$cli" "$mnt" "$item" seed "$stage/$item.json"
  if [[ $protocol == nfs && $item == database ]]; then
    # Capture which filesystem operation blocked if the server stalls.
    strace -ff -ttT -o "$stage/publication.trace" python3 validation/filesystem.py \
      "$cli" "$mnt" "$item" ack "$stage/$item.json" || {
        for trace in "$stage"/publication.trace.*; do
          if grep -q 'execve(".*fixture-bin/scoper"' "$trace"; then tail -60 "$trace"; fi
        done
        exit 1
      }
    # Include slow syscalls in the log even if publication eventually completes.
    awk '/<[1-9][0-9]*\.[0-9]+>$/ { print }' "$stage"/publication.trace.*
  else
    python3 validation/filesystem.py "$cli" "$mnt" "$item" ack "$stage/$item.json"
  fi
done
sudo umount "$mnt"
mount_share
for item in state recovery database; do
  python3 validation/filesystem.py "$cli" "$mnt" "$item" verify "$stage/$item.json"
done
sudo umount "$mnt"
