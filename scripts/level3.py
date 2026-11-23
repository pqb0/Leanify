#!/usr/bin/env python3
"""CW-003: two-gate autoformalization experiment (statement then proof).

Stage A: AI writes a statement, Lean elaborates it with one intentional `sorry`.
         Independent *human* semantic review remains required.
Stage B: freeze everything outside proof markers, then allow proof repair.
         Kernel verification plus axiom/hole scan is mandatory.

Not a hostile-agent sandbox or an automatic semantics certificate.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "AutoformalizationMVP" / "CW003.lean"
SPEC = ROOT / "problems" / "CW003.md"
LOCK = ROOT / "problems" / "CW003.lock.json"
REPORTS = ROOT / "reports"
STATEMENT_REPORT = REPORTS / "cw003_statement_check.json"
PROOF_REPORT = REPORTS / "cw003_verification.json"

SBEGIN = "-- CW003_STATEMENT_BEGIN\n"
SEND = "-- CW003_STATEMENT_END\n"
PBEGIN = "  -- CW003_PROOF_BEGIN\n"
PEND = "  -- CW003_PROOF_END\n"
TARGET = "cw003_matching_bound"
FULL_NAME = f"AutoformalizationMVP.{TARGET}"
ALLOWED_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}
BLOCKED = re.compile(r"\b(sorry|admit|axiom|unsafe|native_decide|sorryAx)\b")
# Fingerprint of the distributed statement-empty starter, with statement text omitted.
# Enforces that the Stage A agent edits *only* the statement region.
DRAFT_SCAFFOLD_SHA256 = "1a6dbfeeacfbbabc93b5a3dc89c51b86dc61c8566bda10652b9bdaab28bbfbf8"
SPEC_BASE_SHA256 = "7ff61c22fffe3b1393e9390d5d6ebc798f739be8454a6b588913f02edc67f5c0"


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def parts(text: str) -> tuple[str, str, str, str, str]:
    """Five exact pieces: prefix, statement, middle, proof, suffix."""
    for m in (SBEGIN, SEND, PBEGIN, PEND):
        if text.count(m) != 1:
            raise ValueError(f"Expected exactly one occurrence of marker {m.strip()!r}")
    prefix, tail = text.split(SBEGIN, 1)
    statement, tail = tail.split(SEND, 1)
    middle, tail = tail.split(PBEGIN, 1)
    proof, suffix = tail.split(PEND, 1)
    return prefix, statement, middle, proof, suffix


def outside_statement(text: str) -> str:
    prefix, _, middle, proof, suffix = parts(text)
    return prefix + SBEGIN + SEND + middle + PBEGIN + proof + PEND + suffix


def outside_proof(text: str) -> str:
    prefix, statement, middle, _, suffix = parts(text)
    return prefix + SBEGIN + statement + SEND + middle + PBEGIN + PEND + suffix


def without_comments(text: str) -> str:
    # Minimal lexical scan, NOT an authoritative Lean parser.
    text = re.sub(r"/\-.*?\-/", "", text, flags=re.S)
    return re.sub(r"--[^\n]*", "", text)


def validate_statement(text: str) -> tuple[str, str]:
    """Return statement and proof after structural checks. NO semantic guarantee."""
    _, statement, middle, proof, _ = parts(text)
    if middle.strip():
        raise ValueError("Non-comment code was inserted between statement and proof markers")
    stripped = without_comments(statement)
    theorem_pattern = rf"\btheorem\s+{re.escape(TARGET)}\b"
    if len(re.findall(theorem_pattern, stripped)) != 1:
        raise ValueError(f"Statement must declare exactly one theorem named {TARGET}")
    if len(re.findall(r"\b(?:theorem|lemma|def|instance|abbrev|example)\b", stripped)) != 1:
        raise ValueError("Statement region contains extra declarations")
    if not re.search(r":=\s*by\s*$", stripped):
        raise ValueError("The statement declaration must end with ':= by'")
    if BLOCKED.search(stripped):
        raise ValueError("Forbidden proof/axiom token in statement region")
    if proof.strip() != "sorry":
        raise ValueError("Stage A requires the unchanged single 'sorry' proof placeholder")
    return statement, proof


def scan_prohibited(text: str) -> list[str]:
    return sorted(set(BLOCKED.findall(without_comments(text))))


def compile_source(timeout: int) -> tuple[int, str, float]:
    start = time.monotonic()
    proc = subprocess.run(
        ["lake", "env", "lean", str(SOURCE.relative_to(ROOT))],
        cwd=ROOT, capture_output=True, text=True, timeout=timeout,
    )
    return proc.returncode, proc.stdout + proc.stderr, round(time.monotonic() - start, 2)


def report_json(path: Path, data: dict) -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(data, indent=2))


def statement_check(timeout: int) -> int:
    result = {"problem": "CW-003", "stage": "A", "status": "not_checked"}
    try:
        if LOCK.exists():
            raise ValueError("Statement already frozen; do not rewrite it")
        text = SOURCE.read_text(encoding="utf-8")
        if sha(outside_statement(text)) != DRAFT_SCAFFOLD_SHA256:
            raise ValueError("Stage A scaffold modified outside the statement region")
        statement, _ = validate_statement(text)
        if sha(SPEC.read_text(encoding="utf-8")) != SPEC_BASE_SHA256:
            raise ValueError("Original mathematical specification was modified")
        result["statement_sha256"] = sha(statement)
        result["spec_sha256"] = sha(SPEC.read_text(encoding="utf-8"))
        returncode, output, duration = compile_source(timeout)
        result.update(lean_returncode=returncode, lean_output=output[-18000:], elapsed_seconds=duration)
        if returncode != 0:
            raise ValueError("Lean rejected the proposed statement (draft proof hole allowed)")
        result["status"] = "statement_elaborated_semantic_review_pending"
        result["note"] = "Compilation with sorry checks syntax/types only; independently audit the statement before freezing."
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        result.update(status="failed", error=str(exc))
    report_json(STATEMENT_REPORT, result)
    return 0 if result["status"] == "statement_elaborated_semantic_review_pending" else 1


def freeze() -> int:
    """Human executes this *interactively*, after independent statement review."""
    if LOCK.exists():
        print("ERROR: Statement lock already exists. Do not overwrite an approved statement.", file=sys.stderr)
        return 1
    if not sys.stdin.isatty():
        print("ERROR: freeze requires an interactive human terminal.", file=sys.stderr)
        return 1
    try:
        last = json.loads(STATEMENT_REPORT.read_text(encoding="utf-8"))
        if last.get("status") != "statement_elaborated_semantic_review_pending":
            raise ValueError("Run a successful statement-check first")
        source = SOURCE.read_text(encoding="utf-8")
        statement, _ = validate_statement(source)
        source_sha = sha(statement)
        spec_sha = sha(SPEC.read_text(encoding="utf-8"))
        if spec_sha != SPEC_BASE_SHA256:
            raise ValueError("Original mathematical specification was modified")
        if source_sha != last.get("statement_sha256") or spec_sha != last.get("spec_sha256"):
            raise ValueError("Source/specification changed after the statement elaboration check")
        print("\nPLEASE REVIEW THIS EXACT LEAN STATEMENT against problems/CW003.md:\n")
        print(statement)
        print("\nDo not approve if a premise was added, a quantifier weakened, or the conclusion changed.")
        answer = input("If independently audited, type exactly APPROVE CW003 STATEMENT: ").strip()
        if answer != "APPROVE CW003 STATEMENT":
            raise ValueError("Statement approval declined")
        lock = {
            "problem": "CW-003",
            "approved_at_utc": datetime.now(timezone.utc).isoformat(),
            "audit_method": "Human compared the exact Lean declaration against problems/CW003.md",
            "statement_sha256": source_sha,
            "spec_sha256": spec_sha,
            "frozen_source_sha256": sha(outside_proof(source)),
            "allowed_axioms": sorted(ALLOWED_AXIOMS),
            "status": "statement_frozen_semantically_reviewed_by_human",
        }
        LOCK.write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")
        print(f"Statement frozen: {LOCK.relative_to(ROOT)}")
        return 0
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


def verify(timeout: int) -> int:
    result = {"problem": "CW-003", "stage": "B", "status": "not_checked", "proof_changed_only": False}
    try:
        lock = json.loads(LOCK.read_text(encoding="utf-8"))
        if lock.get("status") != "statement_frozen_semantically_reviewed_by_human":
            raise ValueError("No accepted statement-audit lock")
        source = SOURCE.read_text(encoding="utf-8")
        _, statement, _, proof, _ = parts(source)
        if sha(outside_proof(source)) != lock.get("frozen_source_sha256"):
            raise ValueError("FROZEN SOURCE MODIFIED: text outside proof region changed")
        if sha(statement) != lock.get("statement_sha256"):
            raise ValueError("Formal theorem declaration was modified")
        if sha(SPEC.read_text(encoding="utf-8")) != SPEC_BASE_SHA256:
            raise ValueError("Original mathematical specification was modified")
        if sha(SPEC.read_text(encoding="utf-8")) != lock.get("spec_sha256"):
            raise ValueError("Natural-language source changed since statement audit")
        result["proof_changed_only"] = True
        result["proof_bytes"] = len(proof.encode("utf-8"))
        result["proof_nonblank_lines"] = sum(bool(line.strip()) for line in proof.splitlines())
        if not proof.strip():
            raise ValueError("Proof region is empty")
        tokens = scan_prohibited(source)
        if tokens:
            raise ValueError("Prohibited tokens in Lean source: " + ", ".join(tokens))
        returncode, output, duration = compile_source(timeout)
        result.update(lean_returncode=returncode, lean_output=output[-18000:], elapsed_seconds=duration)
        if returncode != 0:
            raise ValueError("Lean proof compilation failed")
        if "sorryAx" in output:
            raise ValueError("Lean reports an unproved sorryAx dependency")
        match = re.search(
            rf"'{re.escape(FULL_NAME)}' depends on axioms: \[([^\]]*)\]", output
        )
        if match is None:
            raise ValueError("Expected #print axioms output not found")
        axioms = {a.strip() for a in match.group(1).split(",") if a.strip()}
        result["axioms"] = sorted(axioms)
        if not axioms.issubset(ALLOWED_AXIOMS):
            raise ValueError("Unexpected axiom dependencies: " + ", ".join(sorted(axioms - ALLOWED_AXIOMS)))
        result["status"] = "kernel_verified_semantic_audit_recorded"
        result["note"] = "Kernel verified exact frozen theorem; independent human semantic approval is recorded in lock."
    except (ValueError, OSError, json.JSONDecodeError, subprocess.TimeoutExpired) as exc:
        result.update(status="failed", error=str(exc))
    report_json(PROOF_REPORT, result)
    return 0 if result["status"] == "kernel_verified_semantic_audit_recorded" else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["statement-check", "freeze", "verify"])
    parser.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args()
    if args.action == "statement-check":
        return statement_check(args.timeout)
    if args.action == "freeze":
        return freeze()
    return verify(args.timeout)


if __name__ == "__main__":
    sys.exit(main())
