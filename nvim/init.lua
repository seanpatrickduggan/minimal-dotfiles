-- Minimal neovim config — plugin-free, portable

-------------------------------------------------------------------------------
-- Options
-------------------------------------------------------------------------------
vim.g.mapleader = " "
vim.g.maplocalleader = "\\"

vim.opt.scrolloff = 15
vim.opt.expandtab = true
vim.opt.tabstop = 4
vim.opt.softtabstop = 4
vim.opt.shiftwidth = 4
vim.opt.timeoutlen = 1000
vim.opt.completeopt = { "menuone", "noselect" }
vim.opt.hlsearch = true
vim.opt.number = true
vim.opt.relativenumber = true
vim.opt.cursorline = false
vim.opt.mouse = "a"
vim.opt.breakindent = true
vim.opt.undofile = true
vim.opt.ignorecase = true
vim.opt.smartcase = true
vim.opt.winminheight = 0
vim.opt.winminwidth = 0
vim.opt.winheight = 5
vim.opt.winwidth = 5

-- With scrolloff this large, clicking near the edge scrolls the text out from under the
-- mouse and a drag selects the wrong lines. Turn it off from a click until the next key.
local scrolloff = vim.o.scrolloff
vim.keymap.set({ "n", "v", "i" }, "<LeftMouse>", function()
    vim.o.scrolloff = 0
    return "<LeftMouse>"
end, { expr = true })
vim.on_key(function(key)
    local is_mouse = key:find("\128\253", 1, true) -- mouse and other non-keyboard events
    if vim.o.scrolloff == 0 and not is_mouse then vim.o.scrolloff = scrolloff end
end)

-- Cursor: block in normal, thin bar in insert
vim.opt.guicursor =
    "n-v-c:block-Cursor/lCursor,i:ver25-iCursor"

-------------------------------------------------------------------------------
-- Colorscheme: leave at default so terminal palette shows through.
-- Set $NVIM_COLORSCHEME to override (e.g. lunaperche, desert, slate).
-------------------------------------------------------------------------------
local cs = vim.env.NVIM_COLORSCHEME
if cs and cs ~= "" then
    pcall(vim.cmd, "colorscheme " .. cs)
end

