-- Simulate Windows denying a rename after another editor wins the race.
-- A trailing Windows backslash from :p escapes the next runtimepath comma.
local runtime = vim.fs.normalize(vim.fs.abspath(arg[1]), { expand_env = false })
assert(vim.uv.fs_stat(runtime .. "/lua/scoper/cdb.lua"), runtime)
vim.opt.rtp:prepend(runtime)
local cdb = require("scoper.cdb")
local root = vim.fs.normalize(vim.fn.tempname(), { expand_env = false })
assert(vim.fn.mkdir(root) == 1)
local cc = root .. "/source.json"
local entry = { directory = root, file = "a.c", command = "cc a.c" }
assert(vim.fn.writefile({ vim.json.encode({ entry }) }, cc) == 0)
local rename = vim.uv.fs_rename
for _, winner in ipairs({ "same", "different", "missing" }) do
  local cache = root .. "/" .. winner
  local attempted
  vim.uv.fs_rename = function(tmp, path)
    if not path:match("/compile_commands%.json$") then return rename(tmp, path) end
    assert(not attempted)
    attempted = tmp
    if winner ~= "missing" then
      local contents = vim.fn.readfile(tmp, "b")
      if winner == "different" then
        -- Same length and valid JSON, but a different compile command.
        contents[1] = contents[1]:gsub("cc a%.c", "cc b.c")
      end
      assert(vim.fn.writefile(contents, path, "b") == 0)
    end
    return nil, "EPERM: operation not permitted", "EPERM"
  end
  local result = cdb.run({ cc = cc, kind = "copy", out_dir = cache, meta = { source = cdb.stamp(cc) } })
  vim.uv.fs_rename = rename
  assert(attempted and not vim.uv.fs_stat(attempted))
  if winner == "same" then
    assert(result.dir, result.info)
    local path = result.dir .. "/compile_commands.json"
    assert(cdb.same_stamp(result.out_stamp, cdb.stamp(path)))
    assert(vim.deep_equal(vim.json.decode(vim.fn.readfile(path)[1]), { entry }))
  else
    assert(not result.dir and result.info:find("EPERM"))
    assert(not vim.uv.fs_stat(cache .. "/.scoper-meta.json"))
  end
end
assert(vim.fn.delete(root, "rf") == 0)
