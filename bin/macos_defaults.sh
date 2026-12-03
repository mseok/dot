#!/usr/bin/env bash
# Purpose: Declarative macOS user defaults (Dock etc.). Idempotent.
# Usage: bash $HOME/dot/bin/macos_defaults.sh
set -euo pipefail

# Dock: no pinned apps, no recent apps, auto-hide.
defaults write com.apple.dock persistent-apps -array
defaults write com.apple.dock show-recents -bool false
defaults write com.apple.dock autohide -bool true

# Menu bar: auto-hide (SketchyBar takes its place).
defaults write NSGlobalDomain _HIHideMenuBar -bool true
osascript -e 'tell application "System Events" to set autohide menu bar of dock preferences to true' >/dev/null 2>&1 || true

# Keyboard: fastest key repeat available in System Settings (applies to apps launched afterwards).
defaults write NSGlobalDomain KeyRepeat -int 2

killall Dock 2>/dev/null || true
printf '\033[1;32m[INFO]\033[0m Applied macOS defaults (Dock/menu bar hidden, fast key repeat)\n'
