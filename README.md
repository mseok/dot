# Dotfiles

Personal dotfiles for macOS, Linux, and sudo-less HPC environments: shell, editor,
terminal tools, macOS window management, and the shared agent harness (Codex,
Claude Code, Antigravity).

## Quick start

### A new Mac

```bash
curl -fsSL https://raw.githubusercontent.com/mseok/dot/main/bootstrap.sh | bash -s -- --bootstrap
```

`--bootstrap` asks for the sudo password once and keeps it alive for the whole
run. It stops only for the App Store sign-in and the GitHub browser login, then
installs Homebrew and the `Brewfile`, clones the private repositories
(`agent-skills`, `Tether`, `clipway`, `T3-Hosts`), links every config, applies the macOS
defaults, installs the Codex/Claude/Antigravity harness, sets up Xcode (license,
first launch, Metal toolchain), and builds Clipway and Tether. It ends with the
few steps macOS only allows by hand (Accessibility for AeroSpace, the Tailscale
system extension, Raycast onboarding). Every step is idempotent: rerun it to
finish whatever was interrupted. Details: `bin/bootstrap_macos.sh`.

The macOS bootstrap clones `T3-Hosts` into `~/T3-Hosts` for the custom T3 Code frontend. It leaves existing checkouts alone. Building the frontend and enabling deployment are separate steps on the designated build Mac.

### An existing machine, or Linux/HPC

```bash
git clone https://github.com/mseok/dot.git ~/dot
~/dot/install.sh          # see --help; Linux needs no sudo
exec $SHELL -l
```

On Linux/HPC everything is user-local (Pixi, nvm, AppImages under
`~/.local`); set `LOCAL_BIN`, `LOCAL_OPT`, `LOCAL_SHARE` or `PIXI_HOME` to put it
on larger storage. See `bin/initialize_ubuntu.sh`.

## What is managed where

| Concern | Source of truth |
|---|---|
| macOS packages and apps (Homebrew, casks, App Store via `mas`) | `Brewfile` |
| macOS settings (Dock, menu bar, key repeat, Raycast on cmd-space) | `bin/macos_defaults.sh` |
| Linux/HPC terminal packages | `config/tools/pixi-terminal-packages.txt` |
| Config links into `~/.config` and `~` | `bin/setup_macos.sh`, `bin/initialize_ubuntu.sh` |
| Shell (zsh/bash, Starship, fzf, zoxide, eza) | `config/zsh`, `config/bash`, `config/starship` |
| Editor | `config/nvim` (native `vim.pack`, Neovim 0.12+) |
| Window management (macOS) | `config/aerospace`, `config/sketchybar` (+ Borders) |
| Git (shared) / Git (this host only) | `config/git/.gitconfig` / `~/.gitconfig.local` |
| Agent guidance and hooks | `ai/codex`, `ai/claude`, `ai/gemini`; skills in `~/agent-skills` |
| Claude Code mods (optional) | `.claude-plugin` folders in `~/agent-skills/skills/codex`, linked by `bin/install_claude.sh` |
| Private apps built from source (Tether, Clipway) | `bin/bootstrap_macos.sh` (`install.sh --bootstrap`) |

The terminal is herdr. Installers back up an existing regular file before
linking over it and never overwrite a non-empty directory.

To add something, edit its source of truth and rerun the installer (or
`bin/update_environment.sh --apply` once committed):

- an app or CLI: a `brew`, `cask` or `mas` line in `Brewfile`;
- a macOS setting: a `defaults write` line in `bin/macos_defaults.sh`;
- something only this host needs (paths, credentials): `~/.gitconfig.local`,
  `~/.zshrc` below the `source` line, or the tool's own host-local settings.

### Git hooks

The Git config sets `core.hooksPath` to `~/dot/git-hooks`, so every repository on the host runs
`bin/secret-scan` before a commit and before a push and refuses one that carries a secret (provider
token formats, private keys, URLs with a password, generated values assigned to a name such as
`token` or `password`, files such as `.env`). Each hook then runs the repository's own hook of the
same name from `.git/hooks`. A false alarm is marked with `secret-scan:allow` on its line;
`--no-verify` is the manual override; `git config --global --unset core.hooksPath` turns the hooks
off on a host. `bin/secret-scan history OUT.json REPO...` scans whole histories. Tests:
`python3 -m unittest tests/test_secret_scan.py`.

### Appearance

Neovim reads the terminal's reported
background color through OSC 11, so it follows the same appearance locally and
through SSH/tmux when the terminal supports the query. `DOT_THEME=light|dark`
can be used as an explicit override for unusual or older terminal paths.
ANSI-based applications such as Starship and Yazi follow the terminal palette.

## Updates and version compatibility

Check the current machine without changing anything:

```bash
$HOME/dot/bin/update_environment.sh --check
```

Apply a fast-forward-only repository update and then reconcile the platform
packages/configuration:

