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
local find, grep
if vim.env.SCOPER_TUI_MODE == "telescope" then
  local builtin = require("telescope.builtin")
  find = function()
    builtin.find_files({ find_command = { "rg", "--files", "--no-config", "--glob=!**/excluded/**" } })
  end
  grep = function(query)
    builtin.live_grep({ default_text = query, additional_args = { "--glob=!**/excluded/**" } })
  end
else
  local scoper = require("scoper")
  scoper.setup({
    backend = { mode = vim.env.SCOPER_TUI_MODE, executable = vim.env.SCOPER_TUI_CLI, library = vim.env.SCOPER_TUI_LIBRARY },
    project = { root = vim.fn.getcwd() }, lsp = { mode = "disabled" },
  })
  assert(require("scoper.backend").name == vim.env.SCOPER_TUI_MODE)
  -- The public mutation commands announce successes. Multiple startup messages
  -- trigger a hit-enter prompt before the first TUI redraw.
  local notify = vim.notify
  vim.notify = function(message, level, opts)
    if level and level >= vim.log.levels.WARN then notify(message, level, opts) end
  end
  assert(scoper.add({ "src/**/*.c" }).persisted)
  assert(scoper.exclude({ "excluded" }).persisted)
  if not scoper.snapshot().enabled then assert(scoper.toggle().persisted) end
  vim.notify = notify
  find, grep = scoper.find, scoper.grep
end
vim.keymap.set("n", "F", find)
vim.keymap.set("n", "G", function() grep("FirstNeedle") end)
vim.keymap.set("n", "C", function()
  local config = require("telescope.config").values
  local original = config.vimgrep_arguments
  config.vimgrep_arguments = vim.deepcopy(original)
  config.vimgrep_arguments[1] = vim.env.SCOPER_TUI_PYTHON
  table.insert(config.vimgrep_arguments, 2, vim.env.SCOPER_TUI_DELAYED_RG)
  table.insert(config.vimgrep_arguments, 3, "--delayed-rg")
  grep("SecondNeedle")
  config.vimgrep_arguments = original
end)
vim.api.nvim_buf_set_lines(0, 0, -1, false, { "Scoper terminal fixture ready" })
