-- Invoked by picker_tui.py in a real Neovim terminal UI.
for _, key in ipairs({ "SCOPER_TUI_RUNTIME", "SCOPER_TUI_PLENARY", "SCOPER_TUI_TELESCOPE" }) do
  vim.opt.rtp:prepend(assert(vim.env[key]))
end
vim.o.swapfile = false
vim.o.shadafile = "NONE"
vim.o.laststatus = 0
vim.g.scoper_picker = "telescope"
require("telescope").setup({ defaults = { preview = false }, pickers = {
  find_files = { find_command = { "rg", "--files", "--no-config" }, previewer = false },
  live_grep = { previewer = false },
} })
local scoper = require("scoper")
scoper.setup({
  backend = { mode = vim.env.SCOPER_TUI_MODE, executable = vim.env.SCOPER_TUI_CLI, library = vim.env.SCOPER_TUI_LIBRARY },
  project = { root = vim.fn.getcwd() }, lsp = { mode = "disabled" },
})
assert(require("scoper.backend").name == vim.env.SCOPER_TUI_MODE)
scoper.add({ "src/**/*.c" })
scoper.exclude({ "excluded" })
if not scoper.snapshot().enabled then scoper.toggle() end
vim.keymap.set("n", "F", scoper.find)
vim.keymap.set("n", "G", function() scoper.grep("FirstNeedle") end)
vim.api.nvim_buf_set_lines(0, 0, -1, false, { "Scoper terminal fixture ready" })
