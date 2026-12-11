# Native rollout measurements

The samples in this directory come from the PR check for `3c30770`, using Rust 1.100.1 release builds, Neovim 0.12.6, and the standalone runtime assembled from `ee283d9090c510f309c640e8ca31c083aad461d7`. The installer reads that Git tree and writes to a new directory. [Workflow run and source revisions](https://github.com/abhi-k9/scoper-rust/actions/runs/48689283143)

Each cell reports **Lua / Rust p95 in milliseconds**. Each runner collected 25 alternating pairs with fresh editors and isolated state. The harness takes the 24th sorted value. The scope fixture has 4,096 paths. The warmed headless find and grep each verify the identities of all 512 eligible results from 1,024 files. The terminal probe measures from a keypress to the first eligible filename in a reconstructed 120×40 Neovim terminal screen. It then retypes the query, cancels a search held before its first output, reopens the picker and watches for late rows.

| Runner | Scope switch | Headless find | Headless grep | Displayed find | Displayed grep |
|---|---:|---:|---:|---:|---:|
| Linux x64 | 1.02 / 1.67 | 35.91 / 23.83 | 11.10 / 9.19 | 63.28 / 55.10 | 96.47 / 87.55 |
| macOS arm64 | 6.93 / 9.52 | 136.35 / 108.67 | 55.33 / 30.95 | 217.29 / 219.96 | 315.22 / 248.63 |
| Windows x64 | 18.18 / 37.60 | 191.02 / 177.59 | 24.09 / 24.08 | 180.83 / 180.34 | 227.89 / 222.81 |

The hosted Linux Rust run exceeded the original local budgets for scope switching (1.11 ms), capture (0.209 ms against 0.20 ms), headless find (21.3 ms) and headless grep (7.52 ms). The captured batch took 3.10 ms against 32.6 ms. The reference also exceeded both headless picker budgets. The display metric has no specified numerical budget. The Rust scope switch was slower than its paired Lua reference on every runner. [Acceptance criteria](../../../docs/rollout.md#performance-acceptance)

All 50 Linux terminal sessions passed. On macOS, nine Lua and eight Rust sessions reported a callback error at reopen. One Windows Lua session reported the same error. All 25 pairs supplied first-row timings on each platform. The terminal JSON files retain every failure and screen alongside the samples. All three native jobs passed the extracted-archive installation, the CLI checks, and the installed-editor suites on both backends. [Linux](https://github.com/abhi-k9/scoper-rust/actions/runs/48689283143/job/149660176040) · [macOS](https://github.com/abhi-k9/scoper-rust/actions/runs/48689283143/job/149660175526) · [Windows](https://github.com/abhi-k9/scoper-rust/actions/runs/48689283143/job/149660175857)

## Reproduction

The matcher workflow pins the editor source, Telescope, Plenary and the build toolchain. Set `CLI` and `LIB` to the resulting release executable and shared library. Install pyte 0.8.2 for terminal runs and pywinpty 3.1.2 on Windows. Run from the repository root with Neovim and ripgrep on PATH.

```sh
python packaging/editor/install.py installed/scoper.nvim --source editor-source
python validation/paired.py installed "$CLI" "$LIB" --units 4096 --pairs 25 --picker-deps plenary telescope
python validation/picker_tui.py installed/scoper.nvim plenary telescope "$CLI" "$LIB" --pairs 25
```

For a failing terminal sequence, add `--telescope-only` to replay it with Telescope's built-in pickers and the same ripgrep result set. The diagnostic starts an editor with plugins disabled and never loads Scoper.

## Filesystem validation

Each case places the project, state, backups, source build directory and CDB cache on the tested filesystem. Six independent processes contend for one version. The verifier compares the winning state and its version, exact corrupt backup bytes, the original CDB, and the published SHA-256 and retained ordered objects. It checks the original publication path before requesting another preparation. The state and recovery cases also require a subsequent versioned write to succeed.

| Filesystem | Failure or reopen model | Result |
|---|---|---|
| Ubuntu 24.04 under WSL2, kernel 6.18.58.1, distribution ext4 with ordered data | Write under `/var/tmp`, run `wsl --shutdown`, restart WSL and verify | All three passed. [WSL job](https://github.com/abhi-k9/scoper-rust/actions/runs/48785352654/job/149984605254) |
| Same WSL2 client, Windows D: NTFS exposed at `/mnt/d` as 9p/DrvFS, `cache=0x5` | Same shutdown and restart, using Windows-mounted project, state and cache | All three passed. [WSL job](https://github.com/abhi-k9/scoper-rust/actions/runs/48785352654/job/149984605254) |
| Linux CIFS client, SMB 3.1.1, `cache=strict,serverino,actimeo=1`, loopback Samba 4.19.5, ext4 export | Unmount the client, remount the same share, verify from new CLI processes | All three passed. [SMB job](https://github.com/abhi-k9/scoper-rust/actions/runs/48785352654/job/149984605305) |
| Linux NFSv4.2 over TCP, hard mount with `sec=sys,local_lock=none`, loopback kernel NFS server with a synchronous ext4 export | Wait for server lock grace to end, write, cleanly unmount the client, remount and verify | All three passed. The first nonblocking exclusive file-lock syscall took 57.26 s on this fresh server. [NFS job and syscall trace](https://github.com/abhi-k9/scoper-rust/actions/runs/48786238107/job/149988114159) |
| Linux ext4 on a fresh 128 MiB direct-I/O loop image for each case, `data=ordered,commit=60` | Sync seed data. After the CLI acknowledges the mutation, swap the device-mapper table to `error` with `--noflush --nolockfs`. Mount the surviving image afresh and replay the journal. | All three passed. The earlier build recovered the previous state after acknowledging the new one. [Failing state write](https://github.com/abhi-k9/scoper-rust/actions/runs/48688306196/job/149657219990) · [Fixed cutoff run](https://github.com/abhi-k9/scoper-rust/actions/runs/48785352654/job/149984605303) |

The share fixtures use a single Linux client and a live loopback server. The ext4 cutoff discards writes still pending above the failed block device. Physical drive caches, independent client hosts, and network-server power loss remain unmeasured. The workflows provision disposable runners and print the actual mount options. [Filesystem workflow](../../../.github/workflows/filesystems.yml)
