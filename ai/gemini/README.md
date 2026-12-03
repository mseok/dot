# Antigravity (Gemini) guidance and plugin track

Antigravity (AGY) uses a dedicated harness track (`ai/gemini/`) separate from
the shared Codex / Claude Code guidance (`ai/codex/AGENTS.md`), per the user's
2026-11-18 decision (`"너무 많이 바뀔거같으면 ~/dot , ~/agent-skills 에서 gemini 는 별도로 관리 및 설치할 수 있게 해줘."`).

## Why a separate track

1. **Context budget & relevance**: `ai/codex/AGENTS.md` (~33.3 KB) carries
   ChatGPT-app + local Claude-bridge workarounds (`claude-fable-5-2` /
   `claude-opus-5-5` bio-refusal routing to Sonnet 5.5, ChatGPT IAB /
   `cua_repl` / `node_repl` / `navigate_to_codex_page` recovery,
   `spawn_agent` / `claude -p` / `write_stdin` 90 s yield limits) and hits
   Antigravity's 24,000-byte per-file rule cap.
2. **Progressive rule disclosure**: Antigravity supports native
   `trigger: model_decision` plugin rules alongside plain-Markdown `always_on`
   `rules/AGENTS.md`. Keeping `rules/AGENTS.md` at ~5.8 KB saves ~82% of
   always-on rule bytes every turn while keeping situational rules (`server-slurm.md`,
   `live-docs-and-gui.md`, `delegation-and-swarm.md`, `coding-and-git.md`)
   discoverable on demand.
3. **Biomolecular AI + `science` plugin synergy**: Gemini models in AGY read
   biology, chemistry, sequence, structure and drug-discovery material directly
   without `bio-safe-reading` delegation, and pair with AGY's `science` plugin
   (48 skills + interactive Mol* `biomolecular-structure-viewer` sidecar).

## Layout

- `plugin.json`: Plugin manifest installed into `~/.gemini/config/plugins/migrated-settings/`
  (keeping the `migrated-settings` directory and manifest `name` preserves live
  `~/.gemini/config/config.json` state, `customization://migrated-settings` UI
  links, and `migrated-settings_*` MCP permission grants without editing `config.json`).
- `rules/AGENTS.md`: Plain Markdown (no frontmatter, per AGY `docs/rules.md`),
  always active while the plugin is enabled.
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
`rules/*.md`, and every skill from `~/agent-skills/skills/gemini/` (plus
`hwp-agent-edit` from its checkout when present). Existing host-local
`mcp_config.json` and `~/.gemini/config/config.json` are never modified unless
explicitly requested (`--seed-mcp` only when `mcp_config.json` is absent;
`config.json` is strictly untouched).
