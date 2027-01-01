"""Tests for agent-guard, agy_agent_guard.py, and install_agent_guard_hooks.py."""
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

DOT_ROOT = Path(__file__).resolve().parents[1]
HOOK = DOT_ROOT / 'bin/agent-guard'
AGY_HOOK = DOT_ROOT / 'ai/gemini/hooks/agy_agent_guard.py'
HOOK_INSTALLER = DOT_ROOT / 'bin/install_agent_guard_hooks.py'

DENIED = [
    'git reset --hard',
    'git -C "$d" reset --hard -q',  # ran unblocked in a throwaway repository on 2026-11-13
    'git -C "$d" clean -fd',  # ran unblocked in a throwaway repository on 2026-11-13
    'git clean --force -x',
    'git stash',
    'git stash pop',
    'git checkout -- .',
    'git checkout -f main',
    'git restore .',
    'git restore -SW :/',
    'git switch --discard-changes main',
    'cd repo && GIT_PAGER=cat /usr/bin/git reset --hard HEAD~1',
    'if true; then sudo git clean -fdx; fi',
    "ssh server 'cd repo && git clean -fdx'",
    'ssh -o BatchMode=yes server git stash',
    'bash -lc "git checkout ."',
    'echo start\ngit reset --hard\necho done',
]
ALLOWED = [
    'git status --short',
    'git reset --soft HEAD~1',
    'git clean -n -fd',
    'git stash list',
    'git stash show -p',
    'git checkout -- src/tool.py',
    'git checkout -b fix',
    'git restore src/tool.py',
    'git restore --staged .',
    'git switch -c fix',
    'git commit -m "explain why git reset --hard is blocked; git clean -fd too"',
    'grep -n "git clean -fd" notes.md',
    'echo "git stash"',
    "ssh server 'git status'",
]
SPEND_DENIED = [
    'python3 -m leadatlas_policy.cli runpod-launch --config cfg.toml --approve-spend 24.00',
    'python3 -m swarm_harness.cli matrix start cfg.toml --approve-spend 100',
    'python3 src/agentic_opt/runpod_campaign.py --batch b1',
    'python3 scripts/run_stage_a_suite.py --suite v1',
    'python3 d2_literature/src/openai_extractor.py --batch b1',
    'swarm-harness live-smoke --model gpt-6-luna',
    'curl -X POST https://api.runpod.io/v2/pods -d \'{"name":"x"}\'',
    'curl -s https://api.openai.com/v1/responses -d \'{"model":"gpt-6-luna"}\'',
    'bash -lc "python3 -m leadatlas_policy.cli runpod-launch --config cfg.toml"',
]
SPEND_ALLOWED = [
    'spend-run --purpose "LeadAtlas phase2" -- python3 -m leadatlas_policy.cli runpod-launch --approve-spend 24.00',
    'SPEND_SESSION_ID=sess-123 python3 -m swarm_harness.cli matrix start cfg.toml --approve-spend 100',
    'python3 -m leadatlas_policy.cli settle-finalize --batch-root runs/wave2',
    'python3 -m leadatlas_policy.cli audit-pods',
    'python3 -m leadatlas_policy.cli runpod-plan --config cfg.toml',
    'python3 -m swarm_harness.cli matrix status cfg.toml',
    'python3 -m swarm_harness.cli matrix plan cfg.toml',
    'spend-evidence reconcile --settle',
    'grep -n "runpod-launch" README.md',
    'git commit -m "document runpod-launch and --approve-spend"',
    'pytest tests/test_runpod_campaign.py',
    'python3 -m unittest tests/test_spend.py',
    'curl -s https://api.runpod.io/v2/pods',
    'uv run ruff check src/agentic_opt/runpod_campaign.py',
    'python3 -I -m ruff check src/agentic_opt/runpod_campaign.py',
    'python3 -c "from pathlib import Path; print(len(Path(\'src/agentic_opt/runpod_campaign.py\').read_text()))"',
    '/home/user/.local/bin/spend-run --purpose "test" -- python3 src/agentic_opt/runpod_campaign.py --batch b1',
    'cd /workspace && /home/user/.local/bin/spend-run --purpose "test" -- python3 src/agentic_opt/runpod_campaign.py --batch b1',
]


