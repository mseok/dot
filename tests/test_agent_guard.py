"""agent-guard git denies commands that discard uncommitted or untracked work and lets other commands through."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

HOOK = Path(__file__).resolve().parents[1] / 'bin/agent-guard'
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


class GitRuleTest(unittest.TestCase):
    def decision(self, tool_name, tool_input):
        payload = {'hook_event_name': 'PreToolUse', 'tool_name': tool_name, 'tool_input': tool_input}
        result = subprocess.run([sys.executable, '-I', str(HOOK), 'git'], input=json.dumps(payload),
                                capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout) if result.stdout.strip() else None

    def test_destructive_commands_are_denied(self):
        for command in DENIED:
            with self.subTest(command=command):
                decision = self.decision('Bash', {'command': command})
                self.assertEqual(decision['hookSpecificOutput']['permissionDecision'], 'deny')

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
    '/Users/mseok/.local/bin/spend-run --purpose "test" -- python3 src/agentic_opt/runpod_campaign.py --batch b1',
    'cd /workspace && /Users/mseok/.local/bin/spend-run --purpose "test" -- python3 src/agentic_opt/runpod_campaign.py --batch b1',
]
AGY_HOOK = Path(__file__).resolve().parents[1] / 'ai/gemini/hooks/agy_agent_guard.py'


class SpendRuleTest(unittest.TestCase):
    def decision(self, tool_name, tool_input):
        payload = {'hook_event_name': 'PreToolUse', 'tool_name': tool_name, 'tool_input': tool_input}
        result = subprocess.run([sys.executable, '-I', str(HOOK), 'spend'], input=json.dumps(payload),
                                capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout) if result.stdout.strip() else None

    def test_unwrapped_paid_launches_are_denied(self):
        for command in SPEND_DENIED:
            with self.subTest(command=command):
                decision = self.decision('Bash', {'command': command})
                self.assertIsNotNone(decision)
                self.assertEqual(decision['hookSpecificOutput']['permissionDecision'], 'deny')

    def test_wrapped_and_readonly_commands_pass(self):
        for command in SPEND_ALLOWED:
            with self.subTest(command=command):
                self.assertIsNone(self.decision('Bash', {'command': command}))

    def test_agy_adapter_blocks_and_allows_spend(self):
        denied_payload = {'toolCall': {'name': 'run_command', 'args': {'CommandLine': SPEND_DENIED[0]}}}
        res1 = subprocess.run([sys.executable, '-I', str(AGY_HOOK)], input=json.dumps(denied_payload),
                              capture_output=True, text=True, check=False)
        self.assertEqual(res1.returncode, 0, res1.stderr)
        self.assertEqual(json.loads(res1.stdout)['decision'], 'deny')

        allowed_payload = {'toolCall': {'name': 'run_command', 'args': {'CommandLine': SPEND_ALLOWED[0]}}}
        res2 = subprocess.run([sys.executable, '-I', str(AGY_HOOK)], input=json.dumps(allowed_payload),
                              capture_output=True, text=True, check=False)
        self.assertEqual(res2.returncode, 0, res2.stderr)
        self.assertEqual(json.loads(res2.stdout)['decision'], 'allow')

    def test_agy_adapter_blocks_catastrophic_rm_and_allows_scoped_rm(self):
        for cmd in ['rm -rf /', 'rm -rf ~', 'rm -rf /Volumes/ExternalSSD', 'rm -rf .git', 'rm -rf *']:
            with self.subTest(denied=cmd):
                payload = {'toolCall': {'name': 'run_command', 'args': {'CommandLine': cmd}}}
                res = subprocess.run([sys.executable, '-I', str(AGY_HOOK)], input=json.dumps(payload),
                                     capture_output=True, text=True, check=False)
                self.assertEqual(res.returncode, 0, res.stderr)
                self.assertEqual(json.loads(res.stdout)['decision'], 'deny')
        for cmd in ['rm -rf /tmp/build-out', 'rm -rf /Volumes/ExternalSSD/scratch/tmp-dir', 'rm -f build.log']:
            with self.subTest(allowed=cmd):
                payload = {'toolCall': {'name': 'run_command', 'args': {'CommandLine': cmd}}}
                res = subprocess.run([sys.executable, '-I', str(AGY_HOOK)], input=json.dumps(payload),
                                     capture_output=True, text=True, check=False)
                self.assertEqual(res.returncode, 0, res.stderr)
                self.assertEqual(json.loads(res.stdout)['decision'], 'allow')

    def test_pre_tool_unified_mode_covers_codex_exec(self):
        for tool_name in ('Bash', 'exec', 'exec_command'):
            for cmd in ('git reset --hard', SPEND_DENIED[0]):
                with self.subTest(tool=tool_name, cmd=cmd):
                    payload = {'hook_event_name': 'PreToolUse', 'tool_name': tool_name, 'tool_input': {'command': cmd}}
                    res = subprocess.run([sys.executable, '-I', str(HOOK), 'pre-tool'], input=json.dumps(payload),
                                         capture_output=True, text=True, check=False)
                    self.assertEqual(res.returncode, 0, res.stderr)
                    self.assertEqual(json.loads(res.stdout)['hookSpecificOutput']['permissionDecision'], 'deny')
        ok_payload = {'hook_event_name': 'PreToolUse', 'tool_name': 'exec', 'tool_input': {'command': SPEND_ALLOWED[0]}}
        res = subprocess.run([sys.executable, '-I', str(HOOK), 'pre-tool'], input=json.dumps(ok_payload),
                             capture_output=True, text=True, check=False)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stdout.strip(), '')


if __name__ == '__main__':
    unittest.main()
