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

# Keyboard: repeat starts after ~225 ms (InitialKeyRepeat 15, the shortest in
# System Settings) and repeats every 30 ms (KeyRepeat 2; units are 15 ms), with
# no press-and-hold accent popup, so holding a key repeats it. Apps launched
# afterwards pick it up; log out and in for everything.
defaults write NSGlobalDomain InitialKeyRepeat -int 15
defaults write NSGlobalDomain KeyRepeat -int 2
defaults write NSGlobalDomain ApplePressAndHoldEnabled -bool false

# Raycast on cmd-space: disable Spotlight's cmd-space (symbolic hotkey 64) and
# give the shortcut to Raycast (49 = space key code).
defaults write com.apple.symbolichotkeys AppleSymbolicHotKeys -dict-add 64 \
  '<dict><key>enabled</key><false/><key>value</key><dict><key>parameters</key><array><integer>32</integer><integer>49</integer><integer>1048576</integer></array><key>type</key><string>standard</string></dict></dict>'
/System/Library/PrivateFrameworks/SystemAdministration.framework/Resources/activateSettings -u 2>/dev/null || true
defaults write com.raycast.macos raycastGlobalHotkey -string "Command-49"

killall Dock 2>/dev/null || true
printf '\033[1;32m[INFO]\033[0m Applied macOS defaults (Dock/menu bar hidden, fast key repeat, Raycast on cmd-space)\n'
