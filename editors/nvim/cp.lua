-- LazyVim plugin for comp-prog (symlinked from ~/.config/nvim/lua/plugins/cp.lua).
-- Configures modern clangd plus C++ buffer-local keymaps for fuzzy library insertion and sample running.

local function get_cp_root()
  local root = vim.env.CP_ROOT
  if root and root ~= "" and vim.fn.isdirectory(root) == 1 then
    return root
  end
  local src = debug.getinfo(1, "S").source
  if src and src:sub(1, 1) == "@" then
    local real = (vim.uv or vim.loop).fs_realpath(src:sub(2))
    if real then
      local derived = vim.fn.fnamemodify(real, ":h:h:h")
      if vim.fn.filereadable(derived .. "/deps.json") == 1 then
        return derived
      end
    end
  end
  return vim.fn.expand("~/github/comp-prog")
end

local function detect_clangd()
  local candidates = {
    "clangd-22",
    "clangd-21",
    "clangd-20",
    "clangd-19",
    "clangd-18",
    "/opt/homebrew/opt/llvm/bin/clangd",
    "/usr/local/opt/llvm/bin/clangd",
    "clangd",
  }
  for _, bin in ipairs(candidates) do
    if vim.fn.executable(bin) == 1 then
      return bin
    end
  end
  return "clangd"
end

local function read_snippet_lines(filepath)
  local raw = vim.fn.readfile(filepath)
  local out = {}
  for _, line in ipairs(raw) do
    if not line:match("^%s*#%s*pragma%s+once%s*$") then
      table.insert(out, line)
    end
  end

  local is_neal = filepath:find("/Programs/neal/", 1, true) ~= nil
  if is_neal then
    local function is_boilerplate(l)
      return l:match("^%s*$")
        or l:match("^%s*#%s*include%s*[<\"].*[\">]%s*$")
        or l:match("^%s*using%s+namespace%s+std%s*;%s*$")
    end
    while #out > 0 and is_boilerplate(out[1]) do
      table.remove(out, 1)
    end

    local main_idx = nil
    for i, line in ipairs(out) do
      if line:match("^int%s+main%s*%(") then
        main_idx = i
        break
      end
    end
    if main_idx then
      local cut = main_idx - 1
      while cut >= 1 and (is_boilerplate(out[cut]) or out[cut]:match("^%s*//")) do
        cut = cut - 1
      end
      for i = #out, cut + 1, -1 do
        table.remove(out, i)
      end
    end
  end

  while #out > 0 and out[1]:match("^%s*$") do
    table.remove(out, 1)
  end
  while #out > 0 and out[#out]:match("^%s*$") do
    table.remove(out)
  end
  return out
end

local function open_library_picker()
  local ok, fzf = pcall(require, "fzf-lua")
  if not ok then
    vim.notify("fzf-lua is required for <leader>ci (enable LazyVim editor.fzf extra)", vim.log.levels.ERROR)
    return
  end

  local cp_root = get_cp_root()
  -- Match the exact library globs declared in deps.json.
  local find_cmd = table.concat({
    "{",
    "find Programs/custom -type f \\( -name '*.cc' -o -name '*.cpp' -o -name '*.h' -o -name '*.hpp' \\);",
    "find Programs/neal -type f -name '*.cc';",
    "find Programs/kactl/content -type f -name '*.h';",
    "find Programs/benq/Implementations/content -type f \\( -name '*.h' -o -name '*.cpp' \\) ! -path '*/contest/old/*' ! -name 'Template*.cpp' ! -name 'template*.cpp';",
    "} 2>/dev/null | sort",
  }, " ")

  local function resolve_selected(selected, opts)
    if not selected or not selected[1] then
      return nil
    end
    local path_mod = require("fzf-lua.path")
    local entry = path_mod.entry_to_file(selected[1], opts)
    local rel = entry.path or selected[1]
    if rel:sub(1, 1) == "/" then
      return rel
    end
    return cp_root .. "/" .. rel
  end

  fzf.files({
    prompt = "CP Library> ",
    cwd = cp_root,
    cmd = find_cmd,
    actions = {
      ["default"] = function(selected, opts)
        local full = resolve_selected(selected, opts)
        if not full then
          return
        end
        local lines = read_snippet_lines(full)
        if #lines > 0 then
          vim.api.nvim_put(lines, "l", true, true)
        end
      end,
      ["ctrl-y"] = function(selected, opts)
        local full = resolve_selected(selected, opts)
        if not full then
          return
        end
        local lines = read_snippet_lines(full)
        local text = table.concat(lines, "\n") .. "\n"
        vim.fn.setreg("+", text)
        vim.fn.setreg('"', text)
        vim.notify("Yanked " .. vim.fn.fnamemodify(full, ":t"), vim.log.levels.INFO)
      end,
      ["ctrl-v"] = function(selected, opts)
        local full = resolve_selected(selected, opts)
        if not full then
          return
        end
        vim.cmd("vsplit " .. vim.fn.fnameescape(full))
      end,
    },
  })
