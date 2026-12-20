#!/usr/bin/env python3
"""Antigravity PreToolUse adapter for ~/dot/bin/agent-guard.

Translates Antigravity camelCase PreToolUse payloads (toolCall.{name, args})
into the shared agent-guard checks (login-scan, identifiers, git, spend) plus
catastrophic-target rm protection, emitting Antigravity's JSON stdout contract:
  {"decision": "allow"} or {"decision": "deny", "reason": "..."}.
"""
from __future__ import annotations

import json
import os
import socket
import sys
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

DELEGATION_TOOLS = {"invoke_subagent", "send_message", "swarm", "post_message", "run_workflow"}
WEB_TOOLS = {"search_web", "read_url_content"}


def load_agent_guard() -> object | None:
    env_dot = os.environ.get("DOT_HOME") or os.environ.get("DOTFILES_HOME")
    if env_dot:
        dot_home = Path(env_dot)
    else:
        home_dot = Path.home() / "dot"
        dot_home = home_dot if (home_dot / "bin" / "agent-guard").is_file() else Path(__file__).resolve().parents[3]
    guard_path = dot_home / "bin" / "agent-guard"
    if not guard_path.is_file():
        return None
    loader = SourceFileLoader("agent_guard", str(guard_path))
    spec = spec_from_loader(loader.name, loader)
    if spec is None:
        return None
    module = module_from_spec(spec)
    loader.exec_module(module)
    cfg_override = os.environ.get("AGENT_GUARD_CONFIG")
    if cfg_override:
        module.CONFIG = Path(cfg_override)
    return module


def check_catastrophic_rm(cmd: str, shell: object) -> str | None:
    """Block rm only when targeting catastrophic root/home/volume/.git paths."""
    home = str(Path.home()).rstrip("/")
    protected = {
        "/", "/*", "~", "~/", "$HOME", "${HOME}", home, f"{home}/*",
        "/Volumes", "/Volumes/ExternalSSD", "/Volumes/ExternalSSD/*",
        ".", "..", "*", ".git",
    }
    for tokens in shell.segments(cmd):
        stripped = shell.strip_wrappers(list(tokens))
        if not stripped or os.path.basename(stripped[0]) != "rm":
            continue
        targets: list[str] = []
        after_dd = False
        for tok in stripped[1:]:
            if not after_dd and tok == "--":
                after_dd = True
                continue
            if not after_dd and tok.startswith("-"):
                continue
            targets.append(tok)
        for raw in targets:
            norm = raw.rstrip("/") or "/"
            if raw in protected or norm in protected or os.path.basename(norm) == ".git":
                return (
                    f"agy-agent-guard blocked catastrophic rm target ({raw!r}). "
                    "Scoped cleanup inside a workspace, scratch, or /tmp is allowed."
                )
    return None


def check_agy_payload(payload: dict, guard: object) -> str | None:
    tool_call = payload.get("toolCall")
    if not isinstance(tool_call, dict):
        return None
    tool_name = str(tool_call.get("name") or "")
    args = tool_call.get("args")
    if not isinstance(args, dict):
        args = {}

    identifiers = guard.entries("identifiers")
    if tool_name == "run_command":
        cmd = str(args.get("CommandLine") or "")
        if not cmd:
            return None
        # 1. Login/controller broad scan and archive extraction guard
        login_hosts = {entry.lower() for entry in guard.entries("login-hosts")}
        shared_roots = [entry.rstrip("/") for entry in guard.entries("shared-roots")]
        reason = guard.check_login_scan(cmd, login_hosts, shared_roots, socket.gethostname())
        if reason:
            return reason
        # 2. Identifier leak in network shell commands
        if identifiers:
            reason = guard.check_identifiers("Bash", {"command": cmd}, identifiers)
            if reason:
                return reason
        # 3. Destructive git commands (reset --hard, clean -f, stash, whole-tree restore/checkout)
        shell = guard.read_guard()
        reason = guard.check_git(cmd, shell)
        if reason:
            return reason
        # 4. Paid RunPod/OpenAI launches must run through spend-run for attribution
        if hasattr(guard, "check_spend"):
            reason = guard.check_spend(cmd, shell)
            if reason:
                return reason
        # 5. Catastrophic rm targets only (normal scoped rm -rf is allowed)
        reason = check_catastrophic_rm(cmd, shell)
        if reason:
            return reason
        return None

    if identifiers and tool_name in DELEGATION_TOOLS:
        return guard.check_identifiers("Agent", args, identifiers)

    if identifiers and tool_name in WEB_TOOLS:
        return guard.check_identifiers("WebSearch", args, identifiers)

    return None


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        sys.stdout.write('{"decision":"allow"}\n')
        return 0
    if not isinstance(payload, dict):
        sys.stdout.write('{"decision":"allow"}\n')
        return 0
    guard = load_agent_guard()
    if guard is None:
        sys.stdout.write('{"decision":"allow"}\n')
        return 0
    reason = check_agy_payload(payload, guard)
    if reason:
        sys.stdout.write(json.dumps({"decision": "deny", "reason": reason}, ensure_ascii=False) + "\n")
    else:
        sys.stdout.write('{"decision":"allow"}\n')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
