-- Exercise the installed plugin and Lua entry points with no other runtime loaded.
local runtime = vim.fs.normalize(vim.fs.abspath(arg[1]), { expand_env = false })
vim.opt.rtp:prepend(runtime)
local plugin = runtime .. "/plugin/scoper.lua"
local original_version, notify = vim.version, vim.notify
local actual = vim.version()
assert(("v%d.%d.%d"):format(actual.major, actual.minor, actual.patch) == arg[2])

for _, version in ipairs({ { 0, 11 }, { 0, 14 }, { 1, 12 } }) do
  vim.version = function() return { major = version[1], minor = version[2], patch = 0 } end
  package.loaded["scoper.editor"] = nil
  local message
  vim.notify = function(text) message = text end
  dofile(plugin)
  assert(message and message:find("0.12.x or 0.13.x", 1, true))
  assert(not vim.g.loaded_scoper and vim.fn.exists(":ScoperAdd") == 0)
  local ok, err = pcall(dofile, runtime .. "/lua/scoper/init.lua")
  assert(not ok and err:find(message, 1, true))
  assert(not package.loaded["scoper.backend"])
end

vim.version, vim.notify = original_version, notify
package.loaded["scoper.editor"] = nil
dofile(plugin)
assert(vim.fn.exists(":ScoperAdd") == 2)
assert(type(require("scoper").setup) == "function")
assert(require("scoper.backend").name == "legacy")

if vim.fn.has("win32") == 1 then
  local dir, cwd = vim.fn.tempname(), vim.fn.getcwd()
  local shell, completion = vim.o.shellslash, vim.go.completeslash
  assert(vim.fn.mkdir(dir .. "/my dir", "p") == 1)
  vim.cmd.cd(vim.fn.fnameescape(dir))
  for _, forward in ipairs({ false, true }) do
    vim.o.shellslash = forward
    for _, override in ipairs({ "", "slash", "backslash" }) do
      vim.go.completeslash = override
      local slash = override == "slash" or (override == "" and forward)
      local result = vim.fn.getcompletion("ScoperAdd my", "cmdline")
      assert(vim.deep_equal(result, { "my\\ dir" .. (slash and "/" or "\\") }), vim.inspect(result))
    end
  end
  vim.o.shellslash, vim.go.completeslash = shell, completion
  vim.cmd.cd(vim.fn.fnameescape(cwd))
  assert(vim.fn.delete(dir, "rf") == 0)
end
