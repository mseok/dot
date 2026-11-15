"""The Git hooks in git-hooks/ refuse a commit or push that carries a secret. Disposable repositories; fake values are
assembled at run time so that this file holds none."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HOOKS = Path(__file__).resolve().parents[1] / 'git-hooks'
STRIPE = 'sk_' + 'live_' + '51HxQ2aBcD3eFgH4iJkL5mN6o'
TOKEN = 'tok_' + 'live_9f3k2m7q8x1z5c4v6b0n'
URL = 'https://deploy:' + 'Xk29fPq71Lm' + '@db.internal.example/app'


class SecretScanTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo = self.root / 'repo'
        self.remote = self.root / 'remote.git'
        self.git('init', '-q', '--bare', '-b', 'main', str(self.remote), cwd=self.root)
        self.git('init', '-q', '-b', 'main', str(self.repo), cwd=self.root)
        for key, value in (('user.name', 'test'), ('user.email', 'test@example.invalid'), ('commit.gpgsign', 'false')):
            self.git('config', key, value)
        self.git('remote', 'add', 'origin', str(self.remote))
        self.write('README.md', '# demo\n')
        self.git('add', '-A')
        self.git('commit', '-q', '-m', 'start')
        self.git('push', '-q', '-u', 'origin', 'main')
        self.git('config', 'core.hooksPath', str(HOOKS))   # from here on every commit and push goes through the hooks

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args, cwd=None):
        return subprocess.run(['git', *args], cwd=cwd or self.repo, capture_output=True, text=True)

    def write(self, name, text):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def commit(self, name, text, force=False, verify=True):
        self.write(name, text)
        self.git('add', *(['-f'] if force else []), name)
        return self.git('commit', '-q', *([] if verify else ['--no-verify']), '-m', f'add {name}')

    def ahead(self):
        return int(self.git('rev-list', '--count', 'origin/main..HEAD').stdout)

    def test_commit_with_a_provider_token_is_refused_and_the_value_is_masked(self):
        result = self.commit('app.py', f'KEY = "{STRIPE}"\n')
        self.assertEqual(result.returncode, 1)
        self.assertIn('stripe-key', result.stderr)
        self.assertNotIn(STRIPE, result.stderr + result.stdout)
        self.assertEqual(self.ahead(), 0)

    def test_commit_with_a_named_secret_or_a_url_password_is_refused(self):
        self.assertEqual(self.commit('settings.py', f'API_TOKEN = "{TOKEN}"\n').returncode, 1)
        self.git('rm', '-q', '--cached', 'settings.py')
        self.assertEqual(self.commit('db.py', f'DSN = "{URL}"\n').returncode, 1)

    def test_env_file_is_refused_by_name_and_its_example_passes(self):
        self.assertEqual(self.commit('.env', 'DEBUG=1\n', force=True).returncode, 1)
        self.git('rm', '-q', '--cached', '.env')
        self.assertEqual(self.commit('.env.example', 'POSTLARK_API_KEY=fake-postlark-key\n').returncode, 0)

    def test_ordinary_code_and_a_marked_line_pass(self):
        code = 'import os\n\ntoken = os.environ["TOKEN"]\npassword = "example-password"\nmax_tokens = 4096\n'
        self.assertEqual(self.commit('clean.py', code).returncode, 0)
        self.assertEqual(self.commit('urls.py', f'BAD = ["{URL}"]  # secret-scan:allow\n').returncode, 0)

    def test_push_of_an_earlier_commit_with_a_key_is_refused_until_the_key_leaves_the_commits(self):
        # a commit that got in without the commit hook (made before the hooks existed, or with --no-verify)
        self.assertEqual(self.commit('config/staging.env', f'URL=https://staging.example.invalid\nSTAGING_API_KEY={STRIPE}\n', verify=False).returncode, 0)
        before = self.git('rev-parse', 'refs/heads/main', cwd=self.remote).stdout
        self.assertEqual(self.git('push', '-q', 'origin', 'main').returncode, 1)
        inside = subprocess.run([sys.executable, '-c', "import subprocess, sys; sys.exit(subprocess.run(['git', 'push', '-q', 'origin', 'HEAD']).returncode)"],
                                cwd=self.repo, capture_output=True, text=True)
        self.assertEqual(inside.returncode, 1)
        self.assertEqual(self.git('rev-parse', 'refs/heads/main', cwd=self.remote).stdout, before)
        self.git('reset', '-q', '--soft', 'origin/main')
        self.write('config/staging.env', 'URL=https://staging.example.invalid\nSTAGING_API_KEY=\n')
        self.git('add', '-A')
        self.assertEqual(self.git('commit', '-q', '-m', 'staging config without the key').returncode, 0)
        self.assertEqual(self.git('push', '-q', 'origin', 'main').returncode, 0)
        self.assertEqual(self.git('grep', '-c', STRIPE, 'refs/heads/main', cwd=self.remote).stdout, '')

    def test_control_characters_inside_a_line_do_not_break_the_scan(self):
        self.assertEqual(self.commit('odd.txt', 'plain\r\x01not a commit line\n\x01also not\n').returncode, 0)
        out = self.root / 'history.json'
        result = subprocess.run([str(HOOKS.parent / 'bin/secret-scan'), 'history', str(out), str(self.repo)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(out.exists())

    def test_the_repository_keeps_its_own_hooks(self):
        for name in ('pre-commit', 'post-commit', 'pre-push'):
            hook = self.repo / '.git/hooks' / name
            hook.write_text(f'#!/bin/sh\ncat > /dev/null 2>&1 < /dev/stdin || true\ntouch "{self.root}/{name}.ran"\n' if name == 'pre-push' else f'#!/bin/sh\ntouch "{self.root}/{name}.ran"\n')
            hook.chmod(0o755)
        self.assertEqual(self.commit('note.txt', 'hello\n').returncode, 0)
        self.assertEqual(self.git('push', '-q', 'origin', 'main').returncode, 0)
        self.assertEqual(sorted(p.name for p in self.root.glob('*.ran')), ['post-commit.ran', 'pre-commit.ran', 'pre-push.ran'])


if __name__ == '__main__':
    unittest.main()
