"""Tests for install_gemini.sh (T3 Code bridging + HWP auto-detection) and guidance-check."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

DOT_ROOT = Path(__file__).resolve().parents[1]
INSTALL_GEMINI = DOT_ROOT / 'bin/install_gemini.sh'
GUIDANCE_CHECK = DOT_ROOT / 'bin/guidance-check'


def make_skill(root: Path, name: str) -> Path:
    d = root / name
    d.mkdir(parents=True, exist_ok=True)
    (d / 'SKILL.md').write_text(f'---\nname: {name}\ndescription: test\n---\n', encoding='utf-8')
    return d


class InstallGeminiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()
        self.home = self.base / 'home'
        self.home.mkdir()
        self.agent_skills = self.base / 'agent-skills'
        codex_skills = self.agent_skills / 'skills/codex'
        make_skill(codex_skills, 'research-workflow')
        make_skill(codex_skills, 'paper-writing')
        (self.agent_skills / 'skills/gemini').symlink_to('codex', target_is_directory=True)
        self.gemini_cfg = self.home / '.gemini/config'
        self.gemini_cfg.mkdir(parents=True)
        self.config_json = self.gemini_cfg / 'config.json'
        self.config_json.write_text('{"plugins":{"migrated-settings":{"enabled":true}}}\n', encoding='utf-8')

    def run_installer(self, *extra, env_extra=None):
        env = {
            **os.environ,
            'HOME': str(self.home),
            'HWP_CHECKOUT': '',
            **(env_extra or {}),
        }
        return subprocess.run(
            [
                'bash', str(INSTALL_GEMINI),
                '--gemini-config-dir', str(self.gemini_cfg),
                '--dot-home', str(DOT_ROOT),
                '--agent-skills-home', str(self.agent_skills),
                *extra,
            ],
            capture_output=True, text=True, check=False, env=env,
        )

    def test_auto_detects_home_src_hwp_and_migrates_legacy_plugin_links(self):
        hwp = self.home / 'src/hwp-local-editor'
        make_skill(hwp / 'skills', 'hwp-agent-edit')

        # Seed legacy migrated-settings/rules and skills links that should be pruned on upgrade
        legacy_plugin = self.gemini_cfg / 'plugins/migrated-settings'
        (legacy_plugin / 'rules').mkdir(parents=True)
        (legacy_plugin / 'rules/AGENTS.md').symlink_to(DOT_ROOT / 'ai/gemini/rules/AGENTS.md')
        (legacy_plugin / 'skills').mkdir(parents=True)
        (legacy_plugin / 'skills/research-workflow').symlink_to(self.agent_skills / 'skills/gemini/research-workflow')
        (legacy_plugin / 'skills/hwp-agent-edit').symlink_to(hwp / 'skills/hwp-agent-edit')
        before_stat = (self.config_json.stat().st_mtime_ns, self.config_json.stat().st_size)

        res = self.run_installer()
        self.assertEqual(res.returncode, 0, res.stderr + res.stdout)

        # T3-bridged rules
        self.assertEqual((self.gemini_cfg / 'rules/AGENTS.md').resolve(), (DOT_ROOT / 'ai/codex/AGENTS.md').resolve())
        self.assertEqual(
            (self.gemini_cfg / 'rules/gemini-commit-author.md').resolve(),
            (DOT_ROOT / 'ai/gemini/rules/gemini-commit-author.md').resolve(),
        )

        # T3-bridged skills.json
        manifest = json.loads((self.gemini_cfg / 'skills.json').read_text(encoding='utf-8'))
        self.assertEqual(
            manifest,
            {
                'entries': [
                    {'path': str(self.agent_skills / 'skills/gemini')},
                    {'path': str(hwp / 'skills'), 'include_only': ['hwp-agent-edit']},
                ],
            },
        )

        # Legacy duplicate plugin links pruned; hooks plugin intact; config.json untouched
        self.assertFalse((legacy_plugin / 'rules').exists())
        self.assertFalse((legacy_plugin / 'skills').exists())
        self.assertEqual((legacy_plugin / 'hooks.json').resolve(), (DOT_ROOT / 'ai/gemini/hooks.json').resolve())
        self.assertEqual((legacy_plugin / 'hooks/agy_agent_guard.py').resolve(), (DOT_ROOT / 'ai/gemini/hooks/agy_agent_guard.py').resolve())
        self.assertEqual((self.config_json.stat().st_mtime_ns, self.config_json.stat().st_size), before_stat)

        # --check passes cleanly
        chk = self.run_installer('--check')
        self.assertEqual(chk.returncode, 0, chk.stderr + chk.stdout)
        self.assertIn('3 skills', chk.stdout)

        # Validate hooks-only plugin with agy CLI if available
        if shutil.which('agy'):
            val = subprocess.run(['agy', 'plugin', 'validate', str(legacy_plugin)], capture_output=True, text=True, check=False)
            self.assertEqual(val.returncode, 0, val.stdout + val.stderr)
            self.assertIn('hooks 1', val.stdout)

    def test_explicit_hwp_checkout_simulating_external_ssd(self):
        ext_hwp = self.base / 'external/hwp-local-editor'
        make_skill(ext_hwp / 'skills', 'hwp-agent-edit')
        res = self.run_installer('--hwp-checkout', str(ext_hwp))
        self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
        manifest = json.loads((self.gemini_cfg / 'skills.json').read_text(encoding='utf-8'))
        self.assertEqual(manifest['entries'][1], {'path': str(ext_hwp / 'skills'), 'include_only': ['hwp-agent-edit']})
        chk = self.run_installer('--hwp-checkout', str(ext_hwp), '--check')
        self.assertEqual(chk.returncode, 0, chk.stderr + chk.stdout)

    def test_auto_detects_sibling_dot_parent_src_hwp(self):
        # Simulates runpod-hub where HOME=/root but dot + src/hwp-local-editor live under /workspace/home
        ws = self.base / 'workspace-home'
        dot_copy = ws / 'dot'
        dot_copy.mkdir(parents=True)
        (dot_copy / 'ai').symlink_to(DOT_ROOT / 'ai', target_is_directory=True)
        hwp = ws / 'src/hwp-local-editor'
        make_skill(hwp / 'skills', 'hwp-agent-edit')

        env = {**os.environ, 'HOME': str(self.home), 'HWP_CHECKOUT': ''}
        res = subprocess.run(
            [
                'bash', str(INSTALL_GEMINI),
                '--gemini-config-dir', str(self.gemini_cfg),
                '--dot-home', str(dot_copy),
                '--agent-skills-home', str(self.agent_skills),
            ],
            capture_output=True, text=True, check=False, env=env,
        )
        self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
        manifest = json.loads((self.gemini_cfg / 'skills.json').read_text(encoding='utf-8'))
        self.assertEqual(manifest['entries'][1], {'path': str(hwp / 'skills'), 'include_only': ['hwp-agent-edit']})
        chk = subprocess.run(
            [
                'bash', str(INSTALL_GEMINI),
                '--gemini-config-dir', str(self.gemini_cfg),
                '--dot-home', str(dot_copy),
                '--agent-skills-home', str(self.agent_skills),
                '--check',
            ],
            capture_output=True, text=True, check=False, env=env,
        )
        self.assertEqual(chk.returncode, 0, chk.stderr + chk.stdout)
        self.assertIn('3 skills', chk.stdout)

    def test_host_without_hwp_checkout_installs_and_checks_cleanly(self):
        # Pass a nonexistent explicit checkout so even hosts with /Volumes/ExternalSSD are isolated
        absent = self.base / 'no-hwp-here'
        res = self.run_installer('--hwp-checkout', str(absent))
        self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
        manifest = json.loads((self.gemini_cfg / 'skills.json').read_text(encoding='utf-8'))
        self.assertEqual(manifest, {'entries': [{'path': str(self.agent_skills / 'skills/gemini')}]})
        chk = self.run_installer('--hwp-checkout', str(absent), '--check')
        self.assertEqual(chk.returncode, 0, chk.stderr + chk.stdout)
        self.assertIn('2 skills', chk.stdout)


class GuidanceCheckTest(unittest.TestCase):
    def test_checks_codex_and_gemini_without_claude(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            (home / 'dot').symlink_to(DOT_ROOT, target_is_directory=True)
            (home / '.codex').mkdir()
            (home / '.codex/AGENTS.md').symlink_to(home / 'dot/ai/codex/AGENTS.md')
            (home / '.gemini/config/rules').mkdir(parents=True)
            (home / '.gemini/config/rules/AGENTS.md').symlink_to(home / 'dot/ai/codex/AGENTS.md')

            # Clean with no ~/.claude directory at all
            res = subprocess.run(
                [sys.executable, str(GUIDANCE_CHECK)],
                input=json.dumps({'cwd': str(home)}),
                capture_output=True, text=True, check=False,
                env={**os.environ, 'HOME': str(home)},
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(res.stdout.strip(), '')

            # Break Antigravity AGENTS.md link -> reported
            (home / '.gemini/config/rules/AGENTS.md').unlink()
            res2 = subprocess.run(
                [sys.executable, str(GUIDANCE_CHECK)],
                input=json.dumps({'cwd': str(home)}),
                capture_output=True, text=True, check=False,
                env={**os.environ, 'HOME': str(home)},
            )
            self.assertEqual(res2.returncode, 0, res2.stderr)
            msg = json.loads(res2.stdout)['systemMessage']
            self.assertIn('.gemini/config/rules/AGENTS.md', msg)
            self.assertNotIn('.claude', msg)


if __name__ == '__main__':
    unittest.main()
