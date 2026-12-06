-- Open new Rex tabs and panes in the devbox VM. `devbox terminal` opens a Mac
-- login shell instead when the VM does not exist, and says why when it cannot
-- enter one that does.
--
-- Load it from Rex's init.lua; each field is optional:
--
--   require("devbox").setup({ tab = "cmd+t", split = "shift+cmd+enter" })
--
-- `command` replaces the program each new pane runs.

local M = {}

local SHELL = "com.superlogical.terminal.shell"
local TERMINAL = "com.superlogical.terminal"
-- Rex runs the command through the login shell, whose .zprofile puts
-- ~/.local/bin and Colima on PATH.
local command = { "devbox", "terminal" }

local function file_path(url)
  if type(url) ~= "string" then return nil end
  local path = url:match("^file://[^/]*(/.*)$")
  if path == nil then return nil end
  return (path:gsub("%%(%x%x)", function(hex)
    return string.char(tonumber(hex, 16))
  end))
end

-- The directory the pane's shell last reported. A devbox shell reports its
-- VM directory, which is the same path on the Mac under the shared mount.
local function directory(ctx)
  if ctx.block_id == nil then return nil end
  local reply = rex.block.call(TERMINAL, "pwd", { block_id = ctx.block_id })
  if type(reply) ~= "table" then return nil end
  return file_path(reply.pwd)
end

local function layout(ctx)
  local options = { command = command }
  local dir = directory(ctx)
  if dir ~= nil and dir ~= "" then options.cwd = dir end
  return { block = { flavor = SHELL, options = options } }
end

local function new_tab(ctx)
  local _, err = rex.session.new_window{ layout = layout(ctx), focus = true }
  if err ~= nil then error("devbox: couldn't open a tab: " .. tostring(err), 0) end
end

-- Side by side when the pane is wider than tall; a cell is about twice as
-- tall as it is wide.
local function direction(ctx)
  local size = rex.block.call(TERMINAL, "size", { block_id = ctx.block_id })
  if type(size) == "table" and type(size.columns) == "number" and type(size.rows) == "number"
    and size.columns < size.rows * 2 then
    return "vertical"
  end
  return "horizontal"
end

local function split(ctx)
  if ctx.block_id == nil then return new_tab(ctx) end
  local _, err = rex.session.new_split{
    anchor_id = ctx.block_id,
    direction = direction(ctx),
    side = "after",
    focus = true,
    layout = layout(ctx),
  }
  if err ~= nil then error("devbox: couldn't open a pane: " .. tostring(err), 0) end
end

-- Exposed for a script that opens one pane, such as a check.
M.new_tab = function(ctx) return new_tab(ctx) end
M.split = function(ctx) return split(ctx) end

function M.setup(keys)
  keys = keys or {}
  if keys.command ~= nil then command = keys.command end
  rex.action{ name = "devbox_tab", title = "New devbox Tab", run = new_tab }
  rex.action{ name = "devbox_split", title = "Split Pane into devbox", run = split }
  if keys.tab then rex.bind(keys.tab, "devbox_tab") end
  if keys.split then rex.bind(keys.split, "devbox_split") end
end

return M
