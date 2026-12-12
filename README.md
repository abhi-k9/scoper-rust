# Scoper

Scoper manages named project scopes for file searches, grep and clangd compilation databases. The standalone CLI runs offline on Linux x64, macOS arm64 and Windows x64. [Released downloads](https://github.com/abhi-k9/scoper-rust/releases/latest) · [CLI guide](docs/cli.md)

## Neovim

The standalone editor supports **Neovim 0.12.x and 0.13.x**. Lua is the default. To opt into Rust, use the CLI and native library from the same 0.1.1 build as the installer. The published 0.1.0 archives predate the installer.

The installer assembles the plugin in a new directory from a pinned source revision. [Installation, upgrade and rollback](docs/neovim.md) · [Native checks](.github/workflows/matcher.yml) · [Rollout criteria](docs/rollout.md#performance-acceptance)

## Development and validation

Run `cargo test --workspace --locked` and `cargo build --release --workspace --locked`. The editor checks exercise both backends and the extracted archive on Linux, macOS and Windows.

Pull requests and pushes to `review/rust-core` run two editor and terminal pairs per platform and Neovim version, once in each backend order. For performance measurements, run [the native workflow](https://github.com/abhi-k9/scoper-rust/actions/workflows/matcher.yml) manually. Manual runs and `v*` tags collect 25 pairs and upload the latency reports. Only a `v*` tag push can publish a release.

| Guide | Contents |
|---|---|
| [Matcher](docs/stage3a.md) | Native matching and path semantics |
| [State](docs/stage3b.md) | Versioned writes, migration and rollback |
| [Compilation databases](docs/stage3c.md) | Worker behavior, publication and cache identity |
| [Recovery](docs/stage6.md) | State and database recovery and offline installation |
| [Validation](validation/editor-0.1.1/rollout/README.md) | Paired measurements, picker checks and filesystem fixtures |

## Historical design and reference measurements

| Review material | Contents |
|---|---|
| [Behavior and boundaries](docs/reference-behavior.md) | Commands, APIs, keybindings, host configuration, all 15 modules, matching, CDB, LSP, persistence, platform behavior and known defects |
| [Reference validation and reproduction](validation/review/README.md) | Independent Linux runs, two C++ profiles, headless picker and callback latency, a live clangd build change and original raw samples |
| [Architecture decision](docs/architecture.md) | Five alternatives, Rust/Neovim boundary, storage, migration, stale jobs, deployment and rollback |
| [CLI and protocol v1 proposal](docs/interface.md) | Human and machine commands, example requests and responses, streaming, exit codes, cancellation and compatibility |
| [Implementation plan and release gates](docs/rollout.md) | Independently reviewable stages, measured thresholds, outstanding checks and the decisions requested |
| [Editor feasibility](docs/editors.md) | Released and experimental capabilities for Helix, Fresh, Zed, VS Code and Emacs |
| [Historical validation](docs/validation.md) | Previous measurements at the same reference SHA and the earlier native matrix |
