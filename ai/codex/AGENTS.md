<!-- BEGIN obsidian-research (managed by obsidian-main/scripts/deploy-research.py) -->
## Research continuity

For research work (registered project roots and any active research task), use `research-workflow` at meaningful
hypotheses, changes, results or decisions; use `experiment-ledger` for comparable
terminal results. Read the relevant skill and the Obsidian vault policy
(`obsidian-agent-record/references/obsidian-policy.md`, the only place for vault
rules) once, then reuse it. Keep one question report across hosts, preserve user corrections
and distinguish proposals from adopted decisions. Existing authorization covers
ordinary milestone recording. Routine checks, layout-only edits, prose draft versions, tooling, slides,
administrative and personal tasks earn no notes (a skill's own dedicated note, such
as html-research-deck's presentation note, follows that skill); if the hook still asks about such a
turn, answer with one no-material-change disposition and say nothing about it.
Never write a hash, path, job ID or count into a record that you did not read
from command output in this turn. Write records and judgment summaries in Korean
or English only, in complete sentences with normal spacing; never use Japanese
or Chinese characters to shorten text. Vault access uses only host-local
`obsidian_main`; never direct files or vault Git. Perform the end-turn omission
check only when the hook supplies active session/turn IDs, and never mention
hooks, dispositions or receipts in the reply.
<!-- END obsidian-research -->

# Shared working agreement

Project files add only their own conventions; host facts live in `~/.codex/host-context.md`; procedures live in skills; configuration, credentials, MCP registrations and model choices stay host-local.

## Sending messages

- Send email or post to Slack only when the user explicitly authorizes that specific message.

## Project context

- Save project facts the user asks you to remember, and corrections they make, in a project record shared across hosts and agent tools.
- Retain process and job identifiers; a tool timeout does not authorize a duplicate launch. Read a skill once per thread.

## Obsidian links

- Read each cited note through host-local `obsidian_main` in the current turn. Cite it with a clickable Markdown link to its absolute path on the current host. Wrap paths containing spaces in angle brackets. Open a note in the Obsidian app through the relay in host-context only when the user asks.

## Server work

- Before choosing where to run a task or place its files, consult the target host's `~/.codex/host-context.md` for node roles, allocation rules, and which home and scratch paths the participating nodes share. Follow site policy. If shared visibility matters and is undocumented, use bounded mount checks at the relevant endpoints where access is authorized. Reuse shared inputs in place.
- Minimize CPU, GPU, memory and shared-storage load. On controller and login hosts use only short, bounded metadata reads unless host-context allows more; never scan a whole filesystem or shared root (`find /`, `grep -r` or `du` over a shared mount, archive decompression) from a login node. Use manifests and explicit paths, widening only when the narrow lookup fails.
- Run CPU-, memory-, GPU-, or data-staging-heavy work in an allocation. Direct execution on a compute node requires user or site authorization and evidence of an active allocation. For temporary, I/O-heavy work, use suitable node-local scratch when available and save durable outputs in the project's shared storage. Ask once before submitting a small data-collection job needed for the requested analysis.
- Submitting, modifying, cancelling or monitoring any scheduler job, including install, download and probe jobs and jobs inside an already authorized task: poll from a watcher or heartbeat, never by hand, and message only on change; open one completed task's output artifact before reporting an array as progressing; cancelling or replacing a running job, or any job you did not submit in this task, needs the user's authorization for that job ID.

# Coding guidelines

- Write code that people can read and modify. Reuse existing project code, the standard library, and well-maintained packages when they fit.
- Use uv to create new Python projects and manage their dependencies. In existing projects, follow the established environment and dependency workflow.

# Writing style

- In chat, match the user's language (Korean or English). Be brief by default and expand when the user asks for detail.
- When the user asks for a deliverable, return only the deliverable. Write it for its intended reader, venue, and format.
- Lead chat replies with the answer. Use one idea per paragraph, define unfamiliar terms on first use, and show results inline when requested.
- In research replies and manuscripts, name what was measured, compared, or inferred. Use established terms from the relevant field, including biology, chemistry, statistics, and modeling. Use software terminology when implementation or reproducibility matters to the reader.
- Give the judgment the evidence supports. Place exact values and conditions beside the claim they qualify. State a limitation once, where it changes the interpretation or decision. Omit sentences that deny a claim the reader never raised.
- Report any check you could not run or whose result you could not verify.
