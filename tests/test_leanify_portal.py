"""Unit tests for public publication and local Ollama discovery; no Lean/Ollama required."""
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import leanify as core
import leanify_publish as publish
import leanify_ui as ui


SOURCE = '''-- LEANIFY_IMPORTS_BEGIN
import Mathlib.Data.Set.Basic
-- LEANIFY_IMPORTS_END
namespace Leanify.Generated
-- LEANIFY_STATEMENT_BEGIN
theorem thm007 (α : Type*) (A B C : Set α) :
    A ∩ (B ∪ C) = (A ∩ B) ∪ (A ∩ C) := by
-- LEANIFY_STATEMENT_END
  -- LEANIFY_PROOF_BEGIN
  exact Set.inter_union_distrib_left A B C
  -- LEANIFY_PROOF_END
#print axioms thm007
end Leanify.Generated
'''


class FakeExperiment:
    id = 'THM007'
    def __init__(self, temp):
        self.spec = temp / 'source.md'
        self.spec.write_text('# THM007 — Original informal statement\n\nFor arbitrary sets, the intersection distributes over union.\n')
        self.verification_report = temp / 'verification.json'
        self.verification_report.write_text(json.dumps({'status': 'kernel_verified_semantic_audit_recorded',
            'proof_sha256': core.checksum(core.parts(SOURCE)[3]),
            'proof_nonblank_lines': 1, 'axioms': ['propext', 'Quot.sound']}))
        self.status_stage = 'kernel_verified'
        self.source_text = SOURCE
    def status(self): return {'stage': self.status_stage}
    def frozen_integrity(self): return {}, self.source_text
    def metrics(self): return {'total_recorded_active_seconds': 115.3}


class PortalTests(unittest.TestCase):
    def test_publisher_exports_current_verified_proof_only(self):
        with tempfile.TemporaryDirectory() as d:
            ex = FakeExperiment(Path(d))
            row = publish.extract_public_record(ex)
            self.assertEqual(row['problem'], 'THM007')
            self.assertIn('import Mathlib.Data.Set.Basic', row['lean'])
            self.assertEqual(row['lean'].count('-- LEANIFY_IMPORTS_BEGIN'), 1)
            self.assertIn('exact Set.inter_union_distrib_left', row['lean'])
            self.assertNotIn('/Users/', json.dumps(row))
            self.assertNotIn('agent_runs', json.dumps(row))
            self.assertNotIn('sorryAx', json.dumps(row))
    def test_publisher_refuses_stale_proof(self):
        with tempfile.TemporaryDirectory() as d:
            ex = FakeExperiment(Path(d)); ex.source_text = SOURCE.replace('exact Set.inter_union_distrib_left', 'exact other_lemma')
            with self.assertRaisesRegex(ValueError, 'differs'):
                publish.extract_public_record(ex)
    def test_publisher_refuses_unverified(self):
        with tempfile.TemporaryDirectory() as d:
            ex = FakeExperiment(Path(d)); ex.status_stage = 'approved_for_proof'
            with self.assertRaisesRegex(ValueError, 'only currently kernel-verified'):
                publish.extract_public_record(ex)
    def test_publisher_refuses_private_paths(self):
        with tempfile.TemporaryDirectory() as d:
            ex=FakeExperiment(Path(d)); ex.spec.write_text('/Users/private/file.md')
            with self.assertRaisesRegex(ValueError, 'private'):
                publish.extract_public_record(ex)
    def test_ollama_offline(self):
        with patch.object(ui, 'urlopen', side_effect=ConnectionRefusedError('offline')):
            result = ui.ollama_models()
        self.assertFalse(result['online'])
        self.assertEqual(result['models'], [])
    def test_ollama_discovery_is_readonly_and_local(self):
        calls=[]
        def fake_open(req, timeout):
            calls.append((req.full_url,timeout))
            contents = {'version':'0.40.17'} if req.full_url.endswith('version') else {'models':[{'name':'qwen3.5:9b'},{'name':'bad model'}]}
            obj=Mock();obj.read.return_value=json.dumps(contents).encode();obj.__enter__=Mock(return_value=obj);obj.__exit__=Mock(return_value=None);return obj
        proc=Mock(returncode=0,stdout='ollama/qwen3.5:9b\nopenai/foo\n',stderr='')
        with patch.object(ui, 'urlopen',side_effect=fake_open),patch.object(ui.subprocess,'run',return_value=proc) as run:
            result=ui.ollama_models()
        self.assertTrue(result['online'])
        self.assertEqual(result['models'],['qwen3.5:9b'])
        self.assertEqual(result['opencode_detected'],['ollama/qwen3.5:9b'])
        self.assertTrue(all(url.startswith('http://127.0.0.1:11434/api/') for url,_ in calls))
        self.assertEqual(run.call_args.args[0],['opencode','models'])


if __name__=='__main__':unittest.main()
