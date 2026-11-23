#!/usr/bin/env python3
"""Lean formalization MVP: produce an agent prompt, then validate a candidate.

This intentionally does NOT pretend to make AI model calls: the generation
stage is a portable, reviewable prompt artifact. A model/agent adapter is the
next integration. All acceptance decisions go through Lean and a hole audit.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "AutoformalizationMVP" / "ConstantWeight.lean"
SPEC = ROOT / "problems" / "constant_weight.md"
REPORT = ROOT / "reports" / "verification.json"


def generate_prompt(output: Path) -> None:
    prompt = f"""# Lean 4 proof generation task CW-001

Given the mathematical specification below, write or repair a complete Lean 4
formalization in `AutoformalizationMVP/ConstantWeight.lean` using Mathlib pinned
at v4.36.0. Do not change the mathematical statement to make it easier.

Requirements:
1. Explicitly preserve the quantifiers, constant-weight assumption, and distinctness.
2. Use existing Mathlib lemmas; do not insert `sorry`, `admit`, or new axioms.
3. Run `lake env lean AutoformalizationMVP/ConstantWeight.lean`.
4. Report exact compiler errors and resolve them without weakening the theorem.
5. Check `#print axioms` outputs for `sorryAx` and unexpected dependencies.
6. Supply a human proof sketch to audit semantic faithfulness.
7. If the proof remains incomplete, say so and return diagnostics rather than claiming verification.

## Specification

{SPEC.read_text(encoding='utf-8')}

## Current candidate Lean code

```lean
{SRC.read_text(encoding='utf-8')}
```
"""
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(prompt, encoding="utf-8")


def check_holes(source: str) -> list[str]:
    # Conservative scan; comment text is stripped for this MVP.
    source = re.sub(r"/-.*?-/", "", source, flags=re.DOTALL)
    source = re.sub(r"--[^\n]*", "", source)
    found = re.findall(r"\b(?:sorry|admit|axiom|unsafe|native_decide)\b", source)
    return sorted(set(found))


def verify(timeout: int) -> int:
    results = {
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "problem": "CW-001",
        "source": str(SRC.relative_to(ROOT)),
        "status": "not_checked",
        "compiler_output": "",
        "hole_audit": "",
    }
    holes = check_holes(SRC.read_text(encoding="utf-8"))
    if holes:
        results["status"] = "hole_or_unsafe_declaration"
        results["hole_audit"] = ", ".join(holes)
    elif shutil.which("lake") is None:
        results["status"] = "verification_unavailable"
        results["compiler_output"] = "Lean/Lake not available. Install elan and run `lake exe cache get`."
    else:
        try:
            proc = subprocess.run(
                ["lake", "env", "lean", str(SRC.relative_to(ROOT))],
                cwd=ROOT, capture_output=True, text=True, timeout=timeout,
            )
            output = proc.stdout + "\n" + proc.stderr
            results["compiler_output"] = output[-25000:]
            if proc.returncode != 0:
                results["status"] = "compilation_failed"
            elif re.search(r"\bsorryAx\b|declaration uses 'sorry'", output, re.I):
                results["status"] = "untrusted_axiom"
            else:
                results["status"] = "kernel_compiled_axiom_review_needed"
                results["hole_audit"] = (
                    "No prohibited tokens or sorryAx found. "
                    "Review #print axioms output and mathematical statement before approval."
                )
        except subprocess.TimeoutExpired:
            results["status"] = "timeout"
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=2))
    return 0 if results["status"] == "kernel_compiled_axiom_review_needed" else 2


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["prompt", "verify"])
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args()
    if args.action == "prompt":
        path = ROOT / "reports" / "agent_prompt.md"
        generate_prompt(path)
        print(f"Wrote {path}")
        return 0
    return verify(args.timeout)


if __name__ == "__main__":
    sys.exit(main())