end

local function ensure_saved_file()
  local file = vim.fn.expand("%:p")
  if file == "" then
    vim.notify("Save the buffer to a file first.", vim.log.levels.WARN)
    return nil, nil
  end
  vim.cmd("silent write")
  return file, vim.fn.expand("%:p:h")
end

local function run_in_terminal(cmd, cwd)
  local ok_snacks, snacks = pcall(require, "snacks")
  if ok_snacks and snacks.terminal then
    snacks.terminal.open(cmd, {
      cwd = cwd,
      interactive = true,
      auto_close = false,
      win = { position = "bottom", height = 0.35 },
    })
    return
  end
  vim.cmd("botright 15split | enew")
  vim.fn.termopen(cmd, { cwd = cwd })
  vim.cmd("startinsert")
end

local cp_group = vim.api.nvim_create_augroup("CompProgKeymaps", { clear = true })
vim.api.nvim_create_autocmd("FileType", {
  group = cp_group,
  pattern = { "cpp", "c" },
  callback = function(ev)
    local cp_root = get_cp_root()
    local bin_dir = cp_root .. "/bin"
    local map = function(lhs, rhs, desc)
      vim.keymap.set("n", lhs, rhs, { buffer = ev.buf, silent = true, desc = desc })
    end

    map("<leader>ci", open_library_picker, "CP: Insert library snippet")

    map("<leader>cr", function()
      local file, dir = ensure_saved_file()
      if not file then return end
      run_in_terminal({ bin_dir .. "/runsamples", file }, dir)
    end, "CP: runsamples (debug)")

    map("<leader>cf", function()
      local file, dir = ensure_saved_file()
      if not file then return end
      run_in_terminal({ bin_dir .. "/runsamples", "--fast", file }, dir)
    end, "CP: runsamples (fast)")

    map("<leader>cR", function()
      local file, dir = ensure_saved_file()
      if not file then return end
      run_in_terminal({ bin_dir .. "/cp_run", file }, dir)
    end, "CP: run interactively")

    map("<leader>cy", function()
      local file = ensure_saved_file()
      if not file then return end
      local out = vim.fn.system({ bin_dir .. "/cp_copy", file })
      local level = vim.v.shell_error == 0 and vim.log.levels.INFO or vim.log.levels.ERROR
      vim.notify(vim.trim(out), level)
    end, "CP: copy solution")

    map("<leader>ch", function()
      local file = ensure_saved_file()
      if not file then return end
      local out = vim.fn.system({ bin_dir .. "/cp_hash", file })
      local level = vim.v.shell_error == 0 and vim.log.levels.INFO or vim.log.levels.ERROR
      vim.notify("CP hash: " .. vim.trim(out), level)
    end, "CP: KACTL/Benq code hash")
  end,
})

return {
  {
    "neovim/nvim-lspconfig",
    opts = {
      servers = {
        clangd = {
          cmd = {
            detect_clangd(),
            "--background-index",
            "--clang-tidy",
            "--header-insertion=never",
            "--completion-style=detailed",
          },
        },
      },
    },
  },
}
