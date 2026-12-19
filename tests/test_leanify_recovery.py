"""v0.4.1 recovery/provenance tests. Fake Lean outputs are NOT proof evidence."""
from __future__ import annotations
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'leanify.py'
spec = importlib.util.spec_from_file_location('leanify_recovery', SCRIPT)
assert spec and spec.loader
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.ex = app.Experiment('THM010', self.root)
        self.ex.initialize('For any natural number n, n equals n.')
        source = self.ex.source().replace(
            '-- Write exactly one Lean theorem named thm010, ending in `:= by`.\n',
            'theorem thm010 (n : Nat) : n = n := by\n')
        self.ex.lean.write_text(source)
        app.save_json(self.ex.lock, {
            'problem': self.ex.id, 'status': 'human_semantic_review_recorded',
            'frozen_source_sha256': app.checksum(app.outside_proof(source)),
            'statement_sha256': app.checksum(app.parts(source)[1]),
            'spec_sha256': self.ex.load()['spec_sha256'],
            'selected_imports': ['Mathlib'],
            'allowed_axioms': sorted(app.ALLOWED_AXIOMS),
        })

    def run_agent(self, edit, exit_code=1, lean_compiles=True):
        def fake_run(argv, **kwargs):
            if argv[0] == 'opencode':
                if edit is not None:
                    self.ex.lean.write_text(edit(self.ex.source()), encoding='utf-8')
                return subprocess.CompletedProcess(argv, exit_code, '', '')
            if argv[0] == 'lake':
                if lean_compiles:
                    return subprocess.CompletedProcess(argv, 0,
                        "'Leanify.Generated.thm010' depends on axioms: [propext]\n", '')
                return subprocess.CompletedProcess(argv, 1, '', 'elaboration error')
            raise AssertionError(argv)
        with patch.object(app.shutil, 'which', return_value='/usr/bin/opencode'), \
             patch.object(app.subprocess, 'run', side_effect=fake_run):
            return self.ex.run_phase('proof', 30, 30, 'provider/model')

    @staticmethod
    def finish_proof(src):
        return src.replace('  sorry\n', '  exact rfl\n')

    def test_recovers_kernel_verified_proof_from_failed_agent(self):
        self.assertEqual(self.run_agent(self.finish_proof), 0)
        self.assertEqual(self.ex.status()['stage'], 'kernel_verified')
        result = app.read_json(self.ex.verification_report)
        self.assertEqual(result['status'], 'kernel_verified_semantic_audit_recorded')
        self.assertEqual(result['origin'], 'post_agent_exit')
        self.assertEqual(result['agent_log'], 'problems/THM010/agent_runs/proof_001.log')
        events = app.read_jsonl(self.ex.home / 'agent_runs.jsonl')
        self.assertEqual(len(events), 1)
        e = events[0]
        self.assertEqual(e['opencode_exit_code'], 1)
        self.assertTrue(e['proof_changed'])
        self.assertTrue(e['source_changed'])
        self.assertFalse(e['frozen_region_changed'])
        self.assertNotEqual(e['proof_sha256_before'], e['proof_sha256_after'])
        self.assertIn('sorry', (self.root / e['before_snapshot']).read_text())
        self.assertIn('exact rfl', (self.root / e['after_snapshot']).read_text())
        stage = app.read_jsonl(self.ex.home / 'stage_runs.jsonl')[0]
        self.assertEqual(stage['outcome'], 'verified_after_agent_failure')
        self.assertEqual(stage['agent_exit_code'], 1)
        self.assertEqual(stage['final_check_exit_code'], 0)
        self.assertEqual(self.ex.metrics()['verified_after_agent_failure_count'], 1)

    def test_failed_agent_with_sorry_remains_unverified(self):
        self.assertEqual(self.run_agent(None), 1)
        self.assertEqual(self.ex.status()['stage'], 'approved_for_proof')
        rep = app.read_json(self.ex.verification_report)
        self.assertEqual(rep['status'], 'failed')
        self.assertIn('sorry', rep['error'])
        self.assertEqual(app.read_jsonl(self.ex.home / 'stage_runs.jsonl')[0]['outcome'],
                         'agent_failed_proof_not_verified')

    def test_tampered_frozen_statement_cannot_be_recovered(self):
        def bad_edit(src):
            return self.finish_proof(src.replace('n = n', 'n = n + 1'))
        self.assertEqual(self.run_agent(bad_edit), 1)
        self.assertEqual(self.ex.status()['stage'], 'source_changed_since_verification')
        self.assertIn('FROZEN SOURCE MODIFIED', app.read_json(self.ex.verification_report)['error'])
        event = app.read_jsonl(self.ex.home / 'agent_runs.jsonl')[0]
        self.assertTrue(event['frozen_region_changed'])
        self.assertTrue(self.ex.lock.is_file())

    def test_timeline_counts_all_failed_retries_and_manual_checks(self):
        self.assertEqual(self.run_agent(self.finish_proof), 0)
        self.assertEqual(self.run_agent(None), 0) # valid proof stays valid on a later agent failure
        self.assertEqual(self.run_agent(None), 0)
        metrics = self.ex.metrics()
        self.assertEqual(metrics['agent_attempt_totals']['proof'], 3)
        self.assertEqual(len(metrics['agent_attempts']), 3)
        self.assertEqual(len(metrics['stage_attempts']), 3)
        self.assertEqual(metrics['verified_after_agent_failure_count'], 1)
        self.assertEqual(metrics['stage_attempts'][-1]['outcome'], 'verified_existing_proof_after_agent_failure')
        self.assertEqual(metrics['cumulative_stage_wall_seconds'], round(sum(
            row['elapsed_seconds'] for row in metrics['stage_attempts']), 2))
        self.assertEqual(metrics['stage_active_wall_seconds'], metrics['stage_attempts'][-1]['elapsed_seconds'])
        self.assertEqual(metrics['manual_verification_seconds'], 0)
        with patch.object(self.ex, 'compile', return_value=(0,
                "'Leanify.Generated.thm010' depends on axioms: [propext]\n", 7.25)):
            self.assertEqual(self.ex.verify(30), 0)
        metrics = self.ex.metrics()
        self.assertEqual(metrics['manual_verification_seconds'], 7.25)
        self.assertEqual(metrics['total_recorded_active_seconds'], round(metrics['cumulative_stage_wall_seconds']+7.25, 2))
        self.assertEqual(len(metrics['verification_attempts']), 4)

    def test_legacy_histories_are_readable_without_fabricated_provenance(self):
        app.append_jsonl(self.ex.home / 'agent_runs.jsonl', {
            'phase': 'proof', 'elapsed_seconds': 22.7, 'opencode_exit_code': 1,
            'log': 'problems/THM010/agent_runs/proof_001.log', 'schema_version': 2})
        app.append_jsonl(self.ex.home / 'agent_runs.jsonl', {
            'phase': 'proof', 'elapsed_seconds': 0.35, 'opencode_exit_code': 1,
            'log': 'problems/THM010/agent_runs/proof_002.log', 'schema_version': 2})
        app.append_jsonl(self.ex.home / 'stage_runs.jsonl', {
            'phase': 'proof', 'elapsed_seconds': 22.7, 'agent_exit_code': 1,
            'final_check_exit_code': None, 'schema_version': 1})
        app.append_jsonl(self.ex.home / 'stage_runs.jsonl', {
            'phase': 'proof', 'elapsed_seconds': 0.35, 'agent_exit_code': 1,
            'final_check_exit_code': None, 'schema_version': 1})
        metrics = self.ex.metrics()
        self.assertEqual(metrics['agent_phases']['proof']['elapsed_seconds'], 0.35)
        self.assertEqual(metrics['cumulative_agent_seconds'], 23.05)
        self.assertEqual(metrics['cumulative_stage_wall_seconds'], 23.05)
        self.assertIsNone(metrics['agent_attempts'][0].get('proof_sha256_before'))
        self.assertEqual(metrics['verified_after_agent_failure_count'], 0)

    def test_historical_thm010_exact_totals_are_recoverable_without_guessing(self):
        for phase, seconds in [('statement',123.27),('proof',22.7),('proof',0.34),('proof',0.35)]:
            app.append_jsonl(self.ex.home / 'stage_runs.jsonl', {
                'phase': phase, 'elapsed_seconds': seconds,
                'final_check_exit_code': 0 if phase=='statement' else None,
                'schema_version': 1})
        app.save_json(self.ex.verification_report, {
            'status':'kernel_verified_semantic_audit_recorded',
            'elapsed_seconds':11.57})
        m = self.ex.metrics()
        self.assertEqual(m['cumulative_stage_wall_seconds'], 146.66)
        self.assertEqual(m['legacy_unattributed_proof_check_seconds'], 11.57)
        self.assertEqual(m['total_recorded_active_seconds'], 146.66)
        self.assertEqual(m['manual_verification_seconds'], 0)

    def test_agent_not_started_does_not_reuse_old_provenance(self):
        app.append_jsonl(self.ex.home / 'agent_runs.jsonl', {
            'phase': 'proof', 'elapsed_seconds': 99, 'log': 'old.log'})
        with patch.object(app.shutil, 'which', return_value=None), \
             patch.object(self.ex, 'verify', return_value=1):
            self.assertEqual(self.ex.run_phase('proof', 30, 30), 1)
        stage = app.read_jsonl(self.ex.home / 'stage_runs.jsonl')[-1]
        self.assertIsNone(stage['agent_log'])
        self.assertIsNone(stage['source_sha256_after'])

if __name__ == '__main__':
    unittest.main()
