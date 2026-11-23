"""Unit tests for the statement/proof *workflow*, not for the mathematical claim.

These tests intentionally do not provide the CW-003 Lean theorem statement.
"""
from __future__ import annotations
import importlib.util
from pathlib import Path
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "level3.py"
spec = importlib.util.spec_from_file_location("level3", SCRIPT)
assert spec is not None and spec.loader is not None
level3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(level3)
TEMPLATE = Path(__file__).resolve().parent / "fixtures" / "CW003_initial.lean"


class Level3WorkflowTests(unittest.TestCase):
    def test_template_is_intentionally_without_theorem(self):
        original = TEMPLATE.read_text(encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "one theorem"):
            level3.validate_statement(original)

    def test_regions_exist_once(self):
        original = TEMPLATE.read_text(encoding="utf-8")
        sections = level3.parts(original)
        self.assertEqual(len(sections), 5)
        self.assertEqual(sections[3].strip(), "sorry")

    def test_duplicate_marker_rejected(self):
        original = TEMPLATE.read_text(encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "exactly one occurrence"):
            level3.parts(original + level3.SBEGIN)

    def test_proof_can_change_without_changing_frozen_digest(self):
        original = TEMPLATE.read_text(encoding="utf-8")
        mutated = original.replace("  sorry\n", "  trivial\n")
        self.assertEqual(level3.sha(level3.outside_proof(original)),
                         level3.sha(level3.outside_proof(mutated)))

    def test_statement_change_invalidates_frozen_digest(self):
        original = TEMPLATE.read_text(encoding="utf-8")
        modified = original.replace("-- PHASE A:", "-- CHANGED:")
        self.assertNotEqual(level3.sha(level3.outside_proof(original)),
                            level3.sha(level3.outside_proof(modified)))

    def test_prohibited_tokens_are_found_in_code_but_not_comments(self):
        self.assertEqual(level3.scan_prohibited("by\n  sorry\n  admit\n"), ["admit", "sorry"])
        self.assertEqual(level3.scan_prohibited("-- sorry\n/- admit -/\n  trivial\n"), [])

    def test_statement_not_certified_by_missing_proof(self):
        self.assertIn("sorry", TEMPLATE.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
