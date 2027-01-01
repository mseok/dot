#!/usr/bin/env bash
# Install the repository-managed Antigravity (Gemini) rules, skills manifest,
# and safety-hooks plugin without touching ~/.gemini/config/config.json or
# host-local credentials/MCP settings.
#
# T3 Code bridges ~/.gemini/{AGENTS.md,GEMINI.md,config/rules,config/skills,config/skills.json}
# into its isolated --gemini-dir profile (NOT config/plugins/). Placing rules in
# $GEMINI_CONFIG_DIR/rules/ and skills in $GEMINI_CONFIG_DIR/skills.json ensures
# 100% loading in both T3 Code Antigravity ACP and standalone `agy` CLI with zero
# double-loading, while keeping plugins/migrated-settings clean for standalone hooks.
#
# Managed by this script (inside $GEMINI_CONFIG_DIR):
#   rules/AGENTS.md                                  -> $DOT_HOME/ai/codex/AGENTS.md
#   rules/<other>.md                                 -> $DOT_HOME/ai/gemini/rules/<other>.md
#   skills.json                                      -> entries for $AGENT_SKILLS_HOME/skills/gemini
#                                                       (+ $HWP_CHECKOUT/skills [hwp-agent-edit] when present)
#   plugins/$PLUGIN_DIR/plugin.json                  -> $DOT_HOME/ai/gemini/plugin.json
#   plugins/$PLUGIN_DIR/hooks.json                   -> $DOT_HOME/ai/gemini/hooks.json
#   plugins/$PLUGIN_DIR/hooks/agy_agent_guard.py     -> $DOT_HOME/ai/gemini/hooks/agy_agent_guard.py
#
# Deliberately not managed here:
#   $GEMINI_CONFIG_DIR/config.json (NEVER read or modified), authentication,
#   projects/*.json, other plugins, and MCP servers (managed in T3 Code).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DOT_HOME="$(cd "$SCRIPT_DIR/.." && pwd)"
AGENT_SKILLS_HOME="${AGENT_SKILLS_HOME:-$HOME/agent-skills}"
GEMINI_CONFIG_DIR="${GEMINI_CONFIG_DIR:-$HOME/.gemini/config}"
HWP_CHECKOUT="${HWP_CHECKOUT:-}"
PLUGIN_DIR="migrated-settings"
RESTORE_DIR=""
GUIDANCE_ONLY=0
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
  --hwp-checkout PATH        hwp-local-editor checkout (default: auto-detect ~/src/hwp-local-editor,
                             <dot-home>/../src/hwp-local-editor, then /Volumes/ExternalSSD/inbox/hwp-local-editor).
  --plugin-dir NAME          Hooks plugin directory name (default: migrated-settings).
  --restore-dir PATH         Directory where replaced non-symlink files are moved.
  --guidance-only            Install rules and hooks plugin without changing skills.json.
  --check                    Verify installed rules, skills.json, and hooks plugin symlinks;
                             exit 0 (ok) or 1 (mismatch/broken).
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
export GUIDANCE_ONLY DRY_RUN CHECK_MODE

python3 - <<'PY'
from __future__ import annotations

import datetime
import json
import os
from pathlib import Path
import shutil
import sys

dot_home = Path(os.environ["DOT_HOME"]).expanduser().resolve()
skills_home = Path(os.environ["AGENT_SKILLS_HOME"]).expanduser().resolve()
config_dir = Path(os.environ["GEMINI_CONFIG_DIR"]).expanduser()
hwp_raw = os.environ.get("HWP_CHECKOUT", "").strip()
plugin_name = os.environ["PLUGIN_DIR"]
guidance_only = os.environ["GUIDANCE_ONLY"] == "1"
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
shared_guidance = (dot_home / "ai" / "codex" / "AGENTS.md").resolve()
if (gemini_src / "rules" / "AGENTS.md").resolve() != shared_guidance:
    sys.stderr.write(f"[ERR ] Gemini rules/AGENTS.md must link to {shared_guidance}\n")
    raise SystemExit(1)


def detect_hwp_checkout(explicit: str) -> Path | None:
    if explicit:
        candidate = Path(explicit).expanduser()
        return candidate.resolve() if (candidate / "skills" / "hwp-agent-edit" / "SKILL.md").is_file() else None
    for candidate in (
        Path.home() / "src" / "hwp-local-editor",
        dot_home.parent / "src" / "hwp-local-editor",
        Path("/Volumes/ExternalSSD/inbox/hwp-local-editor"),
    ):
        if (candidate / "skills" / "hwp-agent-edit" / "SKILL.md").is_file():
            return candidate.resolve()
    return None


hwp_checkout = detect_hwp_checkout(hwp_raw)

config_json = config_dir / "config.json"
config_json_stat = (config_json.stat().st_mtime_ns, config_json.stat().st_size) if config_json.exists() else None