def make_isolated_env(home: Path, config_dir: Path, with_spend_run: bool = False) -> dict[str, str]:
    env = {
        'HOME': str(home),
        'PATH': '/usr/bin:/bin',
        'AGENT_GUARD_CONFIG': str(config_dir),
        'DOT_HOME': str(DOT_ROOT),
    }
    if with_spend_run:
        local_bin = home / '.local' / 'bin'
        local_bin.mkdir(parents=True, exist_ok=True)
        spend_run = local_bin / 'spend-run'
        spend_run.write_text('#!/bin/sh\nexit 0\n', encoding='utf-8')
        spend_run.chmod(spend_run.stat().st_mode | stat.S_IXUSR)
        env['PATH'] = f'{local_bin}:{env["PATH"]}'
    return env


class GitRuleTest(unittest.TestCase):
    def decision(self, tool_name, tool_input):
        payload = {'hook_event_name': 'PreToolUse', 'tool_name': tool_name, 'tool_input': tool_input}
        result = subprocess.run([sys.executable, '-I', str(HOOK), 'git'], input=json.dumps(payload),
                                capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout) if result.stdout.strip() else None

    def test_destructive_commands_are_denied_with_hard_limits_citation(self):
        for command in DENIED:
            with self.subTest(command=command):
                decision = self.decision('Bash', {'command': command})
                self.assertIsNotNone(decision)
                self.assertEqual(decision['hookSpecificOutput']['permissionDecision'], 'deny')
                self.assertIn('(AGENTS.md, Hard Limits)', decision['systemMessage'])
                self.assertNotIn('Environment and tools', decision['systemMessage'])

    def test_other_commands_pass(self):
        for command in ALLOWED:
            with self.subTest(command=command):
                self.assertIsNone(self.decision('Bash', {'command': command}))

    def test_codex_tool_names_and_list_commands(self):
        self.assertIsNotNone(self.decision('mcp__app__exec_command', {'cmd': 'git stash'}))
        self.assertIsNotNone(self.decision('shell', {'command': ['bash', '-lc', 'git reset --hard']}))
        self.assertIsNone(self.decision('Read', {'command': 'git reset --hard'}))

    def test_unbalanced_quotes_fall_back_without_error(self):
        self.assertIsNone(self.decision('Bash', {'command': "echo user's note\ngit status"}))
        self.assertIsNotNone(self.decision('Bash', {'command': "echo user's note\ngit reset --hard"}))


class SpendRuleTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.home_with = self.root / 'home-with-spend'
        self.home_without = self.root / 'home-without-spend'
        self.cfg = self.root / 'cfg'
        self.home_with.mkdir()
        self.home_without.mkdir()
        self.cfg.mkdir()
        self.env_with = make_isolated_env(self.home_with, self.cfg, with_spend_run=True)
        self.env_without = make_isolated_env(self.home_without, self.cfg, with_spend_run=False)

    def decision(self, tool_name, tool_input, *, rule='spend', env=None):
        payload = {'hook_event_name': 'PreToolUse', 'tool_name': tool_name, 'tool_input': tool_input}
        result = subprocess.run([sys.executable, '-I', str(HOOK), rule], input=json.dumps(payload),
                                capture_output=True, text=True, check=False, env=env or self.env_with)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout) if result.stdout.strip() else None

    def test_unwrapped_paid_launches_are_denied_when_spend_run_exists(self):
        for command in SPEND_DENIED:
            with self.subTest(command=command):
                decision = self.decision('Bash', {'command': command})
                self.assertIsNotNone(decision)
                self.assertEqual(decision['hookSpecificOutput']['permissionDecision'], 'deny')

    def test_spend_guard_is_inactive_when_spend_run_is_missing(self):
        for command in SPEND_DENIED:
            with self.subTest(command=command):
                self.assertIsNone(self.decision('Bash', {'command': command}, rule='spend', env=self.env_without))
                self.assertIsNone(self.decision('exec_command', {'cmd': command}, rule='pre-tool', env=self.env_without))
        payload = {'toolCall': {'name': 'run_command', 'args': {'CommandLine': SPEND_DENIED[5]}}}
        res = subprocess.run([sys.executable, '-I', str(AGY_HOOK)], input=json.dumps(payload),
                             capture_output=True, text=True, check=False, env=self.env_without)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(json.loads(res.stdout)['decision'], 'allow')

    def test_wrapped_and_readonly_commands_pass(self):
        for command in SPEND_ALLOWED:
            with self.subTest(command=command):
                self.assertIsNone(self.decision('Bash', {'command': command}))

    def test_agy_adapter_blocks_and_allows_spend_when_spend_run_exists(self):
        denied_payload = {'toolCall': {'name': 'run_command', 'args': {'CommandLine': SPEND_DENIED[0]}}}
        res1 = subprocess.run([sys.executable, '-I', str(AGY_HOOK)], input=json.dumps(denied_payload),
                              capture_output=True, text=True, check=False, env=self.env_with)
        self.assertEqual(res1.returncode, 0, res1.stderr)
        self.assertEqual(json.loads(res1.stdout)['decision'], 'deny')

        allowed_payload = {'toolCall': {'name': 'run_command', 'args': {'CommandLine': SPEND_ALLOWED[0]}}}
        res2 = subprocess.run([sys.executable, '-I', str(AGY_HOOK)], input=json.dumps(allowed_payload),
                              capture_output=True, text=True, check=False, env=self.env_with)
        self.assertEqual(res2.returncode, 0, res2.stderr)
        self.assertEqual(json.loads(res2.stdout)['decision'], 'allow')

    def test_pre_tool_unified_mode_covers_codex_exec(self):
        for tool_name in ('Bash', 'exec', 'exec_command', 'shell', 'local_shell', 'unified_exec'):
            for cmd in ('git reset --hard', SPEND_DENIED[0]):
                with self.subTest(tool=tool_name, cmd=cmd):
                    decision = self.decision(tool_name, {'command': cmd}, rule='pre-tool')
                    self.assertIsNotNone(decision)
                    self.assertEqual(decision['hookSpecificOutput']['permissionDecision'], 'deny')
        self.assertIsNone(self.decision('exec', {'command': SPEND_ALLOWED[0]}, rule='pre-tool'))


class IdentifiersLoginScanAndAgyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.home = self.root / 'home'
        self.cfg = self.root / 'cfg'
        self.home.mkdir()
        self.cfg.mkdir()
        (self.cfg / 'identifiers').write_text('alice.test@example.invalid\n', encoding='utf-8')
        (self.cfg / 'login-hosts').write_text('hpc-login\n', encoding='utf-8')
        self.env = make_isolated_env(self.home, self.cfg, with_spend_run=False)

    def run_guard(self, rule, tool_name, tool_input):
        payload = {'hook_event_name': 'PreToolUse', 'tool_name': tool_name, 'tool_input': tool_input}
        res = subprocess.run([sys.executable, '-I', str(HOOK), rule], input=json.dumps(payload),
                             capture_output=True, text=True, check=False, env=self.env)
        self.assertEqual(res.returncode, 0, res.stderr)
        return json.loads(res.stdout) if res.stdout.strip() else None

    def run_agy(self, tool_name, args):
        payload = {'toolCall': {'name': tool_name, 'args': args}}
        res = subprocess.run([sys.executable, '-I', str(AGY_HOOK)], input=json.dumps(payload),
                             capture_output=True, text=True, check=False, env=self.env)
        self.assertEqual(res.returncode, 0, res.stderr)
        return json.loads(res.stdout)

    def test_codex_shell_tools_block_identifier_in_network_command(self):
        cmd = 'curl -s https://example.org/?u=alice.test@example.invalid'
        for tool_name in ('Bash', 'exec', 'exec_command', 'mcp__codex__exec_command',
                          'shell', 'shell_command', 'local_shell', 'unified_exec', 'run_command'):
            with self.subTest(tool=tool_name):
                dec = self.run_guard('pre-tool', tool_name, {'command': cmd})
                self.assertIsNotNone(dec)
                self.assertEqual(dec['hookSpecificOutput']['permissionDecision'], 'deny')
                self.assertIsNone(self.run_guard('pre-tool', tool_name, {'command': 'echo alice.test@example.invalid'}))

    def test_delegation_tools_block_identifier(self):
        for tool_name in ('delegate_task', 't3_thread_send', 't3_thread_launch', 'spawn_agent', 'Agent'):
            with self.subTest(tool=tool_name):
                dec = self.run_guard('pre-tool', tool_name, {'prompt': 'Contact alice.test@example.invalid'})
                self.assertIsNotNone(dec)
                self.assertEqual(dec['hookSpecificOutput']['permissionDecision'], 'deny')
                self.assertIsNone(self.run_guard('pre-tool', tool_name, {'prompt': 'Run unit tests'}))

    def test_login_scan_covers_codex_shell_tools(self):
        cmd = "ssh hpc-login 'find / -name foo'"
        for tool_name in ('Bash', 'exec', 'exec_command', 'shell', 'local_shell', 'unified_exec'):
            with self.subTest(tool=tool_name):
                dec = self.run_guard('login-scan', tool_name, {'command': cmd})
                self.assertIsNotNone(dec)
                self.assertEqual(dec['hookSpecificOutput']['permissionDecision'], 'deny')
                self.assertIn('Hard Limits', dec['systemMessage'])

    def test_agy_adapter_blocks_t3_delegation_identifiers(self):
        for tool_name in ('delegate_task', 't3_thread_send', 't3_thread_launch', 'invoke_subagent', 'search_web'):
            with self.subTest(tool=tool_name):
                out = self.run_agy(tool_name, {'prompt': 'email alice.test@example.invalid'})
                self.assertEqual(out['decision'], 'deny')
                ok = self.run_agy(tool_name, {'prompt': 'check build status'})
                self.assertEqual(ok['decision'], 'allow')

    def test_agy_adapter_catastrophic_rm_and_tmp_dotgit_exemption(self):
        for cmd in [
            'rm -rf /',
            'rm -rf ~',
            'rm -rf /Volumes/ExternalSSD',
            'rm -rf .git',
            'rm -rf repo/.git',
            'rm -rf /tmp/../Users/someone/repo/.git',
            'rm -rf /tmp/..',
            'rm -rf *',
        ]:
            with self.subTest(denied=cmd):
                self.assertEqual(self.run_agy('run_command', {'CommandLine': cmd})['decision'], 'deny')
        for cmd in [
            'rm -rf /tmp/build-out',
            'rm -rf /tmp/foo/.git',
            'rm -rf /tmp/foo/bar/.git/',
            'rm -rf /private/tmp/scratch-repo/.git',
            'rm -rf /Volumes/ExternalSSD/scratch/tmp-dir',
            'rm -f build.log',
        ]:
            with self.subTest(allowed=cmd):
                self.assertEqual(self.run_agy('run_command', {'CommandLine': cmd})['decision'], 'allow')


class InstallAgentGuardHooksTest(unittest.TestCase):
    def test_registers_single_codex_pre_tool_handler_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            codex_home = Path(tmp) / '.codex'
            res1 = subprocess.run([sys.executable, str(HOOK_INSTALLER), '--codex-home', str(codex_home)],
                                  capture_output=True, text=True, check=False)
            self.assertEqual(res1.returncode, 0, res1.stderr)
            hooks_path = codex_home / 'hooks.json'
            data = json.loads(hooks_path.read_text(encoding='utf-8'))
            self.assertNotIn('SessionStart', data['hooks'])
            groups = data['hooks']['PreToolUse']
            self.assertEqual(len(groups), 1)
            self.assertIn('delegate_task', groups[0]['matcher'])
            self.assertIn('t3_thread_send', groups[0]['matcher'])
            self.assertIn('t3_thread_launch', groups[0]['matcher'])
            self.assertIn('pre-tool', groups[0]['hooks'][0]['command'])
            self.assertFalse((Path(tmp) / '.claude').exists())

            res2 = subprocess.run([sys.executable, str(HOOK_INSTALLER), '--codex-home', str(codex_home)],
                                  capture_output=True, text=True, check=False)
            self.assertEqual(res2.returncode, 0, res2.stderr)
            self.assertIn(': unchanged', res2.stdout)


if __name__ == '__main__':
    unittest.main()
