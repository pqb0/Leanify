"""Unit tests for the generic controller; mocks NEVER count as Lean proof verification."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'leanify.py'
spec = importlib.util.spec_from_file_location('leanify', SCRIPT)
assert spec and spec.loader
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


class LeanifyWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.ex = app.Experiment('THM001', self.root)
        self.ex.initialize('For all n : Nat, n + 0 = n.')

    def insert_statement(self):
        raw = self.ex.source()
        raw = raw.replace('-- Write exactly one Lean theorem named thm001, ending in `:= by`.\n',
                          'theorem thm001 (n : Nat) : n + 0 = n := by\n')
        self.ex.lean.write_text(raw, encoding='utf-8')

    def fake_check(self):
        self.insert_statement()
        with patch.object(self.ex, 'compile', return_value=(0, 'warning: declaration uses `sorry`\n', 0.01)):
            self.assertEqual(self.ex.statement_check(1), 0)

    def fake_approve(self):
        self.fake_check()
        with patch.object(app.sys.stdin, 'isatty', return_value=True), patch('builtins.input', return_value='APPROVE THM001'):
            self.assertEqual(self.ex.approve(), 0)

    def add_proof(self, new='  simp\n'):
        raw = self.ex.source()
        self.ex.lean.write_text(raw.replace('  sorry\n', new), encoding='utf-8')

    def test_scaffold_created_with_unique_markers(self):
        self.assertEqual(app.parts(self.ex.source())[3].strip(), 'sorry')
        self.assertIn('For all n', self.ex.spec.read_text())
        self.assertTrue((self.ex.home / 'prompts' / 'statement.md').exists())
        self.assertTrue((self.ex.home / 'prompts' / 'proof.md').exists())
        self.assertIn('thm001', self.ex.prompt('statement'))

    def test_refuses_duplicate_id(self):
        with self.assertRaisesRegex(ValueError, 'already exists'):
            self.ex.initialize('Different statement')

    def test_rejects_bad_identifier(self):
        for name in ('../CW003', 'cw004', 'BAD-NAME', 'A', '', 'ABC/DEF'):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    app.Experiment(name, self.root)

    def test_statement_needs_decl(self):
        with self.assertRaisesRegex(ValueError, 'exactly one declaration'):
            app.validate_statement(self.ex.source(), 'thm001')

    def test_statement_needs_exact_named_theorem(self):
        original = self.ex.source().replace('-- Write exactly one Lean theorem named thm001, ending in `:= by`.\n',
                                             'theorem wrong : True := by\n')
        with self.assertRaisesRegex(ValueError, 'theorem named thm001'):
            app.validate_statement(original, 'thm001')

    def test_statement_rejects_extra_declaration(self):
        original = self.ex.source().replace('-- Write exactly one Lean theorem named thm001, ending in `:= by`.\n',
                                             'def silly := True\ntheorem thm001 : True := by\n')
        with self.assertRaisesRegex(ValueError, 'exactly one declaration'):
            app.validate_statement(original, 'thm001')

    def test_statement_rejects_early_proof(self):
        self.insert_statement()
        self.add_proof()
        with self.assertRaisesRegex(ValueError, 'must leave the proof placeholder'):
            app.validate_statement(self.ex.source(), 'thm001')

    def test_source_outside_statement_protected(self):
        self.insert_statement()
        raw = self.ex.source().replace('import Mathlib', 'import Lean')
        self.ex.lean.write_text(raw, encoding='utf-8')
        with patch.object(self.ex, 'compile', side_effect=AssertionError('Should not compile')):
            self.assertEqual(self.ex.statement_check(1), 1)

    def test_specification_integrity(self):
        self.insert_statement()
        self.ex.spec.write_text('Changed mathematical hypothesis', encoding='utf-8')
        self.assertEqual(self.ex.statement_check(1), 1)

    def test_no_approval_without_audited_check(self):
        with patch.object(app.sys.stdin, 'isatty', return_value=True), patch('builtins.input', return_value='APPROVE THM001'):
            self.assertEqual(self.ex.approve(), 1)

    def test_approval_requires_tty(self):
        self.fake_check()
        with patch.object(app.sys.stdin, 'isatty', return_value=False):
            self.assertEqual(self.ex.approve(), 1)

    def test_approval_decline_refuses_lock(self):
        self.fake_check()
        with patch.object(app.sys.stdin, 'isatty', return_value=True), patch('builtins.input', return_value='no'):
            self.assertEqual(self.ex.approve(), 1)
        self.assertFalse(self.ex.lock.exists())

    def test_successful_gates_with_mocked_lean(self):
        self.fake_approve()
        self.add_proof()
        fake_output = "'Leanify.Generated.thm001' depends on axioms: [propext, Classical.choice, Quot.sound]\n"
        with patch.object(self.ex, 'compile', return_value=(0, fake_output, 0.04)):
            self.assertEqual(self.ex.verify(1), 0)
        self.assertEqual(self.ex.status()['stage'], 'kernel_verified')
        self.assertEqual(app.read_json(self.ex.verification_report)['proof_nonblank_lines'], 1)

    def test_proof_change_invalidates_verified_status(self):
        self.fake_approve()
        self.add_proof()
        fake_output = "'Leanify.Generated.thm001' depends on axioms: [propext]\n"
        with patch.object(self.ex, 'compile', return_value=(0, fake_output, 0.01)):
            self.assertEqual(self.ex.verify(1), 0)
        self.add_proof()  # no-op when sorry absent
        raw = self.ex.source().replace('  simp\n', '  rfl\n')
        self.ex.lean.write_text(raw, encoding='utf-8')
        self.assertEqual(self.ex.status()['stage'], 'source_changed_since_verification')

    def test_frozen_statement_change_blocked(self):
        self.fake_approve()
        self.add_proof()
        self.ex.lean.write_text(self.ex.source().replace('n + 0 = n', '0 + n = n'), encoding='utf-8')
        with patch.object(self.ex, 'compile', side_effect=AssertionError('Never compile')):
            self.assertEqual(self.ex.verify(1), 1)
        self.assertIn('FROZEN SOURCE MODIFIED', app.read_json(self.ex.verification_report)['error'])

    def test_proof_hole_rejected(self):
        self.fake_approve()
        with patch.object(self.ex, 'compile', side_effect=AssertionError('Never compile')):
            self.assertEqual(self.ex.verify(1), 1)
        self.assertIn('sorry', app.read_json(self.ex.verification_report)['error'])

    def test_axiom_list_rejected(self):
        self.fake_approve()
        self.add_proof()
        report = "'Leanify.Generated.thm001' depends on axioms: [propext, newBadAxiom]\n"
        with patch.object(self.ex, 'compile', return_value=(0, report, 0.01)):
            self.assertEqual(self.ex.verify(1), 1)
        self.assertIn('newBadAxiom', app.read_json(self.ex.verification_report)['error'])

    def test_sorryAx_output_rejected(self):
        self.fake_approve()
        self.add_proof()
        report = "'Leanify.Generated.thm001' depends on axioms: [sorryAx]\n"
        with patch.object(self.ex, 'compile', return_value=(0, report, 0.01)):
            self.assertEqual(self.ex.verify(1), 1)
        self.assertIn('sorryAx', app.read_json(self.ex.verification_report)['error'])

    def test_wrong_axiom_target_rejected(self):
        self.fake_approve()
        self.add_proof()
        with patch.object(self.ex, 'compile', return_value=(0, "'Other.thm001' depends on axioms: [propext]\n", 0.01)):
            self.assertEqual(self.ex.verify(1), 1)

    def test_no_axioms_target_allowed(self):
        self.fake_approve()
        self.add_proof()
        with patch.object(self.ex, 'compile', return_value=(0, "'Leanify.Generated.thm001' does not depend on any axioms\n", 0.01)):
            self.assertEqual(self.ex.verify(1), 0)

    def test_agent_proof_blocked_before_approval(self):
        with patch.object(app.shutil, 'which', return_value='/usr/bin/opencode'):
            with patch.object(app.subprocess, 'run', side_effect=AssertionError('Should not launch')):
                self.assertEqual(self.ex.agent('proof', 1), 1)

    def test_comments_scan(self):
        self.assertEqual(app.strip_comments('a /- ignored /- nested -/ and -/ b -- tail\nc'), 'a  b \nc')
        self.assertEqual(set(app.BLOCKED.findall(app.strip_comments('-- sorry\n/- admit -/\n simp'))), set())

    def test_cli_new_file(self):
        source = self.root / 'informal.tex'
        source.write_text('Theorem: two plus two equals four.', encoding='utf-8')
        self.assertEqual(app.cli(['new', '--file', str(source), '--id', 'THM002'], root=self.root), 0)
        self.assertTrue((self.root / 'AutoformalizationMVP' / 'Generated' / 'THM002.lean').exists())
        self.assertEqual(app.cli(['new', '--file', str(source), '--id', 'THM002'], root=self.root), 1)

    def test_auto_id(self):
        self.assertEqual(app.next_id(self.root), 'THM002')


if __name__ == '__main__':
    unittest.main()