-------------------------------------------------------------------------------
-- Clipboard over SSH (OSC 52, for a server with no xclip/xsel)
--   y           copies in nvim and to the clipboard of the machine you're sitting at
--   d c x p     stay inside nvim, so deleting never replaces what you copied
--   "+p         pastes the newest copy from any tmux pane
-- To paste from your own machine, use the terminal's paste key.
--
-- 'clipboard' is unset on purpose. unnamedplus makes every p ask the terminal for its
-- clipboard; Alacritty and Windows Terminal don't answer, so p has nothing to paste.
-------------------------------------------------------------------------------
local function b64encode(s)
    local alpha = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
    local out = {}
    for i = 1, #s, 3 do
        local a, b, c = s:byte(i, i + 2)
        b, c = b or 0, c or 0
        local n = a * 65536 + b * 256 + c
        out[#out + 1] = alpha:sub(math.floor(n / 262144) + 1, math.floor(n / 262144) + 1)
            .. alpha:sub(math.floor(n / 4096) % 64 + 1, math.floor(n / 4096) % 64 + 1)
            .. alpha:sub(math.floor(n / 64) % 64 + 1, math.floor(n / 64) % 64 + 1)
            .. alpha:sub(n % 64 + 1, n % 64 + 1)
    end
    local r = table.concat(out)
    local pad = #s % 3
    if pad == 1 then return r:sub(1, -3) .. "==" end
    if pad == 2 then return r:sub(1, -2) .. "=" end
    return r
end

local CLIPBOARD_MAX = 500 * 1024 -- keeps a huge yank from stalling a slow connection
local copied = { { "" }, "v" }

local function copy(lines, regtype)
    copied = { lines, regtype:sub(1, 1) }
    local text = table.concat(lines, "\n")

    -- Write straight to the terminal. The easy routes lose big copies: nvim's own stdout
    -- drops whatever doesn't fit (about 16 KB) and leaves tmux waiting for the rest, and
    -- tmux 2.7 throws away what it can't pass on at once (about 30 KB).
    local tty = "/dev/tty"
    if vim.env.TMUX then
        -- Give tmux a copy for its other panes, and ask which terminal it is showing on
        local cmd = { "tmux", "load-buffer", "-", ";", "display", "-p", "#{client_tty}" }
        local out = vim.fn.system(cmd, text)
        if vim.v.shell_error == 0 then tty = vim.trim(out) end
    end
    if #text > CLIPBOARD_MAX then
        vim.notify("Too big for the clipboard; copied inside nvim and tmux only", vim.log.levels.WARN)
        return
    end
    local seq = "\027]52;c;" .. b64encode(text) .. "\007"
    local out = io.open(tty, "w")
    if not out then return vim.fn.chansend(vim.v.stderr, seq) end -- nvim 0.9+ outside tmux
    out:setvbuf("no") -- one write, so a redraw can't land in the middle
    out:write(seq)
    out:close()
end

local function paste()
    if vim.env.TMUX then
        local text = vim.fn.system({ "tmux", "save-buffer", "-" })
        local lines = vim.split(text, "\n")
        -- tmux only keeps the text. If it is still our own copy, we know if it was lines or a block
        if vim.v.shell_error == 0 and not vim.deep_equal(lines, copied[1]) then return { lines, "" } end
    end
    return copied
end

vim.g.clipboard = {
    name = "osc52",
    copy = { ["+"] = copy, ["*"] = copy },
    paste = { ["+"] = paste, ["*"] = paste },
}

vim.api.nvim_create_autocmd("TextYankPost", {
    desc = "Send plain yanks to the clipboard",
    group = vim.api.nvim_create_augroup("yank-to-clipboard", { clear = true }),
    callback = function()
        local e = vim.v.event
        if e.operator ~= "y" or e.regname ~= "" then return end
        local lines = e.regcontents
        if e.regtype == "V" then table.insert(lines, "") end -- keep the final newline
        copy(lines, e.regtype)
    end,
})

vim.keymap.set({ "n", "v" }, "<leader>y", '"+y', { desc = "Yank to system clipboard (OSC 52)" })
vim.keymap.set("n", "<leader>Y", '"+Y', { desc = "Yank line to system clipboard (OSC 52)" })

-------------------------------------------------------------------------------
-- Keymaps
-------------------------------------------------------------------------------
-- Clear search highlights
vim.keymap.set("n", "<Esc>", "<cmd>nohlsearch<CR>", { desc = "Clear search highlights" })

-- Pane movement with Ctrl+hjkl: between splits, then on to the next tmux pane at the edge
for key, tmux_dir in pairs({ h = "L", j = "D", k = "U", l = "R" }) do
    vim.keymap.set("n", "<C-" .. key .. ">", function()
        local win = vim.api.nvim_get_current_win()
        vim.cmd("wincmd " .. key)
        if vim.env.TMUX and vim.api.nvim_get_current_win() == win then
            vim.fn.system({ "tmux", "select-pane", "-" .. tmux_dir })
        end
    end)
end

-- Pane resize with Ctrl+arrows
vim.keymap.set("n", "<C-Up>", "<C-w>-", { desc = "Shrink split height" })
vim.keymap.set("n", "<C-Down>", "<C-w>+", { desc = "Expand split height" })
vim.keymap.set("n", "<C-Left>", "<C-w><", { desc = "Shrink split width" })
vim.keymap.set("n", "<C-Right>", "<C-w>>", { desc = "Expand split width" })

-- File explorer (netrw, built-in)
vim.g.netrw_winsize = 25
-- netrw takes Ctrl-H and Ctrl-L for these two commands unless they are mapped to something
-- else. Map them to nothing, so Ctrl-L goes from the explorer to your file.
vim.keymap.set("n", "<Plug>(unused1)", "<Plug>NetrwHideEdit")
vim.keymap.set("n", "<Plug>(unused2)", "<Plug>NetrwRefresh")
vim.keymap.set("n", "<C-p>", ":Lexplore<CR>", { desc = "Toggle file explorer" })

-- Buffer navigation
vim.keymap.set("n", "<leader><leader>", ":buffers<CR>:buffer ", { desc = "List buffers" })

-- Fuzzy-ish file finding with :find (set path to search recursively)
vim.opt.path:append("**")
vim.opt.wildmenu = true
vim.keymap.set("n", "<leader>sf", ":find ", { desc = "Find file" })

-- Grep integration (uses ripgrep if available)
if vim.fn.executable("rg") == 1 then
    vim.opt.grepprg = "rg --vimgrep --smart-case"
    vim.opt.grepformat = "%f:%l:%c:%m"
end
-- :Grep takes the rest of the line as one pattern, so spaces, # and % need no quoting.
-- Use plain :grep to pass rg flags. Results open in a list.
vim.api.nvim_create_user_command("Grep", function(cmd)
    local pattern = vim.fn.escape(vim.fn.shellescape(cmd.args, true), "|")
    vim.cmd("silent grep! -- " .. pattern) -- silent and ! skip "Press ENTER" and stay put
end, { nargs = "+" })
vim.keymap.set("n", "<leader>sg", ":Grep ", { desc = "Grep search" })
vim.keymap.set("n", "<leader>sw", ":Grep <C-r><C-w><CR>", { desc = "Grep current word" })
vim.api.nvim_create_autocmd("QuickFixCmdPost", {
    desc = "Show grep results",
    group = vim.api.nvim_create_augroup("grep-results", { clear = true }),
    pattern = "grep",
    callback = function()
        if #vim.fn.getqflist() > 0 then
            vim.cmd("copen")
        else
            vim.cmd("cclose")
            vim.schedule(function() vim.notify("No matches") end) -- later, or "silent" hides it
        end
    end,
})

-------------------------------------------------------------------------------
-- Pickers: fzf in a floating window, on the same keys as Telescope. Without fzf the plain
-- versions above stay in place.
--   Enter            open (Ctrl-X split, Ctrl-V vertical split, Ctrl-T tab)
--   Tab, then Enter  mark several and list them in the quickfix window (Ctrl-Q lists all)
-------------------------------------------------------------------------------
local open_with = { ["ctrl-x"] = "split", ["ctrl-v"] = "vsplit", ["ctrl-t"] = "tab split" }
local last_picker

local function open_item(item, how)
    -- From the explorer or the quickfix list, move to a window that holds a file
    for _ = 1, vim.fn.winnr("$") do
        if vim.bo.filetype ~= "netrw" and vim.bo.buftype ~= "quickfix" then break end
        vim.cmd("wincmd w")
    end
    vim.cmd("normal! m'") -- so Ctrl-O comes back here
    if how then vim.cmd(how) end
    local buf = item.bufnr or vim.fn.bufadd(item.filename)
    vim.bo[buf].buflisted = true
    vim.cmd("buffer " .. buf)
    if item.lnum then pcall(vim.api.nvim_win_set_cursor, 0, { item.lnum, (item.col or 1) - 1 }) end
end

-- p.source  what to list: a shell command, or a table of lines
-- p.parse   turns a chosen line into a quickfix item
-- p.args    extra fzf options
-- p.scroll  where the preview starts, for lists that point at a line
local function pick(p, query)
    last_picker = p
    local tmp, source = vim.fn.tempname(), p.source
    if type(source) == "table" then
        vim.fn.writefile(source, tmp .. ".in")
        source = "cat " .. tmp .. ".in"
    end

    local buf = vim.api.nvim_create_buf(false, true)
    local width, height = math.floor(vim.o.columns * 0.9), math.floor(vim.o.lines * 0.85)
    local win = vim.api.nvim_open_win(buf, true, {
        relative = "editor", style = "minimal", border = "rounded", width = width, height = height,
        col = math.floor((vim.o.columns - width) / 2) - 1, row = math.floor((vim.o.lines - height) / 2) - 1,
    })
    vim.wo[win].winhighlight = "NormalFloat:Normal,FloatBorder:Normal"
    local function close() pcall(vim.api.nvim_buf_delete, buf, { force = true }) end
    vim.api.nvim_create_autocmd("WinLeave", { buffer = buf, once = true, callback = vim.schedule_wrap(close) })

    local scroll = p.scroll and "," .. p.scroll or ""
    local cmd = {
        "sh", "-c", 'exec fzf "$@" > "$0"', tmp, "--multi", "--print-query", "--expect=ctrl-x,ctrl-v,ctrl-t",
        "--bind=ctrl-q:select-all+accept,tab:toggle-out,shift-tab:toggle-in", "--prompt=" .. p.name .. "> ", "--query=" .. (query or ""),
        -- beside the list, or above it when that would leave less than 60 columns
        "--preview-window=right,50%,border-left" .. scroll .. ",<60(up,45%,border-bottom" .. scroll .. ")",
    }
    vim.list_extend(cmd, p.args)
    vim.fn.termopen(cmd, {
        env = { FZF_DEFAULT_COMMAND = source, SHELL = "/bin/sh" }, -- fzf runs its commands with $SHELL
        on_exit = function(_, code)
            if code == 2 then return end -- leave fzf's error on screen; any key closes it
            close()
            if code ~= 0 then return end -- cancelled, or nothing matched
            local out, items = vim.fn.readfile(tmp), {}
            p.query = out[1]
            for i = 3, #out do items[#items + 1] = p.parse(out[i]) end
            if #items == 1 then return open_item(items[1], open_with[out[2]]) end
            vim.fn.setqflist({}, " ", { title = p.name .. ": " .. p.query, items = items })
            vim.cmd("copen")
        end,
    })
    vim.cmd("startinsert")
end

if vim.fn.executable("fzf") == 1 and vim.fn.executable("rg") == 1 then
    local bat = "--preview=bat --color=always --style=numbers " -- without bat only the preview is missing
    local function filename(line) return { filename = line } end

    local files = {
        name = "Files", parse = filename, args = { bat .. "--line-range=:500 -- {}" },
        source = "rg --files --hidden --glob '!.git' --sortr=modified", -- newest first
    }

    local rg = "rg --column --line-number --no-heading --color=always --smart-case --hidden --glob '!.git'"
    rg = "[ -z {q} ] || " .. rg .. " -e {q} || true" -- nothing typed, nothing listed
    local grep = {
        name = "Grep", source = "true",
        args = {
            "--disabled", "--ansi", "--delimiter=:", "--bind=start:reload:" .. rg, "--bind=change:reload:sleep 0.1; " .. rg,
            bat .. "--highlight-line={2} -- {1}",
        },
        scroll = "+{2}-/2",
        parse = function(line)
            local file, lnum, col, text = line:match("^(.-):(%d+):(%d+):(.*)$")
            return { filename = file, lnum = tonumber(lnum), col = tonumber(col), text = text }
        end,
    }

    local function recent()
        local exists = vim.tbl_filter(function(f) return vim.fn.filereadable(f) == 1 end, vim.v.oldfiles)
        local names = vim.tbl_map(function(f) return vim.fn.fnamemodify(f, ":.") end, exists)
        pick({ name = "Recent", source = names, parse = filename, args = files.args })
    end

    local function buffers() -- last used first, so Enter goes back; the one you're in is last
        local list, here, previous = vim.fn.getbufinfo({ buflisted = 1 }), vim.fn.bufnr("%"), vim.fn.bufnr("#")
        local function rank(b)
            return b.bufnr == here and -1 or b.bufnr == previous and math.huge or b.lastused
        end
        table.sort(list, function(a, b) return rank(a) > rank(b) end)
        local lines = vim.tbl_map(function(b)
            local name = b.name == "" and "[No Name]" or vim.fn.fnamemodify(b.name, ":.")
            return table.concat({ b.bufnr, name, b.lnum, b.changed == 1 and "[+]" or "" }, "\t")
        end, list)
        pick({
            name = "Buffers", source = lines,
            args = { "--delimiter=\t", "--with-nth=2,4", bat .. "--highlight-line={3} -- {2}" },
            scroll = "+{3}-/2",
            parse = function(line) return { bufnr = tonumber(line:match("^%d+")) } end,
        })
    end

    vim.keymap.set("n", "<leader>sf", function() pick(files) end, { desc = "Find files" })
    vim.keymap.set("n", "<leader>sg", function() pick(grep) end, { desc = "Grep as you type" })
    vim.keymap.set("n", "<leader>sw", function() pick(grep, vim.fn.expand("<cword>")) end, { desc = "Grep current word" })
    vim.keymap.set("n", "<leader>s.", recent, { desc = "Recent files" })
    vim.keymap.set("n", "<leader><leader>", buffers, { desc = "List buffers" })
    vim.keymap.set("n", "<leader>sr", function()
        if last_picker then pick(last_picker, last_picker.query) end
    end, { desc = "Reopen the last picker" })
end

-------------------------------------------------------------------------------
-- Diagnostics and LSP
-------------------------------------------------------------------------------
-- Diagnostics (active if LSP is available)
vim.keymap.set("n", "<leader>e", vim.diagnostic.open_float, { desc = "Show diagnostic" })
vim.keymap.set("n", "[d", vim.diagnostic.goto_prev, { desc = "Prev diagnostic" })
vim.keymap.set("n", "]d", vim.diagnostic.goto_next, { desc = "Next diagnostic" })
vim.keymap.set("n", "<leader>q", vim.diagnostic.setloclist, { desc = "Diagnostic loclist" })

-- LSP keymaps (only active when LSP attaches)
vim.api.nvim_create_autocmd("LspAttach", {
    group = vim.api.nvim_create_augroup("MinimalLspConfig", {}),
    callback = function(ev)
        local opts = { buffer = ev.buf }
        vim.keymap.set("n", "gd", vim.lsp.buf.definition, opts)
        vim.keymap.set("n", "gD", vim.lsp.buf.declaration, opts)
        vim.keymap.set("n", "K", vim.lsp.buf.hover, opts)
        vim.keymap.set("n", "<leader>rn", vim.lsp.buf.rename, opts)
        vim.keymap.set("n", "<leader>ca", vim.lsp.buf.code_action, opts)
        vim.keymap.set("n", "gr", vim.lsp.buf.references, opts)
        vim.keymap.set("n", "==", function() vim.lsp.buf.format({ async = true }) end, opts)
    end,
})

-------------------------------------------------------------------------------
-- Autocmds
-------------------------------------------------------------------------------
-- Highlight on yank
vim.api.nvim_create_autocmd("TextYankPost", {
    desc = "Highlight when yanking text",
    group = vim.api.nvim_create_augroup("highlight-yank", { clear = true }),
    callback = function()
        vim.highlight.on_yank()
    end,
})
