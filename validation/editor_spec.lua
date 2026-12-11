-- Each spec starts a fresh editor and exercises the installed runtime.
local runtime, plenary, mode, cli, library, spec = unpack(arg)
vim.opt.rtp:prepend(runtime)
vim.opt.rtp:append(plenary)
local backend = require("scoper.backend")
backend.setup({ mode = mode, executable = cli, library = library })
assert(backend.name == mode, backend.diagnostic)
if mode == "rust" then
  local transact = assert(backend.state_api)
  -- Inject errors at the transaction boundary, including during store initialization.
  local faults = {}
  package.loaded["scoper_test_faults"] = faults
  backend.state_api = function(root, op, input, token)
    if faults[op] then return faults[op](root, input, token) end
    return transact(root, op, input, token)
  end
end
require("plenary.busted").run(spec)