rules_dst = config_dir / "rules"
skills_json_dst = config_dir / "skills.json"
plugin_root = config_dir / "plugins" / plugin_name
plugin_rules_dst = plugin_root / "rules"
plugin_skills_dst = plugin_root / "skills"

managed_rules: dict[str, Path] = {}
for rule_path in sorted((gemini_src / "rules").glob("*.md")):
    # Link AGENTS.md directly to canonical ai/codex/AGENTS.md so realpath & readlink are clear.
    managed_rules[rule_path.name] = shared_guidance if rule_path.name == "AGENTS.md" else rule_path.resolve()

desired_skills_manifest: dict[str, list[dict[str, object]]] = {"entries": []}
desired_skill_count = 0
if not guidance_only:
    gemini_skills_src = skills_home / "skills" / "gemini"
    if not gemini_skills_src.is_dir():
        sys.stderr.write(f"[ERR ] Missing Gemini skills directory: {gemini_skills_src}\n")
        raise SystemExit(1)
    skill_names = [
        entry.name
        for entry in sorted(gemini_skills_src.iterdir())
        if not entry.name.startswith(".") and (entry / "SKILL.md").is_file()
    ]
    desired_skill_count = len(skill_names)
    desired_skills_manifest["entries"].append({"path": str(gemini_skills_src)})
    if hwp_checkout is not None:
        desired_skills_manifest["entries"].append(
            {"path": str(hwp_checkout / "skills"), "include_only": ["hwp-agent-edit"]}
        )
        desired_skill_count += 1

desired_skills_json_text = json.dumps(desired_skills_manifest, ensure_ascii=False, indent=2) + "\n"


def is_managed_rule_link(path: Path) -> bool:
    if not path.is_symlink():
        return False
    target = os.readlink(path)
    return (
        not path.exists()
        or "/ai/gemini/rules/" in target
        or target.endswith("/ai/codex/AGENTS.md")
    )


