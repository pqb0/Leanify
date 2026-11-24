"""Import-selection regression tests; mocked Lean responses are not proofs."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'leanify.py'
spec = importlib.util.spec_from_file_location('leanify_imports', SCRIPT)
assert spec and spec.loader
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


class ImportSelectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.ex = app.Experiment('THM009', self.root)
        self.ex.initialize('For every n : Nat, n + 0 = n.')

    def set_statement(self):
        self.ex.lean.write_text(self.ex.source().replace(
            '-- Write exactly one Lean theorem named thm009, ending in `:= by`.\n',
            'theorem thm009 (n : Nat) : n + 0 = n := by\n'), encoding='utf-8')

    def set_imports(self, modules):
        self.ex.lean.write_text(app.replace_import_modules(self.ex.source(), modules), encoding='utf-8')

    def check_mocked_success(self):
        with patch.object(self.ex, 'compile', return_value=(0, 'warning: declaration uses `sorry`\n', 0.1)):
            return self.ex.statement_check(30)

    def approve_mocked(self):
        self.assertEqual(self.check_mocked_success(), 0)
        with patch.object(app.sys.stdin, 'isatty', return_value=True), \
             patch('builtins.input', return_value='APPROVE THM009'):
            return self.ex.approve()

    def test_new_scaffold_and_manifest(self):
        self.assertEqual(self.ex.load()['format_version'], 2)
        self.assertEqual(app.import_modules(self.ex.source()), ['Mathlib'])
        self.assertEqual(self.ex.source().count(app.IBEGIN), 1)
        self.assertEqual(self.ex.source().count(app.IEND), 1)
        self.assertIn('choose one', self.ex.prompt('statement'))

    def test_statement_agent_can_change_imports_and_statement(self):
        self.set_statement()
        self.set_imports(['Mathlib.Data.Nat.Basic', 'Mathlib.Data.Finset.Basic'])
        with patch.object(self.ex, 'compile', return_value=(0, 'elaborated\n', 0.1)) as compiler:
            self.assertEqual(self.ex.statement_check(30), 0)
            compiler.assert_called_once()
        r = app.read_json(self.ex.statement_report)
        self.assertEqual(r['selected_imports'], ['Mathlib.Data.Nat.Basic', 'Mathlib.Data.Finset.Basic'])
        self.assertFalse(r['import_fallback_used'])
        self.assertEqual(r['status'], 'statement_elaborated_semantic_review_pending')

    def test_candidate_failure_falls_back_without_weakening_statement(self):
        self.set_statement()
        self.set_imports(['Mathlib.Algebra.FakeUnavailableModule'])
        before_statement = app.parts(self.ex.source())[1]
        with patch.object(self.ex, 'compile', return_value=(1, 'unknown module', 0.2)), \
             patch.object(self.ex, 'compile_temporary', return_value=(0, 'sorryAx accepted', 0.3)) as fallback:
            self.assertEqual(self.ex.statement_check(30), 0)
        self.assertEqual(fallback.call_count, 1)
        self.assertEqual(app.import_modules(self.ex.source()), ['Mathlib'])
        self.assertEqual(app.parts(self.ex.source())[1], before_statement)
        report = app.read_json(self.ex.statement_report)
        self.assertEqual(report['proposed_imports'], ['Mathlib.Algebra.FakeUnavailableModule'])
        self.assertTrue(report['import_fallback_used'])
        self.assertEqual(report['selected_imports'], ['Mathlib'])
        self.assertEqual(report['elapsed_seconds'], 0.5)
        self.assertEqual([x['returncode'] for x in report['import_checks']], [1, 0])

    def test_failed_fallback_keeps_candidate_and_reports_failure(self):
        self.set_statement()
        self.set_imports(['Mathlib.Algebra.FakeUnavailableModule'])
        original = self.ex.source()
        with patch.object(self.ex, 'compile', return_value=(1, 'unknown module', 0.2)), \
             patch.object(self.ex, 'compile_temporary', return_value=(1, 'unknown declaration', 0.3)):
            self.assertEqual(self.ex.statement_check(30), 1)
        self.assertEqual(self.ex.source(), original)
        self.assertEqual(app.read_json(self.ex.statement_report)['status'], 'failed')

    def test_no_fallback_for_default_full_mathlib(self):
        self.set_statement()
        with patch.object(self.ex, 'compile', return_value=(1, 'bad declaration', 0.2)), \
             patch.object(self.ex, 'compile_temporary', side_effect=AssertionError('Must not try')):
            self.assertEqual(self.ex.statement_check(30), 1)

    def test_invalid_import_statements_are_rejected(self):
        for block in (
            'import Lean\n',
            'import Mathlib.Data.Nat.Basic\nset_option pp.all true\n',
            'import Mathlib\nimport Mathlib.Data.Nat.Basic\n',
            'import Mathlib.Data.Nat.Basic\nimport Mathlib.Data.Nat.Basic\n',
            'import Mathlib.Test; #eval 1\n',
            '-- hello\nimport Mathlib\n',
        ):
            with self.subTest(block=block):
                before, _, after = app.import_parts(self.ex.source())
                bad = before + app.IBEGIN + block + app.IEND + after
                with self.assertRaises(ValueError):
                    app.import_modules(bad)

    def test_cannot_change_outside_editable_regions(self):
        self.set_statement()
        self.set_imports(['Mathlib.Data.Nat.Basic'])
        self.ex.lean.write_text(self.ex.source().replace('namespace Leanify.Generated', 'namespace Wrong.Namespace'))
        with patch.object(self.ex, 'compile', side_effect=AssertionError('Must not compile')):
            self.assertEqual(self.ex.statement_check(30), 1)

    def test_import_edits_after_check_prevent_approval(self):
        self.set_statement()
        self.set_imports(['Mathlib.Data.Nat.Basic'])
        self.assertEqual(self.check_mocked_success(), 0)
        self.set_imports(['Mathlib'])
        with patch.object(app.sys.stdin, 'isatty', return_value=True), \
             patch('builtins.input', return_value='APPROVE THM009'):
            self.assertEqual(self.ex.approve(), 1)
        self.assertFalse(self.ex.lock.exists())

    def test_approved_imports_are_frozen(self):
        self.set_statement()
        self.set_imports(['Mathlib.Data.Nat.Basic'])
        self.assertEqual(self.approve_mocked(), 0)
        self.assertEqual(app.read_json(self.ex.lock)['selected_imports'], ['Mathlib.Data.Nat.Basic'])
        self.set_imports(['Mathlib'])
        with self.assertRaisesRegex(ValueError, 'Frozen Mathlib imports modified'):
            self.ex.frozen_integrity()

    def test_proof_changes_allowed_after_approval(self):
        self.set_statement()
        self.set_imports(['Mathlib.Data.Nat.Basic'])
        self.assertEqual(self.approve_mocked(), 0)
        self.ex.lean.write_text(self.ex.source().replace('  sorry\n', '  simp\n'))
        _, _ = self.ex.frozen_integrity()
        with patch.object(self.ex, 'compile', return_value=(0, "'Leanify.Generated.thm009' does not depend on any axioms\n", 0.1)):
            self.assertEqual(self.ex.verify(30), 0)

    def test_benchmark_on_already_targeted_source_preserves_imports(self):
        self.set_statement()
        self.set_imports(['Mathlib.Data.Nat.Basic'])
        original = self.ex.source()
        from subprocess import CompletedProcess
        seen = []
        def fake_compile(argv, **kwargs):
            text = (self.root / argv[-1]).read_text()
            seen.append(app.import_modules(text))
            return CompletedProcess(argv, 0, "'Leanify.Generated.thm009' does not depend on any axioms\n", '')
        with patch.object(app.subprocess, 'run', side_effect=fake_compile):
            self.assertEqual(self.ex.benchmark_imports(['Mathlib.Data.Nat.Basic'], 2, 30), 0)
        self.assertEqual(self.ex.source(), original)
        self.assertEqual(seen, [['Mathlib'], ['Mathlib.Data.Nat.Basic'],
                                ['Mathlib.Data.Nat.Basic'], ['Mathlib']])

    def test_legacy_format_v1_still_checks(self):
        self.set_statement()
        current = self.ex.source()
        before, _, after = app.import_parts(current)
        legacy = before + 'import Mathlib\n' + after
        self.ex.lean.write_text(legacy)
        manifest = self.ex.load()
        manifest['format_version'] = 1
        manifest['scaffold_sha256'] = app.checksum(app.outside_statement(legacy))
        app.save_json(self.ex.manifest, manifest)
        with patch.object(self.ex, 'compile', return_value=(0, 'warning: declaration uses `sorry`\n', 0.1)):
            self.assertEqual(self.ex.statement_check(30), 0)
        self.assertEqual(app.read_json(self.ex.statement_report)['selected_imports'], ['Mathlib'])


if __name__ == '__main__':
    unittest.main()
