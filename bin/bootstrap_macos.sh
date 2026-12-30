#!/usr/bin/env bash
# Interactive first-time steps around the normal macOS install (install.sh --bootstrap).
#
#   bootstrap_macos.sh pre    App Store sign-in, Homebrew, GitHub login, private repo clones
#   bootstrap_macos.sh post   Xcode setup, Rust toolchain, Clipway, Tether, manual checklist
#
# install.sh asks for the sudo password once and keeps it fresh while both phases
# run. Every step is idempotent, so a rerun only does what is still missing.
# Repositories to clone: DOT_PRIVATE_REPOS="owner/repo:dest ..." (see default below).

set -euo pipefail

DOT_HOME="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC_DIR="${DOT_SRC_DIR:-$HOME/src}"
DEFAULT_REPOS="mseok/agent-skills:$HOME/agent-skills mseok/Tether:$SRC_DIR/Tether mseok/clipway:$SRC_DIR/clipway mseok/T3-Hosts:$HOME/T3-Hosts"
PRIVATE_REPOS="${DOT_PRIVATE_REPOS:-$DEFAULT_REPOS}"

log()   { printf '\033[1;32m[INFO]\033[0m %s\n' "$*"; }
warn()  { printf '\033[1;33m[WARN]\033[0m %s\n' "$*"; }
error() { printf '\033[1;31m[ERR ]\033[0m %s\n' "$*" >&2; }
exists(){ command -v "$1" >/dev/null 2>&1; }

# Prompts read the terminal, so this also works under `curl ... | bash`.
ask_enter() { read -rp "$1" _ </dev/tty; }
ensure_sudo() { sudo -n true 2>/dev/null || sudo -v; }

load_homebrew() {
  local b
  for b in /opt/homebrew/bin/brew /usr/local/bin/brew; do
    if [[ -x "$b" ]]; then eval "$("$b" shellenv)"; return 0; fi
  done
  return 1
}

# --------------- pre ---------------

appstore_signin() {
  grep -q '^mas ' "$DOT_HOME/Brewfile" || return 0
  [[ "${DOT_SKIP_APPSTORE:-0}" == "1" ]] && return 0
  open -a "App Store" || true
  ask_enter "Sign in to the App Store (Brewfile has App Store apps), then press Enter... "
}

install_homebrew() {
  if load_homebrew; then
    log "Homebrew found: $(brew --version | head -1)"
    return 0
  fi
  ensure_sudo
  log "Installing Homebrew (non-interactive; sudo is already cached)..."
  NONINTERACTIVE=1 /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  load_homebrew || { error "Homebrew installed but brew is not usable."; exit 1; }
}

# bootstrap.sh downloads an archive when git is not usable yet; turn it into a
# checkout now that the Command Line Tools exist, so updates can fast-forward.
ensure_dot_checkout() {
  [[ -d "$DOT_HOME/.git" ]] && return 0
  log "Converting $DOT_HOME into a git checkout..."
  git -C "$DOT_HOME" init -q -b main
  git -C "$DOT_HOME" remote add origin "${DOT_REPO_URL:-https://github.com/mseok/dot.git}"
  git -C "$DOT_HOME" fetch -q --depth 1 origin main
  git -C "$DOT_HOME" reset -q origin/main
  git -C "$DOT_HOME" branch -q --set-upstream-to=origin/main main
}

github_login() {
  exists gh || brew install gh
  if gh auth status >/dev/null 2>&1; then
    log "GitHub CLI already logged in"
  else
    log "Logging in to GitHub (a browser opens)..."
    gh auth login --web --git-protocol https --hostname github.com </dev/tty
  fi
  # Host-local credential helper: ~/.gitconfig is the shared dot file, so the
  # brew-specific gh path goes into ~/.gitconfig.local (included by it).
  local key helper="!$(brew --prefix)/bin/gh auth git-credential"
  for key in credential.https://github.com.helper credential.https://gist.github.com.helper; do
    git config --file "$HOME/.gitconfig.local" --unset-all "$key" 2>/dev/null || true
    git config --file "$HOME/.gitconfig.local" --add "$key" ""
    git config --file "$HOME/.gitconfig.local" --add "$key" "$helper"
  done
}