def is_managed_skill_link(path: Path) -> bool:
    if not path.is_symlink():
        return False
    target = os.readlink(path)
    return (
        not path.exists()
        or "/agent-skills/skills/" in target
        or target.endswith("/skills/hwp-agent-edit")
    )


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

    # 1. T3-bridged global rules
    for name, rule_src in sorted(managed_rules.items()):
        verify_link(rule_src, rules_dst / name)
    for retired in ("agents-part1.md", "agents-part2.md"):
        retired_path = rules_dst / retired
        if retired_path.exists() or retired_path.is_symlink():
            problems.append(f"{retired_path}: obsolete split rule still present")

    # 2. T3-bridged global skills.json
    if not guidance_only:
        if not skills_json_dst.is_file():
            problems.append(f"{skills_json_dst}: missing skills.json")
        else:
            try:
                actual_manifest = json.loads(skills_json_dst.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                problems.append(f"{skills_json_dst}: invalid JSON ({exc})")
            else:
                if actual_manifest != desired_skills_manifest:
                    problems.append(
                        f"{skills_json_dst}: entries mismatch (expected {desired_skills_manifest['entries']})"
                    )
                else:
                    for entry in actual_manifest.get("entries", []):
                        entry_path = Path(entry["path"])
                        if not entry_path.is_dir():
                            problems.append(f"{skills_json_dst}: entry path missing: {entry_path}")
                            continue
                        include_only = entry.get("include_only")
                        if include_only:
                            for skill_name in include_only:
                                if not (entry_path / skill_name / "SKILL.md").is_file():
                                    problems.append(
                                        f"{skills_json_dst}: included skill missing SKILL.md: {entry_path / skill_name}"
                                    )
                        else:
                            found_any = any(
                                (child / "SKILL.md").is_file()
                                for child in entry_path.iterdir()
                                if not child.name.startswith(".")
                            )
                            if not found_any:
                                problems.append(f"{skills_json_dst}: no skills found under {entry_path}")

    # 3. Clean hooks-only plugin for standalone `agy` CLI
    verify_link(gemini_src / "plugin.json", plugin_root / "plugin.json")
    verify_link(gemini_src / "hooks.json", plugin_root / "hooks.json")
    verify_link(gemini_src / "hooks" / "agy_agent_guard.py", plugin_root / "hooks" / "agy_agent_guard.py")

    if plugin_rules_dst.is_dir():
        for entry in sorted(plugin_rules_dst.iterdir()):
            if entry.name in {"agents-part1.md", "agents-part2.md"} or is_managed_rule_link(entry):
                problems.append(f"{entry}: duplicate plugin rule symlink should live only under {rules_dst}")

    if not guidance_only and plugin_skills_dst.is_dir():
        for entry in sorted(plugin_skills_dst.iterdir()):
            if is_managed_skill_link(entry):
                problems.append(f"{entry}: duplicate plugin skill symlink should live only in {skills_json_dst}")

    for scan_root in (rules_dst, plugin_root):
        if scan_root.is_dir():
            for entry in sorted(scan_root.rglob("*")):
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

    skill_note = "skipped (--guidance-only)" if guidance_only else f"{desired_skill_count} skills"
    print(
        f"[OK  ] Antigravity config verified: {config_dir} "
        f"({len(managed_rules)} rules, {skill_note}, hooks plugin ok, 0 broken symlinks)"
    )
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


def remove_if_empty(directory: Path) -> None:
    if not directory.is_dir() or directory.is_symlink():
        return
    if any(directory.iterdir()):
        return
    if dry_run:
        record("rmdir_empty", directory, "now empty")
    else:
        directory.rmdir()
        record("rmdir_empty", directory, "now empty")


# 1. T3-bridged global rules under $GEMINI_CONFIG_DIR/rules/
if rules_dst.is_dir():
    for existing in sorted(rules_dst.iterdir()):
        is_retired_split = existing.name in {"agents-part1.md", "agents-part2.md"}
        if existing.name not in managed_rules and (is_retired_split or is_managed_rule_link(existing)):
            if existing.is_symlink():
                target = os.readlink(existing)
                if not dry_run:
                    existing.unlink()
                record("unlink_obsolete_rule", existing, target)
            else:
                stash_existing(existing)
for name, rule_src in sorted(managed_rules.items()):
    ensure_link(rule_src, rules_dst / name)

# 2. T3-bridged global skills manifest ($GEMINI_CONFIG_DIR/skills.json)
if not guidance_only:
    if skills_json_dst.is_symlink():
        target = os.readlink(skills_json_dst)
        if not dry_run:
            skills_json_dst.unlink()
        record("unlink_skills_json_link", skills_json_dst, f"was -> {target}")
    existing_text = skills_json_dst.read_text(encoding="utf-8") if skills_json_dst.is_file() else None
    if existing_text == desired_skills_json_text:
        record("keep_file", skills_json_dst, f"{desired_skill_count} skills configured")
    else:
        if existing_text is not None:
            stash_existing(skills_json_dst)
        if dry_run:
            record("write_skills_json", skills_json_dst, f"{len(desired_skills_manifest['entries'])} entries")
        else:
            skills_json_dst.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = skills_json_dst.with_name(".skills.json.tmp")
            tmp_path.write_text(desired_skills_json_text, encoding="utf-8")
            os.replace(tmp_path, skills_json_dst)
            record("write_skills_json", skills_json_dst, f"{len(desired_skills_manifest['entries'])} entries")

# 3. Clean hooks-only plugin ($GEMINI_CONFIG_DIR/plugins/$PLUGIN_DIR) for standalone `agy` CLI
ensure_link(gemini_src / "plugin.json", plugin_root / "plugin.json")
ensure_link(gemini_src / "hooks.json", plugin_root / "hooks.json")
ensure_link(gemini_src / "hooks" / "agy_agent_guard.py", plugin_root / "hooks" / "agy_agent_guard.py")

if plugin_rules_dst.is_dir():
    for existing in sorted(plugin_rules_dst.iterdir()):
        if existing.name in {"agents-part1.md", "agents-part2.md"} or is_managed_rule_link(existing):
            if existing.is_symlink():
                target = os.readlink(existing)
                if not dry_run:
                    existing.unlink()
                record("prune_plugin_rule_link", existing, f"moved to {rules_dst} (was -> {target})")
            else:
                stash_existing(existing)
    remove_if_empty(plugin_rules_dst)

if not guidance_only and plugin_skills_dst.is_dir():
    for existing in sorted(plugin_skills_dst.iterdir()):
        if is_managed_skill_link(existing):
            target = os.readlink(existing)
            if not dry_run:
                existing.unlink()
            record("prune_plugin_skill_link", existing, f"moved to {skills_json_dst} (was -> {target})")
    remove_if_empty(plugin_skills_dst)

# 4. Invariant check: config.json untouched
after_stat = (config_json.stat().st_mtime_ns, config_json.stat().st_size) if config_json.exists() else None
if config_json_stat != after_stat:
    sys.stderr.write("[ERR ] Invariant violation: config.json metadata changed!\n")
    raise SystemExit(2)

hwp_note = str(hwp_checkout) if hwp_checkout is not None else "not present on host"
print(
    f"\nAntigravity (Gemini) installation summary ({'dry-run' if dry_run else 'applied'})\n"
    f"  global rules:   {rules_dst} ({len(managed_rules)} files)\n"
    f"  skills config:  {'unchanged (--guidance-only)' if guidance_only else f'{skills_json_dst} ({desired_skill_count} skills)'}\n"
    f"  hwp checkout:   {hwp_note}\n"
    f"  hooks plugin:   {plugin_root}\n"
    f"  config.json:    untouched\n"
)
PY
