# Codex guidance

`AGENTS.md` is the common working agreement for Codex and Antigravity (Gemini)
across local and remote hosts. Each host links `~/.codex/AGENTS.md` and
`~/.gemini/config/rules/AGENTS.md` to this file. Keep global rules to hard
safety limits and core principles; project conventions live in project files,
procedures live in `~/agent-skills`, and live host facts live under
`~/.codex/host-context.md`.

Update guidance without migrating skills or changing command permissions:

```bash
~/dot/bin/install_codex.sh --guidance-only
```

The installer removes only the obsolete `SERVER.md` symlink that it managed.
Custom files and unrelated symlinks are preserved.

Keep each host's checkout on the same published `main` commit. Fetch and
fast-forward reviewed changes, then run the guidance-only installer. Preserve
and reconcile local modifications before updating; do not reset or discard
them to make synchronization succeed. No background Git synchronization is
installed.

`host-context.md` retains audited topology and environment facts on that host.
Installation or migration never runs a cluster audit, guesses storage paths, or
launches work. A legacy `AGENTS.override.md` replaces the common policy in
Codex rather than extending it; review and migrate generated Slurm overrides
with:

```bash
~/dot/bin/install_codex.sh --guidance-only --migrate-slurm-override
```

The full installer also installs `rules/hpc.rules` on Linux/HPC and links
personal skills from `~/agent-skills/skills/codex` (with `skills/gemini` linked
to `codex` for Antigravity). System skills stay host-local.

`config.toml`, credentials, MCP registrations, project trust, databases, and
host facts are not shared through this repository. Rule files control command
permissions separately from `AGENTS.md` guidance.

Keep each project's runtime environment separate. Python, CUDA, and framework
versions belong to that project. General development tools such as Ruff use the
host-shared installation recorded in `~/.codex/host-context.md`, even when a
project environment is active.

## Task handoff (`codex-task-state`)

Reuse an existing current handoff or manifest for long-running work. When none
is suitable, `~/dot/bin/codex-task-state read PATH` reads a compact JSON
handoff and its SHA-256. To create one, pipe JSON with `goal` and `next_action`
into `~/dot/bin/codex-task-state write PATH`. Replacing an existing file
requires `--expected-sha HASH` from the latest read, so stale updates are
rejected. Optional fields are `scope`, `decisions`, `sources`,
`active_operations`, `completed_checks`, `pending_questions`,
`completion_criterion`, and `status`. Over a 12,000-byte budget the oldest
checks move to `<name>.history.jsonl` beside the handoff.

## Hooks

- `bin/agent-guard pre-tool` (`PreToolUse`): deterministic safety net checking
  HPC login-node scans (`login-scan`), personal identifier leaks in network
  shell commands / subagents / T3 delegation / web tools (`identifiers`),
  destructive Git commands (`git`), and `spend-run` attribution (`spend`, active
  only when `spend-run` is installed). Register it in `~/.codex/hooks.json` with
  `python3 ~/dot/bin/install_agent_guard_hooks.py`.
- `bin/guidance-check` (`SessionStart`): reports when `~/.codex/AGENTS.md` or
  `~/.gemini/config/rules/AGENTS.md` drifts, when `~/.codex/AGENTS.override.md`
  shadows the common file, or when a `task-state.json` exists in the working
  tree. Only emits a system message; never blocks.
