#!/usr/bin/env bash
# Install the repository-managed Antigravity (Gemini) plugin surface without
# touching ~/.gemini/config/config.json or host-local credentials.
#
# Managed by this script (inside $GEMINI_CONFIG_DIR/plugins/$PLUGIN_DIR):
#   plugin.json                  -> $DOT_HOME/ai/gemini/plugin.json
#   hooks.json                   -> $DOT_HOME/ai/gemini/hooks.json
#   hooks/agy_agent_guard.py     -> $DOT_HOME/ai/gemini/hooks/agy_agent_guard.py
#   rules/*.md                   -> $DOT_HOME/ai/gemini/rules/*.md
#   skills/<name>                -> $AGENT_SKILLS_HOME/skills/gemini/<name>
#   skills/hwp-agent-edit        -> $HWP_CHECKOUT/skills/hwp-agent-edit (when present)
#
# Deliberately not managed here:
#   $GEMINI_CONFIG_DIR/config.json (NEVER read or modified), authentication,
#   projects/*.json, other plugins (e.g. science), and existing host-local
#   mcp_config.json (unless absent and --seed-mcp is passed).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DOT_HOME="$(cd "$SCRIPT_DIR/.." && pwd)"
AGENT_SKILLS_HOME="${AGENT_SKILLS_HOME:-$HOME/agent-skills}"
GEMINI_CONFIG_DIR="${GEMINI_CONFIG_DIR:-$HOME/.gemini/config}"
HWP_CHECKOUT="${HWP_CHECKOUT:-/Volumes/ExternalSSD/inbox/hwp-local-editor}"
PLUGIN_DIR="migrated-settings"
RESTORE_DIR=""
GUIDANCE_ONLY=0
SEED_MCP=0
DISABLE_DEAD_ORCA=0
DRY_RUN=0
CHECK_MODE=0

log()   { printf '[INFO] %s\n' "$*"; }
warn()  { printf '[WARN] %s\n' "$*"; }
error() { printf '[ERR ] %s\n' "$*" >&2; }