```bash
$HOME/dot/bin/update_environment.sh --apply
```

Optional plugin updates are explicit because plugin APIs can change more
quickly than the base applications:

```bash
$HOME/dot/bin/update_environment.sh --apply --plugins
```

The update command refuses tracked or untracked Git changes, never resets or
force-pulls, and does not launch missing macOS window-management apps by
default. When AeroSpace, SketchyBar, or a tmux server is already running, the
updated configuration is reloaded automatically. It validates the tmux
configuration after the update. If an application
release requires a config migration, the repository change should be reviewed
as a normal Git diff; arbitrary upstream version changes cannot be made safely
by a generic script.

Package policy:

- macOS: `Brewfile` is the desired package set. Homebrew resolves current
  compatible versions, including the Codex CLI cask and the Tree-sitter CLI
  needed to build parser updates; `--apply` uses `brew bundle ... --upgrade`.
  The non-official AeroSpace, SketchyBar, and Borders entries declare
  item-level trust so Homebrew loads them without an interactive trust repair
  step. `mas` entries (KakaoTalk, Xcode) need an App Store sign-in; a failed
  entry is reported and the rest of the install continues, so rerun to retry.
  Font casks arrive quarantined and macOS ignores quarantined fonts, so the
  installer clears that flag in `~/Library/Fonts`.
- Linux/HPC: `config/tools/pixi-terminal-packages.txt` is the user-local
  terminal/image package set. It includes the Tree-sitter CLI needed to build
  parser updates. Pixi keeps the global `dot-terminal` environment and
  `--apply` runs `pixi global update dot-terminal`.
- Linux/HPC Codex CLI is installed through the user-local nvm/npm toolchain and
  refreshed to `@openai/codex@latest` during `--apply`.
- Neovim and Yazi plugin lock/state are not silently rewritten during a normal
  update. Pass `--plugins` when you explicitly want those updates.

No background updater is installed by default: unattended upgrades can change
an active terminal or invalidate a plugin while an HPC job is running. If you
want fully unattended updates, schedule `bin/update_environment.sh --apply`
with a user-level launchd/systemd/cron mechanism appropriate to that machine.

For a smaller home quota on HPC, keep the repository and package cache on
parallel storage, for example:

```bash
LOCAL_BIN=/mnt/parallel_storage/$USER/appl/bin \
LOCAL_OPT=/mnt/parallel_storage/$USER/appl/opt \
PIXI_HOME=/mnt/parallel_storage/$USER/appl/pixi \
$HOME/dot/install.sh
```

## Codex and HPC policy

The installer also configures the portable part of Codex on every platform.
It installs or refreshes:

- `$CODEX_HOME/AGENTS.md` as a link to the common `ai/codex/AGENTS.md`, including
  the complete policy for server execution;
- on Linux/HPC only (or with `--hpc`), `$CODEX_HOME/rules/hpc.rules` as a link
  to the repository policy; and
- personal Codex and Claude skills from the separate `~/agent-skills` Git
  repository, using individual links under their user skill directories.

### Migrate skills out of an existing dot checkout

```bash
~/dot/bin/migrate_agent_skills.sh --dry-run
~/dot/bin/migrate_agent_skills.sh
```

This extracts `ai/codex/skills` and `ai/claude/skills` into
`~/agent-skills/skills/codex`, the one scope both clients install from
(`skills/claude` there is a link to it), including uncommitted personal skills.
Set `AGENT_SKILLS_HOME` or pass `--destination PATH` for a different location.
The normal Codex installer invokes the same idempotent migration.

The migration verifies copied file contents and executable bits, preserves
originals under `~/.local/state/agent-skills-migration/`, and leaves ignored
compatibility links in the old dot paths for active sessions. `.system` stays
host-local, and unrelated installed plugins/skills are preserved. A name/content
conflict stops migration before replacement; reconcile it explicitly and rerun.

After updating a checkout where the old tracked skill files have disappeared,
the script can recover the most recent containing tree from local Git history.
An existing nonempty agent-skills scope is authoritative and is not replaced
with an older snapshot. Historical recovery cannot recover never-committed
files from another machine. Shallow histories may need deepening first.

This creates a **local** Git repository, not a GitHub repository. For another
machine to receive subsequent changes or formerly untracked skills, clone
`https://github.com/mseok/agent-skills.git` to `~/agent-skills` before running
migration.
No remote URL, credentials, or network push is inferred by the installer.

The installer does not copy `$CODEX_HOME/config.toml`, authentication, MCP
registrations, project trust, databases, or other host-local state. Those files
contain machine-specific paths and permissions and should not be shared
between macOS and an HPC login node.

Use `~/dot/bin/install_codex.sh --guidance-only` to refresh guidance without
changing rules or migrating skills. Server work additionally reads the target
host's `~/.codex/host-context.md` for audited topology and environment facts.
The server policy itself is included in `AGENTS.md`; no separate `SERVER.md`
read is required. The installer removes only its obsolete managed server link.

