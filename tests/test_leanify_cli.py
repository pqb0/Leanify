"""Full CLI wiring smoke test with fake external programs (NOT a Lean proof)."""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'leanify.py'


class LeanifyCLIIntegration(unittest.TestCase):
    def test_external_agent_and_lean_wiring_with_mock_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'scripts').mkdir()
            shutil.copy2(SCRIPT, root / 'scripts' / 'leanify.py')
            bindir = root / 'fake_bins'
            bindir.mkdir()
            agent = bindir / 'opencode'
            agent.write_text('''#!/usr/bin/env python3
import pathlib, re, sys
prompt = sys.argv[-1]
match = re.search(r'AutoformalizationMVP/Generated/([A-Z0-9_]+)\\.lean', prompt)
if not match: raise SystemExit(3)
file = pathlib.Path('AutoformalizationMVP/Generated') / (match.group(1) + '.lean')
source = file.read_text()
if 'statement-only' in prompt:
    source = source.replace('-- Write exactly one Lean theorem named thm001, ending in `:= by`.',
        'theorem thm001 (n : Nat) : n + 0 = n := by')
else:
    source = source.replace('  sorry\\n', '  simp\\n')
file.write_text(source)
''', encoding='utf-8')
            agent.chmod(0o755)
            lake = bindir / 'lake'
            lake.write_text('''#!/usr/bin/env python3
import pathlib
source = pathlib.Path('AutoformalizationMVP/Generated/THM001.lean').read_text()
if 'theorem thm001' not in source: raise SystemExit(1)
print("'Leanify.Generated.thm001' depends on axioms: [propext" + (", sorryAx" if '  sorry' in source else "") + "]")
''', encoding='utf-8')
            lake.chmod(0o755)
            env = dict(os.environ, PATH=f'{bindir}:{os.environ.get("PATH", "")}')
            cmd = [sys.executable, str(root / 'scripts' / 'leanify.py')]
            first = subprocess.run(cmd + ['run', 'For all n, n + 0 = n', '--id', 'THM001'],
                                   cwd=root, env=env, capture_output=True, text=True)
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            module_spec = importlib.util.spec_from_file_location('leanify_local_test', root / 'scripts' / 'leanify.py')
            assert module_spec and module_spec.loader
            module = importlib.util.module_from_spec(module_spec)
            module_spec.loader.exec_module(module)
            ex = module.Experiment('THM001', root)
            with patch.object(module.sys.stdin, 'isatty', return_value=True), patch('builtins.input', return_value='APPROVE THM001'):
                self.assertEqual(ex.approve(), 0)
            second = subprocess.run(cmd + ['continue', 'THM001'],
                                    cwd=root, env=env, capture_output=True, text=True)
            self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
            self.assertEqual(ex.status()['stage'], 'kernel_verified')
            self.assertTrue((ex.home / 'agent_runs' / 'statement_001.log').exists())
            self.assertTrue((ex.home / 'agent_runs' / 'proof_001.log').exists())


if __name__ == '__main__':
    unittest.main()
