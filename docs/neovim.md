# Neovim installation

Use Neovim 0.12.6 with the 0.1.1 CLI, library and installer. The companion host PRs closed before merge. This installation uses the reviewed plugin from [its exact revision](https://github.com/abhi-k9/nvim-config/tree/ee283d9090c510f309c640e8ca31c083aad461d7/scoper.nvim) plus the compatibility changes maintained here. Your checkout of nvim-config can stay on its current branch.

1. Build the native pair with `cargo build --release --workspace --locked`, or extract its matching CI archive for your platform and check the supplied SHA-256. Keep the executable and library together. The v0.1.0 release has an older matcher.
2. From a source checkout, run `python3 packaging/editor/install.py /absolute/path/to/scoper-editor-0.1.1`. From an extracted archive, run `python3 editor/install.py /absolute/path/to/scoper-editor-0.1.1`. On Windows use `py -3`. The destination must be a new directory. Setup uses Python 3.9+ and Git to retrieve the pinned editor source. For offline setup, append `--source /path/to/local/git/checkout` containing the pinned commit. Runtime uses the installed files offline.
3. Enable the installed plugin early in your personal Neovim configuration. Use one Scoper runtime per editor process. In an existing host with a bundled Scoper, select the standalone path in your personal plugin-manager override or use a separate Neovim profile. Starting an isolated profile also lets you try the installation without changing that host's configuration.

~~~lua
vim.opt.runtimepath:prepend("/absolute/path/to/scoper-editor-0.1.1")
require("scoper").setup({
  backend = { mode = "rust", executable = "/absolute/path/to/scoper" },
})
~~~

On Windows use an absolute path to `scoper.exe`. The adapter locates the sibling native library automatically. Check `:lua print(require("scoper.backend").name)` for `rust`, then use `:ScoperNew demo`, `:ScoperAdd src` and `:ScoperToggle`. A missing or incompatible artifact gives a startup diagnostic and selects Lua. Telescope find and live grep also use your installed Telescope, Plenary and ripgrep.

**Telescope cancellation.** On Neovim 0.12, opening a Scoper Telescope picker adds a guard to Telescope's shared line reader for the editor session. A read resumed after pipe closure returns EOF. This avoids registering a new callback on a closed handle during cancellation. Neovim 0.13 bundles the upstream Luv fix and skips the guard. [Luv callback fix](https://github.com/luvit/luv/pull/828)

**Upgrade and rollback.** Install each new runtime and binary pair side by side, then change the paths and restart. To return to Lua, resolve pending edits, set `backend.mode = "legacy"` and restart. The editor and CLI share the legacy store when the CLI is configured with the editor's `SCOPER_LEGACY_DIR`. An ordinary backend switch requires no state migration. Keep the old installed files available until you've verified the switch.

**Matcher and storage behavior.** An individual file included outside the project is checked against exclusions using its basename. A valid include glob admits the names it matches. An existing bracket-named component in an explicitly absolute include is literal. Relative glob expressions keep their pattern meaning. Invalid patterns have no matches. Cache identities use the exact retained database bytes. A crashed writer's lock requires confirmed offline recovery. [State contract](https://github.com/abhi-k9/scoper-rust/blob/v0.1.0/docs/stage3b.md) · [Compilation database contract](https://github.com/abhi-k9/scoper-rust/blob/v0.1.0/docs/stage3c.md)
