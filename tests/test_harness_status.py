"""harness-status checks only this host when no host list exists."""
import contextlib
import io
import json
import tempfile
import unittest
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1]/'bin/harness-status'
loader = SourceFileLoader('harness_status', str(SCRIPT))
status = module_from_spec(spec_from_loader('harness_status', loader))
loader.exec_module(status)


class LoadConfigTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        patch = mock.patch.object(status.Path, 'home', return_value=self.home)
        patch.start()
        self.addCleanup(patch.stop)

    def test_missing_default_checks_this_host_only(self):
        note = io.StringIO()
        with contextlib.redirect_stderr(note):
            config = status.load_config(None)
        self.assertEqual([(h['ssh'], h['research']) for h in config['hosts']], [(None, False)])
        self.assertIn('checking this host only', note.getvalue())

    def test_default_host_list_is_used(self):
        path = self.home/'.config/harness-status/config.json'
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({'hosts': [{'name': 'a'}, {'name': 'b'}]}))
        self.assertEqual(len(status.load_config(None)['hosts']), 2)

    def test_missing_explicit_config_still_fails(self):
        with self.assertRaises(FileNotFoundError):
            status.load_config(str(self.home/'absent.json'))


class FunnelCheckTest(unittest.TestCase):
    SPEC = {'port': 10000, 'target': 'http://127.0.0.1:1', 'tailscale': ['ts', '--socket', '~/x.sock']}

    def test_configured_command_is_used(self):
        reply = json.dumps({'Web': {'hub:10000': {'Handlers': {'/': {'Proxy': 'http://127.0.0.1:1'}}}},
                            'AllowFunnel': {'hub:10000': True}})
        with mock.patch.object(status.subprocess, 'run', return_value=mock.Mock(stdout=reply)) as run:
            self.assertEqual(status.funnel_check(self.SPEC)[0], 'ok')
        self.assertEqual(run.call_args.args[0][:3], ['ts', '--socket', str(Path('~/x.sock').expanduser())])

    def test_missing_cli_is_reported(self):
        with mock.patch.object(status.subprocess, 'run', side_effect=FileNotFoundError):
            self.assertEqual(status.funnel_check(self.SPEC), ('bad', 'ts not found; Funnel not checked'))


if __name__ == '__main__':
    unittest.main()
