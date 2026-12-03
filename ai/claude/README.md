# Claude Code guidance

Claude Code uses the same working agreement as Codex. Each host links its
global `~/.claude/CLAUDE.md` to this checkout's `ai/codex/AGENTS.md`, so there
is one maintained source and no Claude-specific copy to drift. The server
section, the research router and the host facts in `~/.codex/host-context.md`
apply to Claude in the same way.

Install or refresh the link and the skills:

```bash
~/dot/bin/install_claude.sh
```

Use `--guidance-only` to refresh the link without touching skills. An existing
regular `CLAUDE.md` is moved to a timestamped backup beside it; an unrelated
symlink is left untouched.

Skills mirror the Codex user skills. Every skill installed below
`~/.codex/skills` is linked under the same name below `~/.claude/skills`, to the
same source. Both `~/agent-skills/skills/codex` and
`~/agent-skills/skills/claude` supply shared skills through
`bin/migrate_agent_skills.sh`. The installer removes only broken links. Host-local directories,
including the research skills written by `deploy-research.py` and skills
synced by Claude itself, are preserved. Run it after `install_codex.sh`, which
`install.sh` does.

Claude Code mods live beside the skills in `~/agent-skills/skills/codex` as
plugin folders (`.claude-plugin/plugin.json` and a `hooks/` module, no
`SKILL.md`), for example `usage-progress`, the usage/progress band above the
prompt. Codex does not install them; this installer links each one to
`~/.claude/skills/<name>`, a folder Claude Code loads plugins from and watches,
so a new session picks it up and an edit in `agent-skills` reloads it. Check a
mod with `claude plugin validate ~/agent-skills/skills/codex/<name>`.

`settings.json`, credentials, MCP registrations, hooks and installed
marketplace plugins are host-local and are not stored in this repository, as with Codex `config.toml`.
Command permissions on an HPC host follow the intent of
`ai/codex/rules/hpc.rules` but are maintained in that host's `settings.json`.
