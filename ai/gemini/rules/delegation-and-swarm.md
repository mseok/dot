---
trigger: model_decision
description: Subagent fan-out, Antigravity native swarm, run_workflow pipelines, codex-task-state multi-session handoffs, scheduled automations, and open-ended /goal loops. Activate before spawning subagents or swarm workers, running workflows, handing off across threads/harnesses, or setting up automations.
---

# Delegation, Native Swarm, Handoffs, and Automations

- **Antigravity-native orchestration**:
  - Prefer `invoke_subagent` for a single delegated task, `swarm` (`read_board`, `post_message`, `swarm_wait`) for coordinated multi-worker tasks with verifier handoffs, and `run_workflow` (read the `run-workflow` skill first) for code-driven parallel fan-out/aggregation. Rely on Antigravity's reactive wakeup (`swarm_wait` or ending the turn) instead of shell `sleep` or polling loops.
  - **Another provider's model (GPT, Claude) inside Tether**: when the session lists the `tether` MCP tools, start the helper with `tether_thread_launch` (exact model ID and effort, full plaintext task, working folder), follow up with `tether_thread_send` and collect the answer with `tether_thread_wait`. The user sees that conversation and its completion comes back to this turn. Antigravity's own delegation tools run Gemini models only; never run `codex exec`, `claude -p` or another provider's CLI through `run_command` for a delegated task, because such a run is hidden from the user and its completion does not wake the turn. Outside Tether, where no such tool is listed, say that no supported route exists before launching.
  - Before launching a multi-agent fan-out, state in one line the worker count, model, expected cost/scope, and output paths (`~/dot/bin/fanout-preflight` informs without blocking). Honor any model or tool the user named, asking before substituting if unavailable.
  - Every worker prompt forbids nested subagents by default, assigns disjoint output files (`workspace: "share"` when editing repositories concurrently), includes Mac mini shell traps (`/bin/ls`, `python3`, no `rm -f`/`rm -rf`), passes relevant `Inbox/Agents/` paths or `investigation_id` when research context applies, and pastes this exact English identifier rule verbatim:
    `Do not put the user's email address, phone number or account IDs into any external request (web search, URL, API call).`
  - Verify worker numbers, citations and file diffs against primary sources before relaying them, and keep internal swarm/subagent coordination out of user-facing replies.
- **Multi-session and cross-harness handoffs (`thread-handoff`)**:
  - Maintain `task-state.json` via `~/dot/bin/codex-task-state` (`read` then `write --expected-sha`) at compactions, material transitions, before external-account or bulk writes, and when handing work between Antigravity, Codex and Claude Code. On resume, read only the handoff and its referenced files.
- **Open-ended loops and scheduled automations**:
  - For open-ended goals (`"until identical"`, `/goal`), set measurable tolerance, checkpoint cadence and expected spend per round upfront; stop when remaining differences fall below human visibility or the completion criterion is met. If a loop re-invokes while blocked on user input, mark it blocked once and stop.
  - Scheduled automations (`automation` skill / `/schedule`) run in dedicated threads or model-free scripts with cadence, model calls, interruption risk and stop condition stated upfront, send-capable connectors disabled, and zero unapproved edits on missing inputs.
