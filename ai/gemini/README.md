# Antigravity (Gemini) guidance and plugin track

Antigravity, Codex and Claude Code load their shared working agreement from
`ai/codex/AGENTS.md` and share the canonical skill set through
`~/agent-skills/skills/gemini -> codex`. Edit the guidance source once for all
three; Antigravity keeps its own plugin installer, hooks and on-demand rules in
`ai/gemini/`.

## Layout

- `plugin.json`: Plugin manifest installed into `~/.gemini/config/plugins/migrated-settings/`
  (keeping the `migrated-settings` directory and manifest `name` preserves live
  `~/.gemini/config/config.json` state, `customization://migrated-settings` UI
  links, and `migrated-settings_*` MCP permission grants without editing `config.json`).
- `rules/AGENTS.md` links to `../../codex/AGENTS.md`. Antigravity loads this
  plain Markdown rule automatically while the plugin is enabled.
- `rules/*.md` (`server-slurm.md`, `live-docs-and-gui.md`,
  `delegation-and-swarm.md`, `coding-and-git.md`): YAML frontmatter with
  `trigger: model_decision` and `description`.
- `hooks.json` + `hooks/agy_agent_guard.py`: Plugin-root `PreToolUse` hook
  adapting AGY's camelCase `toolCall.{name, args}` payload to `~/dot/bin/agent-guard`
  (`login-scan`, `identifiers`, `git`) plus forced-remove protection, without
  duplicating guard regexes.
- `mcp_config.template.json`: Secret-free template for host-local `mcp_config.json`
  (`obsidian_main`, `zotero`, `adisinsight`, `hwp-browser` via `/opt/homebrew/bin/node`).

## Install or refresh

```bash
~/dot/bin/install_gemini.sh
~/dot/bin/install_gemini.sh --guidance-only
~/dot/bin/install_gemini.sh --check
```

On macOS `~/dot/install.sh` runs the installer for you after the Codex step
(`DOT_SKIP_GEMINI=1` skips it). The Antigravity app and the `agy` CLI are
`Brewfile` casks (`antigravity`, `antigravity-cli`); Homebrew updates `agy`, so
use `brew upgrade --cask antigravity-cli` rather than `agy update`.

The installer symlinks `plugin.json`, `hooks.json`, `hooks/agy_agent_guard.py`,
`rules/*.md`, and every skill from `~/agent-skills/skills/gemini` (linked to `codex`, plus
`hwp-agent-edit` from its checkout when present). Existing host-local
`mcp_config.json` and `~/.gemini/config/config.json` are never modified unless
explicitly requested (`--seed-mcp` only when `mcp_config.json` is absent;
`config.json` is strictly untouched).
