#!/usr/bin/env bash
# Deploy configs — symlinks dotfiles into place
# Usage: ./deploy.sh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

link() {
    local src="$1" dst="$2"
    if [[ -e "$dst" && ! -L "$dst" ]]; then
        local bak="${dst}.bak"
        [[ -e "$bak" ]] && bak="${dst}.bak.$(date +%Y%m%d-%H%M%S)"
        echo "  backing up $dst -> $bak"
        mv "$dst" "$bak"
    fi
    mkdir -p "$(dirname "$dst")"
    ln -sfn "$src" "$dst"
    echo "  $dst -> $src"
}

echo "Deploying configs..."

# Neovim
link "$SCRIPT_DIR/nvim/init.lua" "$HOME/.config/nvim/init.lua"

# Tmux (2.7 only reads ~/.tmux.conf, not ~/.config/tmux/)
link "$SCRIPT_DIR/tmux/tmux.conf" "$HOME/.tmux.conf"

# Zsh
link "$SCRIPT_DIR/zsh/.zshrc" "$HOME/.zshrc"

echo "Done. Open a new shell. If tmux is already running, press Ctrl-A then R to reload it."
