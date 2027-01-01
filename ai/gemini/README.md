# Antigravity (Gemini) guidance, skills, and hooks

Antigravity and Codex load their shared working agreement from
`ai/codex/AGENTS.md` and share the canonical skill set through
`~/agent-skills/skills/gemini -> codex`. Edit the guidance source once for both;
Antigravity keeps its commit-author rule, safety hooks, and installer in
`ai/gemini/` and `bin/install_gemini.sh`.

## T3 Code & standalone `agy` layout

T3 Code runs Antigravity ACP with an isolated `--gemini-dir` profile and
automatically bridges `~/.gemini/config/rules/` (directory symlink) and
`~/.gemini/config/skills.json` (via `inherits`), while ignoring
`~/.gemini/config/plugins/`. Installing rules and skills directly into the
standard global `~/.gemini/config/` locations ensures 100% loading in both
T3 Code and standalone `agy` CLI without double-loading:

- `~/.gemini/config/rules/AGENTS.md` -> `~/dot/ai/codex/AGENTS.md` (always-on
  global rules; `ai/gemini/rules/AGENTS.md` also links to `../../codex/AGENTS.md`).
- `~/.gemini/config/rules/gemini-commit-author.md` ->
  `~/dot/ai/gemini/rules/gemini-commit-author.md` (`trigger: model_decision`).
- `~/.gemini/config/skills.json`: declares `~/agent-skills/skills/gemini` plus
  `hwp-agent-edit` (via `include_only`) whenever `hwp-local-editor` is detected
  at `~/src/hwp-local-editor` (preferred) or
  `/Volumes/ExternalSSD/inbox/hwp-local-editor`.
- `~/.gemini/config/plugins/migrated-settings/`: clean hooks-only plugin
  (`plugin.json`, `hooks.json`, `hooks/agy_agent_guard.py`) adapting AGY's
  camelCase `toolCall.{name, args}` payload to `~/dot/bin/agent-guard`
  (`login-scan`, `identifiers`, `git`, gated `spend`) plus catastrophic-target
  `rm` protection (exempting `/tmp/*` and `/private/tmp/*`).

MCP servers are managed in T3 Code (`Settings > Tools` / `t3_mcp_server_update`),
not in plugin `mcp_config.json` files.

## Install or refresh

```bash
~/dot/bin/install_gemini.sh
~/dot/bin/install_gemini.sh --guidance-only
~/dot/bin/install_gemini.sh --check
```

`~/dot/install.sh` runs the installer automatically after the Codex step on
macOS and on Linux hosts where `agy` or `~/.gemini/config` is present
(`DOT_SKIP_GEMINI=1` skips it). On macOS, update Homebrew-installed `agy` with
`brew upgrade --cask antigravity-cli`.

Host-local `~/.gemini/config/config.json` is never read or modified.
