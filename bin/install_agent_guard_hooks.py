#!/usr/bin/env python3
"""Register the unified `agent-guard pre-tool` PreToolUse handler in host-local Codex hooks.json."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shlex
import stat
import sys
import tempfile

PRE_TOOL_MATCHER = (
    'Bash|exec|.*exec_command|shell|shell_command|local_shell|unified_exec|run_command|'
    'Agent|Task|spawn_agent|send_input|delegate_task|t3_thread_send|t3_thread_launch|'
    'WebFetch|WebSearch|web_run|web_search'
)
CONFIG = Path.home() / '.config' / 'agent-guard'


def publish(path, before, encoded, label='agent-guard'):
    if before == encoded:
        print(str(path) + ': unchanged')
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    if (path.read_bytes() if path.exists() else None) != before:
        raise ValueError('Configuration changed while preparing: ' + str(path))
    mode = stat.S_IMODE(path.stat().st_mode) if before is not None else 0o600
    if before is not None:
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
        backup = path.with_name(path.name + '.' + label + '-backup-' + stamp)
        with backup.open('xb') as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(before)
            stream.flush()
            os.fsync(stream.fileno())
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.' + label + '-', delete=False) as stream:
            temporary = Path(stream.name)
            os.fchmod(stream.fileno(), mode)
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        if (path.read_bytes() if path.exists() else None) != before:
            raise ValueError('Configuration changed before publication: ' + str(path))
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()
    print(str(path) + ': installed')


def prepare(path, hook):
    before = path.read_bytes() if path.exists() else None
    config = json.loads(before) if before is not None else {}
    groups = config.setdefault('hooks', {}).setdefault('PreToolUse', [])
    command = shlex.join([sys.executable, '-I', str(hook), 'pre-tool'])
    existing = next(
        (group for group in groups if any(handler.get('command') == command for handler in group.get('hooks', []))),
        None,
    )
    if existing is not None:
        existing['matcher'] = PRE_TOOL_MATCHER
    else:
        # Appending keeps the indexes, and so the Codex trust entries, of existing handlers.
        groups.append({
            'matcher': PRE_TOOL_MATCHER,
            'hooks': [{'type': 'command', 'command': command, 'timeout': 10}],
        })
    encoded = (json.dumps(config, ensure_ascii=False, indent=2) + '\n').encode()
    return before, encoded


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--codex-home', type=Path, default=Path.home() / '.codex')
    args = parser.parse_args()
    hook = Path(__file__).resolve().with_name('agent-guard')
    destination = args.codex_home / 'hooks.json'
    before, encoded = prepare(destination, hook)
    publish(destination, before, encoded, label='agent-guard')
    for name in ['login-hosts', 'identifiers']:
        if not (CONFIG / name).exists():
            print(f'{CONFIG / name} is missing; that rule stays inactive until it exists')
    print('Codex requires review and trust of new handlers through /hooks. Existing trust is preserved.')


if __name__ == '__main__':
    main()