`AGENTS.override.md` replaces the common policy, so it is not used for additive
host facts. After reviewing a legacy generated Slurm override, migrate it with
`~/dot/bin/install_codex.sh --guidance-only --migrate-slurm-override`. The exact
audited topology block is retained in `host-context.md` and the entire override
is backed up. Unknown custom overrides and conflicting host facts require
review; the installer does not silently discard them.

On a new Slurm cluster, `host-context.md` is written after an explicit full
audit of that cluster. The `init-slurm-environment` skill that ran this audit
was retired on 2026-11-13 and remains in the agent-skills Git history (last
present at c2f2b24). Nothing copies the common policy into an
override. Installation and guidance migration do not audit the live cluster.
See [the Codex guidance guide](ai/codex/README.md) for source ownership and scope.

### Claude Code

Claude Code shares the Codex guidance and skills. `~/dot/bin/install_claude.sh`
links `~/.claude/CLAUDE.md` to the common `ai/codex/AGENTS.md` and mirrors the
user skills installed below `~/.codex/skills` as individual links below
`~/.claude/skills`. Any optional Claude Code mod kept in `~/agent-skills/skills/codex`
(a folder with `.claude-plugin/plugin.json` and no `SKILL.md`) is linked there too, where Claude Code loads it as
a plugin. It runs after the Codex installer; set `DOT_SKIP_CLAUDE=1` to skip it. `settings.json`, credentials, MCP registrations and hooks stay
host-local. See [the Claude guidance guide](ai/claude/README.md).

### Antigravity (Gemini)

Antigravity loads the same `ai/codex/AGENTS.md` as Codex and Claude Code
through `ai/gemini/rules/AGENTS.md`. Its own installer, `~/dot/bin/install_gemini.sh`, symlinks
`plugin.json`, `hooks.json`, `hooks/agy_agent_guard.py`, `rules/*.md` (lean
always-on `AGENTS.md` plus `trigger: model_decision` situational rules), and
skills from `~/agent-skills/skills/gemini` (linked to `codex`) into
`~/.gemini/config/plugins/migrated-settings/` (plus `hwp-agent-edit` when its
checkout is present on the host). Verify installed symlinks with
`~/dot/bin/install_gemini.sh --check`. Host-local `~/.gemini/config/config.json`
and existing `mcp_config.json` are never modified. On macOS `install.sh` runs
it after the Codex installer (set `DOT_SKIP_GEMINI=1` to skip); the
Antigravity app and its `agy` CLI come from the `Brewfile` (`antigravity`,
`antigravity-cli`; update `agy` with Homebrew, not `agy update`). See
[the Antigravity guidance guide](ai/gemini/README.md).

## Obsidian MCP (macOS, optional)

This dotfiles repository does not install an Obsidian REST API, ngrok tunnel, or a public MCP endpoint. The retired `local.chatgpt-obsidian-mcp` stack has been removed.

The current system uses the private `obsidian-mcp-gateway` and `obsidian-main-plugin` projects. It runs as the local `local.obsidian-mcp-gateway` LaunchAgent on `127.0.0.1:39123`; Codex connects through `obsidian_main`.

- The Mac mini SSD vault is canonical; devices use Obsidian Sync. Every vault rule lives in `~/agent-skills/skills/codex/obsidian-main-note/references/obsidian-policy.md`.
- Agents read and write only through the gateway: the Mac mini host works on the whole vault outside hidden folders, remote hosts on their own records and shared question reports.
- Check local availability with `curl -fsS http://127.0.0.1:39123/healthz` and Codex registration with `codex mcp list`.
- Do not restore the retired REST/ngrok scripts from older revisions of this repository.

---

## Troubleshooting

- **Command not found after installing**: open a new shell (`exec $SHELL -l`),
  then `~/dot/bin/update_environment.sh --check`.
- **AeroSpace shows "!" in the menu bar**: it lacks Accessibility permission
  (System Settings → Privacy & Security → Accessibility), then reopen it.
- **SketchyBar icons are boxes**: the fonts are quarantined; rerun
  `~/dot/install.sh` (it clears the flag) and `brew services restart sketchybar`.
- **tmux plugins**: inside tmux press `Ctrl+b` then `Shift+I`.

### Tree-sitter decoration provider errors

This configuration uses the current `nvim-treesitter/main` API and requires
Neovim 0.12+. After an upgrade, close and reopen Neovim so the old parser and
highlighter are not left in the running process:

```bash
$HOME/dot/bin/update_environment.sh --check
nvim
:checkhealth nvim-treesitter
```

The `--plugins` update path refreshes the `vim.pack` lockfile and waits for
installed Tree-sitter parsers to finish updating. On a cluster login node that
cannot download parsers, set `DOT_TS_AUTO_INSTALL=0` and run the parser update
from a node with network access.