clone_private_repos() {
  local spec repo dest pids=() names=()
  for spec in $PRIVATE_REPOS; do
    repo="${spec%%:*}" dest="${spec#*:}"
    if [[ -d "$dest/.git" ]]; then
      log "Already cloned: $dest"
      continue
    fi
    mkdir -p "$(dirname "$dest")"
    log "Cloning $repo -> $dest"
    gh repo clone "$repo" "$dest" -- --quiet &
    pids+=($!) names+=("$repo")
  done
  local i
  (( ${#pids[@]} )) || return 0
  for i in "${!pids[@]}"; do
    wait "${pids[$i]}" || warn "Clone failed: ${names[$i]} (rerun install.sh --bootstrap later)"
  done
}

pre() {
  appstore_signin
  install_homebrew
  ensure_dot_checkout
  github_login
  clone_private_repos
}

# --------------- post ---------------

setup_xcode() {
  [[ -d /Applications/Xcode.app ]] || return 0
  ensure_sudo
  if [[ "$(xcode-select -p)" != /Applications/Xcode.app/* ]]; then
    sudo xcode-select -s /Applications/Xcode.app
  fi
  sudo xcodebuild -license accept
  xcodebuild -checkFirstLaunchStatus >/dev/null 2>&1 || sudo xcodebuild -runFirstLaunch
  if ! xcrun -f metal >/dev/null 2>&1; then
    log "Downloading the Metal toolchain..."
    xcodebuild -downloadComponent MetalToolchain || warn "Metal toolchain download failed"
  fi
  log "Xcode ready: $(xcodebuild -version | head -1)"
}

setup_rust() {
  exists rustup || return 0
  rustup show active-toolchain >/dev/null 2>&1 || rustup default stable
}

install_clipway() {
  local repo="$SRC_DIR/clipway"
  [[ -f "$repo/install-mac.sh" ]] || return 0
  if [[ -d /Applications/Clipway.app ]]; then
    log "Clipway already installed (it updates itself)"
    return 0
  fi
  bash "$repo/install-mac.sh" || warn "Clipway install failed"
}

install_tether() {
  local repo="$SRC_DIR/Tether"
  [[ -x "$repo/scripts/build-mac.sh" ]] || return 0
  if ! xcrun -f metal >/dev/null 2>&1; then
    warn "Skipping Tether: it needs Xcode's Metal compiler (install Xcode, rerun --bootstrap)"
    return 0
  fi
  log "Building and installing Tether (app + gateway service)..."
  (
    cd "$repo"
    (cd web && npm ci --no-audit --no-fund >/dev/null)
    ./scripts/build-mac.sh
    ./scripts/install-mac.sh
    ./scripts/service.sh install
  ) || warn "Tether build/install failed; see the output above"
}

print_checklist() {
  cat <<'EOF'

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Bootstrap finished. macOS only allows these by hand:
  1. System Settings → Privacy & Security → Accessibility: allow AeroSpace
     (then quit and reopen it).
  2. Open Tailscale: approve its system extension and log in.
  3. Open Raycast once and finish onboarding (cmd-space is preset).
  4. Open Tether once and allow its launcher's permissions.
  5. Log out and back in (key repeat, menu bar), then: tmux → Ctrl+b Shift+I.
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
EOF
}

post() {
  load_homebrew || true
  export PATH="$(brew --prefix 2>/dev/null)/opt/rustup/bin:$HOME/.local/bin:$PATH"
  setup_xcode
  setup_rust
  install_clipway
  install_tether
  print_checklist
}

case "${1:-}" in
  pre) pre ;;
  post) post ;;
  *) echo "usage: $0 pre|post" >&2; exit 2 ;;
esac
