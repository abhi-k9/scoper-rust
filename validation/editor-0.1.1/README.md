# Linux editor validation

These results cover the 0.1.1 development build in PR review. Neovim 0.12.6 used the standalone runtime assembled from editor revision `ee283d9090c510f309c640e8ca31c083aad461d7`. Rust 1.100.1 built the Linux x64 CLI and library in release mode.

| Check | Result |
|---|---|
| CLI/library against reference membership and protocol queries | 204 requests, 5,372 file and 5,372 directory decisions |
| Full editor specs, legacy and forced Rust | All 25 spec files passed in each mode. Windows-only coverage is pending on Linux. The native suite adapts fault injection to the transaction and worker interfaces. |
| Offline archive installation | Verified six startup modes, including CLI and ABI mismatch, plus the standalone CLI contract |
| State and CDB | Mixed writers, recovery, stale transactions, damaged caches, cancellation, immutable publication and released byte-digest behavior passed |
| Local warm CDB preparation | 0.185 ms Rust and 0.176 ms Lua at p95, 25 alternating pairs. The local target is 0.21 ms. |
| Scope switch and publication | 1.411 ms Rust and 1.330 ms Lua at p95 on the 256-path fixture |

[Raw paired measurements](linux-paired.json). Reproduce with `python validation/paired.py PATH_TO_PARENT_OF_INSTALLED_SCOPER_NVIM CLI LIBRARY`. Displayed picker performance, WSL mounts, network filesystems and power-loss behavior require separate measurements.
