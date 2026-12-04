# macOS user environment for the dotfiles repository.
#
# This is intentionally a desired-state file rather than a machine snapshot.
# `brew bundle install --no-upgrade` is used during a fresh install and
# `brew bundle install --upgrade` is used by bin/update_environment.sh.

tap "nikitabobko/tap"
tap "FelixKratz/formulae"

brew "neovim"
brew "tmux"
brew "git"
brew "gh"
brew "pre-commit"
brew "starship"
brew "eza"
brew "fzf"
brew "tree-sitter-cli"
brew "ripgrep"
brew "fd"
brew "yazi"
brew "chafa"
brew "imagemagick"
brew "ffmpeg"
brew "poppler"
brew "resvg"
brew "sevenzip"
brew "jq"
brew "zoxide"
brew "bat"
brew "lazygit"
brew "uv"
brew "ruff"    # required by bin/anti-slop-py and its hook installer
brew "pixi"
brew "node"
brew "python@3.11"
brew "herdr"
brew "mas"
brew "rustup"  # Rust toolchain (Tether build)
brew "FelixKratz/formulae/sketchybar", trusted: true
brew "FelixKratz/formulae/borders", trusted: true

cask "nikitabobko/tap/aerospace", trusted: true
cask "codex"
cask "tailscale-app"  # GUI app; its pkg also installs the tailscale CLI
cask "slack"
cask "raycast"      # launcher on cmd-space (see bin/macos_defaults.sh)
cask "antigravity"      # Antigravity agent IDE (configured by bin/install_gemini.sh)
cask "antigravity-cli"  # agy command

# Fonts used by SketchyBar
cask "font-jetbrains-mono-nerd-font"
cask "font-sketchybar-app-font"

# Mac App Store (requires signing in to the App Store app first)
mas "KakaoTalk", id: 869223134
mas "Xcode", id: 497799835  # full toolchain (Metal compiler for Tether)
