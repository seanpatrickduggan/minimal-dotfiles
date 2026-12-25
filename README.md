# Minimal Portable Dotfiles

Plugin-free configs for neovim, tmux, and zsh.

## What's Included

- **nvim** — plugin-free `init.lua` with LSP keymaps, ripgrep integration, netrw
- **tmux** — vi mode, Ctrl+hjkl pane navigation, simple status bar
- **zsh** — git branch in prompt, fzf/zoxide integration, history search, tab completion
- **Dockerfile** — Rocky Linux 8 container for testing
- **deploy.sh** — symlinks configs into place
- **test/** — checks that use the configs in the container the way you would: keys, mouse, pastes

## Usage

```bash
# Test in container
docker build -t minimal-dotfiles .
docker run -it -v $(pwd):/home/devuser/configs minimal-dotfiles

# Check everything (about a minute; needs Docker, plus Nix or Python with pyte, pytest and pytest-xdist)
test/run

# Deploy on a real machine
./deploy.sh
```

## Copy, Paste and Scrolling

| Do this | What happens |
|---|---|
| Drag in a tmux pane | Copies when you let go. If you were scrolled back, you stay there |
| Double-click / triple-click in a pane | Copies the word / line |
| `y` in nvim | Copies. `d`, `c` and `x` stay inside nvim, so deleting never replaces your clipboard |
| `p` in nvim | Pastes your last yank or delete from that nvim |
| `"+p` in nvim | Pastes the newest copy from any tmux pane |
| Terminal paste key (`Ctrl+Shift+V`) | Pastes your Windows clipboard, which also has everything copied above |
| Wheel | Scrolls nvim, `less`, `man` and `git log` themselves, otherwise tmux history |
| `Shift`+drag | Alacritty's own selection, ignoring tmux and nvim |

- If the highlight is still there after a drag, you let go over the status bar. Press `y`.
- `Ctrl+hjkl` moves through nvim splits and on into tmux panes. With a single pane the keys go
  to the shell, so `Ctrl+L` clears and `Ctrl+K` cuts. `Ctrl+A` then `a` sends a real `Ctrl+A`.
- nvim skips the clipboard for yanks over 500 KB and says so.
- `SYNC` in the status bar means you are typing into every pane (`Ctrl+A` then `*` turns it off).
  `ZOOM` means the window's other panes are hidden (`Ctrl+A` then `z`).
- `Space` `sg` in nvim takes all you type as one search pattern, spaces included. It is a regex, so
  type `foo\(` to find `foo(`. Use `:grep` when you need `rg` flags.

## Windows Client Notes

These dotfiles live on the remote Linux box. The client (Windows) setup is out of scope for this repo,
but a few notes for Alacritty users:

**Shell:** Alacritty defaults to PowerShell on Windows. For a pure SSH workflow (open terminal → ssh → done),
the local shell doesn't matter — PowerShell is fine. Git Bash and MSYS2 won't improve copy/paste or
any SSH-related experience; both run through a POSIX emulation layer that makes local commands noticeably
slow. Only worth considering if you want Unix coreutils available locally and can accept that tradeoff.

**Paste keybinding:** Alacritty's default paste shortcut is `Ctrl+Shift+V` (unlike Windows Terminal's `Ctrl+V`).
To remap to `Ctrl+V` in `alacritty.toml`:
```toml
[keyboard]
bindings = [
  { key = "V", mods = "Control", action = "Paste" },
]
```
`Ctrl+V` then no longer reaches nvim. Use `Ctrl+Q` for visual block instead.

## Ideas / TODO

- Don't switch to nvim 0.10's built-in OSC 52 provider (`vim.ui.clipboard.osc52`). Its paste asks the
  terminal for the clipboard and waits up to 10 seconds, and Alacritty doesn't answer by default.

- [ ] `Ctrl+Z` toggle between shell and backgrounded nvim
- [ ] `mkcd` function (mkdir + cd)
- [ ] Directory bookmark aliases
- [ ] Neovim: trailing whitespace highlighting autocmd
- [ ] Neovim: `:w!!` sudo-save
- [ ] Tmux: session startup script (predefined layout)
- [ ] Tmux: `prefix + f` to fzf-find sessions/windows
- [ ] Git: work `.gitconfig` with aliases (`gl`, `gds`)
- [ ] `.inputrc` for readline (python REPL, etc.)
- [ ] `bat` config (default theme, paging)
- [ ] `.ripgreprc` (default flags)
