"""Dashboard tests. Run: python3 -m unittest discover -s tests -v.

Tests use a temporary project and do not require Lean, OpenCode, or network.
"""
from __future__ import annotations

import hashlib
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import sys
import tempfile
import threading
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import leanify
import leanify_ui as ui


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / 'scripts').mkdir()
        shutil.copy2(Path(leanify.__file__), self.root / 'scripts' / 'leanify.py')
        ex = leanify.Experiment('THM009', self.root)
        ex.initialize('For every natural number n, n equals itself.')
        self.ex = ex

    def tearDown(self):
        self.tmp.cleanup()

    def formalize(self):
        s = self.ex.source()
        s = s.replace('-- Write exactly one Lean theorem named thm009, ending in `:= by`.\n',
                      'theorem thm009 (n : Nat) : n = n := by\n')
        self.ex.lean.write_text(s, encoding='utf-8')
        m = self.ex.load()
        self.ex.integrity(m, s, stage='statement')
        statement = leanify.validate_statement(s, self.ex.target)
        leanify.save_json(self.ex.statement_report, {
            'status': 'statement_elaborated_semantic_review_pending',
            'statement_sha256': leanify.checksum(statement),
            'spec_sha256': m['spec_sha256'],
            'selected_imports': ['Mathlib'],
            'elapsed_seconds': 0.4,
        })

    def test_dashboard_exposes_cumulative_recovery_metrics(self):
        leanify.append_jsonl(self.ex.home / 'agent_runs.jsonl', {
            'phase': 'proof', 'log': 'problems/THM009/agent_runs/proof_001.log',
            'elapsed_seconds': 22.7, 'opencode_exit_code': 1, 'schema_version': 2,
        })
        leanify.append_jsonl(self.ex.home / 'stage_runs.jsonl', {
            'phase': 'proof', 'agent_log': 'problems/THM009/agent_runs/proof_001.log',
            'elapsed_seconds': 24.7, 'agent_exit_code': 1, 'final_check_exit_code': 0,
            'outcome': 'verified_after_agent_failure', 'schema_version': 2,
        })
        detail = ui.describe_problem(self.root, 'THM009')
        self.assertEqual(detail['recovery']['recovered_count'], 1)
        self.assertEqual(detail['recovery']['latest_outcome'], 'verified_after_agent_failure')
        self.assertEqual(detail['metrics']['cumulative_stage_wall_seconds'], 24.7)
        row = ui.problem_list(self.root)[0]
        self.assertEqual(row['active_seconds'], 24.7)
        self.assertEqual(row['proof_attempts'], 1)
        self.assertEqual(row['recovered_verifications'], 1)

    def test_frontend_has_attempt_timeline_and_recovery_controls(self):
        src = (ui.ASSETS / 'app.js').read_text(encoding='utf-8')
        self.assertIn('function attemptHistory', src)
        self.assertIn('Cumulative recorded active time', src)
        self.assertIn('Verify saved proof', src)
        self.assertIn('Retry using selected model', src)

    def test_draft_and_listing(self):
        rows = ui.problem_list(self.root)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['stage'], 'draft')
        d = ui.describe_problem(self.root, 'THM009')
        self.assertEqual(d['status']['problem'], 'THM009')
        self.assertIn('natural number', d['spec'])
        self.assertFalse(d['approved'])
        self.assertEqual(len(d['source_sha256']), 64)

    def test_whitelist_actions_and_models(self):
        a, i = ui.make_action(self.root, {'action': 'statement', 'id': 'THM009',
                                         'model': 'ollama/qwen3.5:9b'})
        self.assertEqual(i, 'THM009')
        self.assertEqual(a[-2:], ['--model', 'ollama/qwen3.5:9b'])
        with self.assertRaises(ValueError):
            ui.make_action(self.root, {'action': 'continue', 'id': 'THM009'})
        with self.assertRaises(ValueError):
            ui.make_action(self.root, {'action': 'verify', 'id': 'THM009'})
        with self.assertRaises(ValueError):
            ui.make_action(self.root, {'action': 'rm', 'id': 'THM009'})
        with self.assertRaises(ValueError):
            ui.make_action(self.root, {'action': 'statement', 'id': 'THM009',
                                        'model': 'bad model; rm -rf /'})

    def test_console_is_not_shell(self):
        args, identifier = ui.parse_console_command(self.root, 'metrics THM009')
        self.assertEqual(identifier, 'THM009')
        self.assertEqual(args[-2:], ['metrics', 'THM009'])
        with self.assertRaises(ValueError):
            ui.parse_console_command(self.root, 'rm -rf .')
        with self.assertRaises(ValueError):
            ui.parse_console_command(self.root, 'approve THM009')
        with self.assertRaises(ValueError):
            ui.parse_console_command(self.root, 'metrics ../../etc/passwd')

    def test_log_whitelist(self):
        logs = self.ex.home / 'agent_runs'
        logs.mkdir()
        (logs / 'proof_001.log').write_text('A safe log', encoding='utf-8')
        self.assertIn('safe log', ui.problem_log(self.root, 'THM009', 'agent_runs/proof_001.log')['text'])
        for bad in ('../../etc/passwd', 'agent_runs/../../lock.json', 'ui_runs/test.txt'):
            with self.assertRaises(ValueError):
                ui.problem_log(self.root, 'THM009', bad)

    def test_human_approval_checks_exact_review_snapshot(self):
        self.formalize()
        d = ui.describe_problem(self.root, 'THM009')
        correct = {'id': 'THM009', 'reviewed': True, 'phrase': 'APPROVE THM009',
                   'source_sha256': d['source_sha256'], 'spec_sha256': d['spec_sha256']}
        args, identifier = ui.approval_command(self.root, correct)
        self.assertEqual(args[-2:], ['approve', 'THM009'])
        self.assertEqual(identifier, 'THM009')
        for changes in ({'reviewed': False}, {'phrase': 'yes'}, {'source_sha256': 'stale'},
                        {'spec_sha256': 'stale'}):
            with self.assertRaises(ValueError):
                ui.approval_command(self.root, {**correct, **changes})

    def test_pty_approval_runs_the_authoritative_cli(self):
        self.formalize()
        d = ui.describe_problem(self.root, 'THM009')
        args, identifier = ui.approval_command(self.root, {
            'id': 'THM009', 'reviewed': True, 'phrase': 'APPROVE THM009',
            'source_sha256': d['source_sha256'], 'spec_sha256': d['spec_sha256'],
        })
        jobs = ui.Jobs(self.root)
        job = jobs.start(args, identifier, approve_text='APPROVE THM009')
        deadline = time.time() + 12
        while time.time() < deadline and jobs.get(job['id'])['state'] == 'running':
            time.sleep(0.03)
        result = jobs.get(job['id'])
        self.assertEqual(result['state'], 'completed', result)
        self.assertTrue(self.ex.lock.exists())
        self.assertIn('Frozen:', result['output'])
        self.assertEqual(leanify.read_json(self.ex.lock)['status'], 'human_semantic_review_recorded')
        with self.assertRaises(ValueError):
            ui.make_action(self.root, {'action': 'statement', 'id': 'THM009'})
        self.assertEqual(ui.make_action(self.root, {'action': 'continue', 'id': 'THM009'})[1], 'THM009')

    def wait_for_job(self, jobs, job):
        deadline = time.time() + 12
        while time.time() < deadline:
            result = jobs.get(job['id'])
            if result['state'] != 'running':
                return result
            time.sleep(0.03)
        self.fail('Dashboard job failed to complete')

    def test_recovers_only_legacy_dashboard_log_orphan(self):
        identifier = 'THM012'
        home = self.root / 'problems' / identifier
        logdir = home / 'ui_runs'
        logdir.mkdir(parents=True)
        (logdir / 'job_20261124T013000_deadbeef.log').write_text('prior bug output')
        args, name = ui.make_action(self.root, {
            'action': 'new', 'id': identifier, 'informal': 'For all n, n = n.'
        })
        self.assertEqual(name, identifier)
        self.assertFalse(home.exists())
        archived = list((self.root / '.leanify_ui_orphans').glob('THM012_*/ui_runs/*.log'))
        self.assertEqual(len(archived), 1)
        self.assertEqual(archived[0].read_text(), 'prior bug output')
        jobs = ui.Jobs(self.root)
        result = self.wait_for_job(jobs, jobs.start(args, name))
        self.assertEqual(result['state'], 'completed', result)
        self.assertTrue((home / 'manifest.json').exists())

    def test_never_recovers_existing_or_ambiguous_experiment(self):
        for identifier in ('THM013', 'THM014'):
            home = self.root / 'problems' / identifier
            (home / 'ui_runs').mkdir(parents=True)
            (home / 'ui_runs' / 'job_001_abc.log').write_text('keep')
            if identifier == 'THM013':
                (home / 'important.md').write_text('user work')
            else:
                (self.root / 'AutoformalizationMVP' / 'Generated').mkdir(parents=True, exist_ok=True)
                (self.root / 'AutoformalizationMVP' / 'Generated' / f'{identifier}.lean').write_text('theorem')
            with self.assertRaisesRegex(ValueError, 'already exists'):
                ui.make_action(self.root, {'action': 'new', 'id': identifier, 'informal': 'A theorem.'})
            self.assertTrue(home.exists())
            self.assertTrue((home / 'ui_runs' / 'job_001_abc.log').exists())

    def test_create_from_dashboard_does_not_precreate_experiment(self):
        """Regression: logging must not create problems/THM010 before `new`."""
        identifier = 'THM010'
        args, name = ui.make_action(self.root, {
            'action': 'new', 'id': identifier, 'informal': 'For every n, n = n.'
        })
        jobs = ui.Jobs(self.root)
        result = self.wait_for_job(jobs, jobs.start(args, name))
        self.assertEqual(result['state'], 'completed', result)
        home = self.root / 'problems' / identifier
        self.assertTrue((home / 'manifest.json').is_file())
        self.assertTrue((self.root / 'AutoformalizationMVP' / 'Generated' / f'{identifier}.lean').is_file())
        archived = list((home / 'ui_runs').glob('job_*.log'))
        self.assertEqual(len(archived), 1)
        self.assertIn('Initialized THM010', archived[0].read_text(encoding='utf-8'))
        self.assertFalse(list((self.root / '.leanify_ui_pending' / identifier).glob('*.log')))

    def test_run_from_dashboard_initializes_before_agent_failure(self):
        """Run command should initialize even when no OpenCode is configured."""
        identifier = 'THM011'
        args, name = ui.make_action(self.root, {
            'action': 'run', 'id': identifier, 'informal': 'For all sets A, A = A.',
        })
        # Simulate an unavailable OpenCode binary to stop before Lean is needed.
        with tempfile.TemporaryDirectory() as binaries:
            fake = Path(binaries) / 'opencode'
            fake.write_text('#!/bin/sh\necho MOCK_AGENT_UNAVAILABLE\nexit 1\n', encoding='utf-8')
            fake.chmod(0o755)
            import os
            with patch.dict(os.environ, {'PATH': binaries + os.pathsep + os.environ.get('PATH', '')}):
                jobs = ui.Jobs(self.root)
                result = self.wait_for_job(jobs, jobs.start(args, name))
        self.assertEqual(result['state'], 'failed', result)
        self.assertIn('Initialized THM011', result['output'])
        self.assertNotIn('already exists; refusing to overwrite files', result['output'])
        home = self.root / 'problems' / identifier
        self.assertTrue((home / 'manifest.json').is_file())
        self.assertEqual(len(list((home / 'ui_runs').glob('job_*.log'))), 1)
        self.assertTrue((home / 'agent_runs' / 'statement_001.log').is_file())

    def test_job_runs_cli_and_records_output(self):
        jobs = ui.Jobs(self.root)
        args, identifier = ui.make_action(self.root, {'action': 'status', 'id': 'THM009'})
        job = jobs.start(args, identifier)
        deadline = time.time() + 10
        while time.time() < deadline and jobs.get(job['id'])['state'] == 'running':
            time.sleep(0.03)
        result = jobs.get(job['id'])
        self.assertEqual(result['state'], 'completed', result)
        self.assertIn('THM009', result['output'])
        self.assertNotIn('proc', result)
        logdir = self.ex.home / 'ui_runs'
        self.assertEqual(len(list(logdir.glob('*.log'))), 1)

    def test_stop_running_job(self):
        jobs = ui.Jobs(self.root)
        # Test only: the public HTTP console still rejects arbitrary Python.
        job = jobs.start([sys.executable, '-c', 'import time; time.sleep(20)'])
        deadline = time.time() + 5
        while time.time() < deadline:
            try:
                jobs.cancel(job['id'])
                break
            except ValueError:
                time.sleep(0.02)
        else:
            self.fail('Job did not spawn a process to cancel')
        deadline = time.time() + 5
        while time.time() < deadline and jobs.get(job['id'])['state'] == 'running':
            time.sleep(0.02)
        self.assertEqual(jobs.get(job['id'])['state'], 'cancelled')

    def test_http_api_token_and_local_assets(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), ui.APIHandler)
        server.project_root = self.root
        server.jobs = ui.Jobs(self.root)
        server.session_token = 'test-session-secret'
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        addr = f'http://127.0.0.1:{server.server_port}'
        try:
            with patch.object(ui, 'ASSETS', Path(__file__).resolve().parents[1] / 'web' / 'leanify'):
                with urlopen(addr + '/') as response:
                    html = response.read().decode('utf-8')
                    self.assertIn('test-session-secret', html)
                with urlopen(addr + '/api/state') as response:
                    data = json.loads(response.read())
                    self.assertEqual(data['problems'][0]['problem'], 'THM009')
                body = json.dumps({'action': 'status', 'id': 'THM009'}).encode()
                bad = Request(addr+'/api/action', data=body,
                              headers={'Content-Type': 'application/json'}, method='POST')
                with self.assertRaises(HTTPError) as e:
                    urlopen(bad)
                self.assertEqual(e.exception.code, 403)
                good = Request(addr+'/api/action', data=body,
                               headers={'Content-Type': 'application/json',
                                        'X-Leanify-Token': 'test-session-secret'}, method='POST')
                with urlopen(good) as response:
                    data = json.loads(response.read())
                    self.assertIn('job', data)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == '__main__':
    unittest.main()
