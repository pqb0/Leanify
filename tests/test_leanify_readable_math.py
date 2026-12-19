"""Offline tests for generic math rendering and optional local explanation drafts."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import leanify_explain as explain
import leanify_ui as ui


class ReadableMathTests(unittest.TestCase):
    def test_reject_cloud_and_invalid_models(self):
        for value in ('gpt-oss:120b-cloud', 'bad model', '../evil', 'a\nb'):
            with self.assertRaises(ValueError):
                explain.validate_model(value)
        self.assertEqual(explain.validate_model('qwen3.5:9b'), 'qwen3.5:9b')

    def test_explanation_schema_and_tex_commands(self):
        draft = explain.normalized_draft({'statement_latex': r'\forall x\in\mathbb{R},\quad x^2\geq0',
            'proof_steps': [{'text': 'A square is nonnegative.', 'math': r'x^2\geq0'}],
            'limitations': 'Presentation draft.'}, proof_available=True)
        self.assertEqual(len(draft['proof_steps']), 1)
        self.assertEqual(explain.normalized_draft(draft, proof_available=False)['proof_steps'], [])
        with self.assertRaisesRegex(ValueError, 'unsafe'):
            explain.normalized_draft({'statement_latex': r'\input{password.txt}'}, False)
        with self.assertRaisesRegex(ValueError, 'Invalid'):
            explain.normalized_draft({'statement_latex': 'x', 'proof_steps': [dict(text='')]}, True)

    def test_readonly_prompt(self):
        msg = explain.build_prompt('theorem x : True := by', 'exact True.intro', 'True.', True)
        self.assertIn('LEAN STATEMENT:', msg)
        self.assertIn('LEAN PROOF:', msg)
        self.assertIn('Lean theorem, NOT the informal source', msg)
        self.assertNotIn('commands to execute', msg)

    def test_explain_action_rejects_nonlocal_models(self):
        fake = MagicMock()
        with patch.object(ui.core, 'Experiment', return_value=fake):
            with self.assertRaisesRegex(ValueError, 'Ollama'):
                ui.make_action(ROOT, {'action':'explain','id':'THM007', 'model':'opencode/deepseek-v4.1-flash-free'})
            with self.assertRaisesRegex(ValueError, 'LOCAL'):
                ui.make_action(ROOT, {'action':'explain','id':'THM007', 'model':'ollama/gpt-oss:120b-cloud'})
            cmd, identifier = ui.make_action(ROOT, {'action':'explain','id':'THM007', 'model':'ollama/qwen3.5:9b'})
        self.assertEqual(identifier,'THM007')
        self.assertEqual(cmd[1:3], ['scripts/leanify_explain.py','THM007'])
        self.assertEqual(cmd[-2:], ['--model','qwen3.5:9b'])

    @unittest.skipUnless(shutil.which('node'), 'Node.js is optional')
    def test_generic_javascript_renderer(self):
        test = ROOT/'tests'/'test_readable_math.js'
        result=subprocess.run(['node', str(test)], cwd=ROOT, capture_output=True,text=True, timeout=20)
        self.assertEqual(result.returncode,0,result.stdout+'\n'+result.stderr)
        self.assertIn('All generic LaTeX renderer tests passed',result.stdout)


if __name__=='__main__':unittest.main()