usage() {
  cat <<'EOF'
Usage: bin/install_gemini.sh [options]

Options:
  --gemini-config-dir PATH   Target Antigravity config root (default: ~/.gemini/config).
  --dot-home PATH            Source dot checkout root (default: parent of script dir).
  --agent-skills-home PATH   Source agent-skills root (default: ~/agent-skills).
  --hwp-checkout PATH        hwp-local-editor checkout (default: /Volumes/ExternalSSD/inbox/hwp-local-editor).
  --plugin-dir NAME          Plugin install directory name (default: migrated-settings).
  --restore-dir PATH         Directory where replaced non-symlink files are moved.
  --guidance-only            Link plugin.json, hooks, and rules/*.md without changing skills.
  --seed-mcp                 Copy mcp_config.template.json if plugin mcp_config.json is absent.
  --disable-dead-orca-hook   Set enabled=false on orca-status in global hooks.json if ~/.orca hook is missing.
  --check                    Verify installed plugin symlinks and exit 0 (ok) or 1 (mismatch/broken).
  --dry-run                  Print planned actions without writing files.
  -h, --help                 Show this help.

Never reads or modifies config.json.
EOF
}

while (( $# > 0 )); do
  case "$1" in
    --gemini-config-dir)
      shift; (( $# > 0 )) || { error "--gemini-config-dir requires a path."; exit 2; }
      GEMINI_CONFIG_DIR="$1"
      ;;
    --dot-home)
      shift; (( $# > 0 )) || { error "--dot-home requires a path."; exit 2; }
      DOT_HOME="$1"
      ;;
    --agent-skills-home)
      shift; (( $# > 0 )) || { error "--agent-skills-home requires a path."; exit 2; }
      AGENT_SKILLS_HOME="$1"
      ;;
    --hwp-checkout)
      shift; (( $# > 0 )) || { error "--hwp-checkout requires a path."; exit 2; }
      HWP_CHECKOUT="$1"
      ;;
    --plugin-dir)
      shift; (( $# > 0 )) || { error "--plugin-dir requires a name."; exit 2; }
      PLUGIN_DIR="$1"
      ;;
    --restore-dir)
      shift; (( $# > 0 )) || { error "--restore-dir requires a path."; exit 2; }
      RESTORE_DIR="$1"
      ;;
    --guidance-only)
      GUIDANCE_ONLY=1
      ;;
    --seed-mcp)
      SEED_MCP=1
      ;;
    --disable-dead-orca-hook)
      DISABLE_DEAD_ORCA=1
      ;;
    --check)
      CHECK_MODE=1
      ;;
    --dry-run)
      DRY_RUN=1
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      error "Unknown option: $1"
      usage >&2
      exit 2
      ;;
  esac
  shift
done

if (( CHECK_MODE == 1 && DRY_RUN == 1 )); then
  error "--check and --dry-run cannot be combined."
  exit 2
fi

export DOT_HOME AGENT_SKILLS_HOME GEMINI_CONFIG_DIR HWP_CHECKOUT PLUGIN_DIR RESTORE_DIR
export GUIDANCE_ONLY SEED_MCP DISABLE_DEAD_ORCA DRY_RUN CHECK_MODE

python3 - <<'PY'
from __future__ import annotations

import datetime
import json
import os
from pathlib import Path
import shutil
import sys

dot_home = Path(os.environ["DOT_HOME"]).resolve()
skills_home = Path(os.environ["AGENT_SKILLS_HOME"]).resolve()
config_dir = Path(os.environ["GEMINI_CONFIG_DIR"])
hwp_checkout = Path(os.environ["HWP_CHECKOUT"])
plugin_name = os.environ["PLUGIN_DIR"]
guidance_only = os.environ["GUIDANCE_ONLY"] == "1"
seed_mcp = os.environ["SEED_MCP"] == "1"
disable_orca = os.environ["DISABLE_DEAD_ORCA"] == "1"
dry_run = os.environ["DRY_RUN"] == "1"
check_mode = os.environ["CHECK_MODE"] == "1"

stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
restore_raw = os.environ.get("RESTORE_DIR", "")
restore_root = (
    Path(restore_raw)
    if restore_raw
    else Path.home() / ".local" / "state" / "gemini-harness-restore" / stamp
)

gemini_src = dot_home / "ai" / "gemini"
if not (gemini_src / "plugin.json").is_file() or not (gemini_src / "rules" / "AGENTS.md").is_file():
    sys.stderr.write(f"[ERR ] Missing Gemini source bundle under {gemini_src}\n")
    raise SystemExit(1)
shared_guidance = dot_home / "ai" / "codex" / "AGENTS.md"
if (gemini_src / "rules" / "AGENTS.md").resolve() != shared_guidance.resolve():
    sys.stderr.write(f"[ERR ] Gemini rules/AGENTS.md must link to {shared_guidance}\n")
    raise SystemExit(1)

config_json = config_dir / "config.json"
config_json_stat = (config_json.stat().st_mtime_ns, config_json.stat().st_size) if config_json.exists() else None

plugin_root = config_dir / "plugins" / plugin_name
rules_dst = plugin_root / "rules"
skills_dst = plugin_root / "skills"
managed_rules = sorted((gemini_src / "rules").glob("*.md"))
managed_rule_names = {p.name for p in managed_rules}

desired_skills: dict[str, Path] = {}
if not guidance_only:
    gemini_skills_src = skills_home / "skills" / "gemini"
    if not gemini_skills_src.is_dir():
        sys.stderr.write(f"[ERR ] Missing Gemini skills directory: {gemini_skills_src}\n")
        raise SystemExit(1)
    for entry in sorted(gemini_skills_src.iterdir()):
        if entry.name.startswith("."):
            continue
        if (entry / "SKILL.md").is_file():
            desired_skills[entry.name] = entry
    hwp_skill = hwp_checkout / "skills" / "hwp-agent-edit"
    if (hwp_skill / "SKILL.md").is_file():
        desired_skills["hwp-agent-edit"] = hwp_skill

if check_mode:
    problems: list[str] = []

    def verify_link(expected_src: Path, dst: Path) -> None:
        if not dst.is_symlink():
            problems.append(f"{dst}: missing or not a symlink (expected -> {expected_src})")
            return
        if not dst.exists():
            problems.append(f"{dst}: broken symlink (-> {os.readlink(dst)})")
            return
        target = os.readlink(dst)
        if target != str(expected_src) and os.path.realpath(dst) != os.path.realpath(expected_src):
            problems.append(f"{dst}: points to {target} (expected {expected_src})")

    verify_link(gemini_src / "plugin.json", plugin_root / "plugin.json")
    verify_link(gemini_src / "hooks.json", plugin_root / "hooks.json")
    verify_link(gemini_src / "hooks" / "agy_agent_guard.py", plugin_root / "hooks" / "agy_agent_guard.py")
    for rule_src in managed_rules:
        verify_link(rule_src, rules_dst / rule_src.name)
    for retired in ("agents-part1.md", "agents-part2.md"):
        retired_path = rules_dst / retired
        if retired_path.exists() or retired_path.is_symlink():
            problems.append(f"{retired_path}: obsolete split rule still present")

    if not guidance_only:
        for name, src in sorted(desired_skills.items()):
            verify_link(src, skills_dst / name)
            if (skills_dst / name).exists() and not (skills_dst / name / "SKILL.md").is_file():
                problems.append(f"{skills_dst / name}: missing SKILL.md")
        if (skills_dst / "bio-safe-reading").exists() or (skills_dst / "bio-safe-reading").is_symlink():
            problems.append(f"{skills_dst / 'bio-safe-reading'}: excluded skill still present")
        if "hwp-agent-edit" not in desired_skills and (
            (skills_dst / "hwp-agent-edit").exists() or (skills_dst / "hwp-agent-edit").is_symlink()
        ):
            problems.append(f"{skills_dst / 'hwp-agent-edit'}: stale link present without checkout")

    if plugin_root.is_dir():
        for entry in sorted(plugin_root.rglob("*")):
            if entry.is_symlink() and not entry.exists():
                msg = f"{entry}: broken symlink (-> {os.readlink(entry)})"
                if msg not in problems:
                    problems.append(msg)

    after_stat = (config_json.stat().st_mtime_ns, config_json.stat().st_size) if config_json.exists() else None
    if config_json_stat != after_stat:
        problems.append("Invariant violation: config.json metadata changed during --check")

    if problems:
        for item in problems:
            sys.stderr.write(f"[FAIL] {item}\n")
        raise SystemExit(1)

    skill_note = "skipped (--guidance-only)" if guidance_only else f"{len(desired_skills)} skills"
    print(f"[OK  ] Gemini plugin verified: {plugin_root} ({len(managed_rules)} rules, {skill_note}, 0 broken symlinks)")
    raise SystemExit(0)

actions: list[dict[str, str]] = []


def record(kind: str, dst: Path, detail: str) -> None:
    actions.append({"action": kind, "path": str(dst), "detail": detail})
    prefix = "[DRY ]" if dry_run else "[INFO]"
    print(f"{prefix} {kind}: {dst} ({detail})")


def stash_existing(dst: Path) -> None:
    rel = dst.name
    restore_target = restore_root / rel
    suffix = 0
    while restore_target.exists() or restore_target.is_symlink():
        suffix += 1
        restore_target = restore_root / f"{rel}.{suffix}"
    if dry_run:
        record("move_to_restore", dst, f"-> {restore_target}")
        return
    restore_target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(dst), str(restore_target))
    record("move_to_restore", dst, f"-> {restore_target}")


def ensure_link(src: Path, dst: Path) -> None:
    if dst.is_symlink():
        current = os.readlink(dst)
        if current == str(src):
            record("keep_link", dst, f"already -> {src}")
            return
        if dry_run:
            record("retarget_link", dst, f"{current} -> {src}")
            return
        dst.unlink()
        dst.symlink_to(src)
        record("retarget_link", dst, f"{current} -> {src}")
        return
    if dst.exists():
        stash_existing(dst)
    if dry_run:
        record("create_link", dst, f"-> {src}")
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.symlink_to(src)
    record("create_link", dst, f"-> {src}")


# 1. Core plugin files and hooks
ensure_link(gemini_src / "plugin.json", plugin_root / "plugin.json")
ensure_link(gemini_src / "hooks.json", plugin_root / "hooks.json")
ensure_link(gemini_src / "hooks" / "agy_agent_guard.py", plugin_root / "hooks" / "agy_agent_guard.py")

# 2. Rules: link managed rules and archive retired split copies (agents-part1.md, agents-part2.md)
if rules_dst.is_dir():
    for existing in sorted(rules_dst.iterdir()):
        is_retired_split = existing.name in {"agents-part1.md", "agents-part2.md"}
        is_stale_link = existing.is_symlink() and (
            not existing.exists() or "/ai/gemini/rules/" in os.readlink(existing)
        )
        if existing.name not in managed_rule_names and (is_retired_split or is_stale_link):
            if existing.is_symlink():
                if dry_run:
                    record("unlink_obsolete_rule", existing, os.readlink(existing))
                else:
                    target = os.readlink(existing)
                    existing.unlink()
                    record("unlink_obsolete_rule", existing, target)
            else:
                stash_existing(existing)
for rule_src in managed_rules:
    ensure_link(rule_src, rules_dst / rule_src.name)

# 3. Host-local MCP config: preserve existing; optionally seed when absent
mcp_dst = plugin_root / "mcp_config.json"
mcp_tpl = gemini_src / "mcp_config.template.json"
if mcp_dst.exists() or mcp_dst.is_symlink():
    record("preserve_host_local", mcp_dst, "existing mcp_config.json untouched")
elif seed_mcp and mcp_tpl.is_file():
    if dry_run:
        record("seed_mcp_template", mcp_dst, f"from {mcp_tpl}")
    else:
        rendered = mcp_tpl.read_text(encoding="utf-8").replace("${HOME}", str(Path.home()))
        mcp_data = json.loads(rendered)
        if not (hwp_checkout / "scripts" / "claude-browser-config.mjs").is_file():
            mcp_data.get("mcpServers", {}).pop("hwp-browser", None)
        mcp_dst.parent.mkdir(parents=True, exist_ok=True)
        mcp_dst.write_text(json.dumps(mcp_data, indent=2) + "\n", encoding="utf-8")
        mcp_dst.chmod(0o600)
        record("seed_mcp_template", mcp_dst, f"from {mcp_tpl}")

# 4. Skills from agent-skills/skills/gemini + optional hwp-agent-edit
if not guidance_only:
    if skills_dst.is_dir():
        for existing in sorted(skills_dst.iterdir()):
            if existing.is_symlink():
                link_target = os.readlink(existing)
                managed_origin = (
                    "/agent-skills/skills/" in link_target
                    or link_target.endswith("/skills/hwp-agent-edit")
                )
                if existing.name not in desired_skills and (not existing.exists() or managed_origin):
                    if dry_run:
                        record("prune_skill_link", existing, f"was -> {link_target}")
                    else:
                        existing.unlink()
                        record("prune_skill_link", existing, f"was -> {link_target}")
    for name, src in sorted(desired_skills.items()):
        ensure_link(src, skills_dst / name)

# 5. Optional: disable dead orca-status hook when ~/.orca hook script is absent
if disable_orca:
    orca_script = Path.home() / ".orca" / "agent-hooks" / "antigravity-hook.sh"
    global_hooks = config_dir / "hooks.json"
    if not orca_script.exists() and global_hooks.is_file():
        hooks_data = json.loads(global_hooks.read_text(encoding="utf-8"))
        orca_entry = hooks_data.get("orca-status")
        if isinstance(orca_entry, dict) and orca_entry.get("enabled", True) is not False:
            if dry_run:
                record("disable_dead_orca_hook", global_hooks, "set orca-status.enabled = false")
            else:
                stash_copy = restore_root / "global_hooks.json.before"
                stash_copy.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(global_hooks, stash_copy)
                orca_entry["enabled"] = False
                global_hooks.write_text(json.dumps(hooks_data, indent=2) + "\n", encoding="utf-8")
                record("disable_dead_orca_hook", global_hooks, f"saved original to {stash_copy}")

# 6. Invariant check: config.json untouched
after_stat = (config_json.stat().st_mtime_ns, config_json.stat().st_size) if config_json.exists() else None
if config_json_stat != after_stat:
    sys.stderr.write("[ERR ] Invariant violation: config.json metadata changed!\n")
    raise SystemExit(2)

print(
    f"\nAntigravity (Gemini) installation summary ({'dry-run' if dry_run else 'applied'})\n"
    f"  plugin root:    {plugin_root}\n"
    f"  guidance rules: {gemini_src / 'rules'} ({len(managed_rules)} files)\n"
    f"  skills scope:   {'unchanged (--guidance-only)' if guidance_only else str(skills_home / 'skills' / 'gemini')}\n"
    f"  config.json:    untouched\n"
)
PY
