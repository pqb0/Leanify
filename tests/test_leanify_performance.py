"""Performance-controller regression tests. Fake Lean outputs are NOT proof evidence."""
from __future__ import annotations
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'leanify.py'
spec = importlib.util.spec_from_file_location('leanify_perf', SCRIPT)
assert spec and spec.loader
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


class OptimizationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.ex = app.Experiment('THM008', self.root)
        self.ex.initialize('For all n, n + 0 = n.')

    def test_agent_prompts_delegate_only_final_check_to_controller(self):
        for phase, command in [('statement', 'statement-check'), ('proof', 'verify')]:
            self.assertIn(f'Do NOT run `python3 scripts/leanify.py {command}', self.ex.prompt(phase))
            self.assertIn('lean-lsp-mcp', self.ex.prompt(phase))

    def test_agent_start_and_finish_timestamps(self):
        seen = []
        def fake_subprocess(argv, **kwargs):
            seen.append(argv)
            return subprocess.CompletedProcess(argv, 0, '', '')
        with patch.object(app.shutil, 'which', return_value='/bin/opencode'), \
             patch.object(app.subprocess, 'run', side_effect=fake_subprocess):
            self.assertEqual(self.ex.agent('statement', 20, 'provider/free'), 0)
        event = json.loads((self.ex.home / 'agent_runs.jsonl').read_text().strip())
        self.assertEqual(event['schema_version'], 3)
        self.assertLessEqual(event['started_utc'], event['finished_utc'])
        self.assertGreaterEqual(event['elapsed_seconds'], 0)
        self.assertEqual(event['model'], 'provider/free')
        self.assertEqual(len(seen), 1)

    def test_metrics_preserve_legacy_timestamp_caveat(self):
        (self.ex.home / 'agent_runs.jsonl').write_text(json.dumps({
            'phase': 'statement', 'started_utc': '2026-11-23T18:19:10Z',
            'elapsed_seconds': 156.3, 'model': 'provider/free', 'opencode_exit_code': 0})+'\n')
        app.save_json(self.ex.statement_report, {'elapsed_seconds': 97.58, 'status':'statement_elaborated_semantic_review_pending'})
        result = self.ex.metrics()
        self.assertEqual(result['legacy_snapshot_sum_seconds'], 253.88)
        self.assertIn('recorded at completion', result['agent_phases']['statement']['timestamp_note'])

    def test_metrics_new_schema(self):
        (self.ex.home / 'agent_runs.jsonl').write_text(json.dumps({
            'phase': 'proof', 'started_utc': '2026-11-23T18:30:00Z',
            'finished_utc': '2026-11-23T18:35:00Z',
            'elapsed_seconds': 300.0, 'model': 'provider/free', 'opencode_exit_code': 0})+'\n')
        self.assertEqual(self.ex.metrics()['agent_phases']['proof']['timestamp_note'], 'accurate_start')

    def test_run_phase_performs_only_one_final_check(self):
        with patch.object(self.ex, 'agent', return_value=0) as agent, \
             patch.object(self.ex, 'statement_check', return_value=0) as check:
            self.assertEqual(self.ex.run_phase('statement', 30, 30, 'provider/free'), 0)
        agent.assert_called_once()
        check.assert_called_once_with(30)
        result = self.ex.metrics()
        self.assertIn('statement', result['stage_wall_times'])
        self.assertEqual(result['stage_wall_times']['statement']['final_check_exit_code'], 0)

    def test_run_phase_requires_approval_for_failed_proof_agent(self):
        with patch.object(self.ex, 'agent', return_value=1), \
             patch.object(self.ex, 'verify', side_effect=AssertionError('No approval')):
            self.assertEqual(self.ex.run_phase('proof', 30, 30), 1)
        self.assertIsNone(self.ex.metrics()['stage_wall_times']['proof']['final_check_exit_code'])

    def test_stage_wall_metrics_not_rewritten_by_later_manual_check(self):
        with patch.object(self.ex, 'agent', return_value=0), \
             patch.object(self.ex, 'statement_check', return_value=0):
            self.assertEqual(self.ex.run_phase('statement', 30, 30), 0)
        before = self.ex.metrics()['stage_wall_times']['statement']['elapsed_seconds']
        app.save_json(self.ex.statement_report, {'elapsed_seconds': 9999})
        after = self.ex.metrics()['stage_wall_times']['statement']['elapsed_seconds']
        self.assertEqual(before, after)

    def test_benchmark_imports_does_not_edit_source(self):
        original = self.ex.source()
        seen = []
        def fake_run(argv, **kwargs):
            content = (self.root / argv[-1]).read_text()
            seen.append(next(line for line in content.splitlines() if line.startswith('import ')))
            return subprocess.CompletedProcess(argv, 0,
                "'Leanify.Generated.thm008' depends on axioms: [propext]\n", '')
        with patch.object(app.subprocess, 'run', side_effect=fake_run):
            rc = self.ex.benchmark_imports(['Mathlib.Data.Nat.Basic'], 2, 30)
        self.assertEqual(rc, 0)
        self.assertEqual(self.ex.source(), original)
        self.assertEqual(seen, ['import Mathlib','import Mathlib.Data.Nat.Basic',
                                'import Mathlib.Data.Nat.Basic','import Mathlib'])
        self.assertEqual(len(list((self.ex.home / 'benchmarks').glob('*.json'))), 1)
        self.assertEqual(list(self.root.glob('.leanify_bench_*')), [])

    def test_benchmark_fails_if_candidate_does_not_elaborate(self):
        def fake_run(argv, **kwargs):
            source = (self.root / argv[-1]).read_text()
            if source.startswith('import Mathlib\n'):
                return subprocess.CompletedProcess(argv, 0,
                    "'Leanify.Generated.thm008' does not depend on any axioms\n", '')
            return subprocess.CompletedProcess(argv, 1, '', 'unknown constant')
        original = self.ex.source()
        with patch.object(app.subprocess, 'run', side_effect=fake_run):
            self.assertEqual(self.ex.benchmark_imports(['Mathlib.Data.Nat.Basic'], 1, 30), 1)
        self.assertEqual(self.ex.source(), original)

    def test_benchmark_rejects_injection_in_module_name(self):
        with self.assertRaisesRegex(ValueError, 'Invalid module'):
            self.ex.benchmark_imports(['Mathlib; #eval unsafe'], 1, 30)

    def test_benchmark_rejects_frozen_source_tampering(self):
        # Record a frozen file, then alter the imported source before benchmarking.
        source = self.ex.source().replace('-- Write exactly one Lean theorem named thm008, ending in `:= by`.\n',
                                            'theorem thm008 : True := by\n')
        self.ex.lean.write_text(source)
        app.save_json(self.ex.lock, {
            'status': 'human_semantic_review_recorded', 'problem': self.ex.id,
            'frozen_source_sha256': app.checksum(app.outside_proof(source)),
            'spec_sha256': self.ex.load()['spec_sha256'],
            'statement_sha256': app.checksum(app.parts(source)[1]),
            'selected_imports': ['Mathlib']})
        self.ex.lean.write_text(source.replace('theorem thm008 : True', 'theorem thm008 : False'))
        with self.assertRaisesRegex(ValueError, 'FROZEN SOURCE MODIFIED'):
            self.ex.benchmark_imports(['Mathlib.Data.Nat.Basic'], 1, 30)


if __name__ == '__main__':
    unittest.main()
