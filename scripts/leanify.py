#!/usr/bin/env python3
"""Leanify: reusable, two-gate natural-language-to-Lean workflow.

Initialize arbitrary problems, dispatch OpenCode on either phase, check Lean
elaboration, require independent semantic approval, and verify frozen proofs.
No external Python dependencies. Lean and OpenCode are needed for live runs.

This is a reproducibility guard, NOT a sandbox against a malicious agent that
can rewrite scripts or lock files. Independent semantic review is essential.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
NAME_PATTERN = re.compile(r"[A-Z][A-Z0-9_]{2,31}\Z")
SBEGIN = "-- LEANIFY_STATEMENT_BEGIN\n"
SEND = "-- LEANIFY_STATEMENT_END\n"
PBEGIN = "  -- LEANIFY_PROOF_BEGIN\n"
PEND = "  -- LEANIFY_PROOF_END\n"
NAMESPACE = "Leanify.Generated"
ALLOWED_AXIOMS = frozenset({"propext", "Classical.choice", "Quot.sound"})
BLOCKED = re.compile(r"\b(sorry|admit|axiom|unsafe|native_decide|sorryAx)\b")
DECLARATION = re.compile(r"\b(?:theorem|lemma|def|instance|abbrev|example|axiom|opaque)\b")


def checksum(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def save_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def parts(source: str) -> tuple[str, str, str, str, str]:
    """Split on four exact, uniquely occurring region markers."""
    for marker in (SBEGIN, SEND, PBEGIN, PEND):
        if source.count(marker) != 1:
            raise ValueError(f"Expected exactly one marker {marker.strip()}")
    prefix, tail = source.split(SBEGIN, 1)
    statement, tail = tail.split(SEND, 1)
    middle, tail = tail.split(PBEGIN, 1)
    proof, suffix = tail.split(PEND, 1)
    if middle.strip():
        raise ValueError("Unexpected text between statement and proof markers")
    return prefix, statement, middle, proof, suffix


def outside_statement(source: str) -> str:
    p, _, m, proof, suffix = parts(source)
    return p + SBEGIN + SEND + m + PBEGIN + proof + PEND + suffix


def outside_proof(source: str) -> str:
    p, statement, m, _, suffix = parts(source)
    return p + SBEGIN + statement + SEND + m + PBEGIN + PEND + suffix


def strip_comments(text: str) -> str:
    """Heuristic scan, not a full Lean parser. Kernel remains authoritative."""
    # Strip block comments, including nested ones; remove line comments.
    out = []
    i, depth = 0, 0
    while i < len(text):
        if text.startswith('/-', i):
            depth += 1
            i += 2
        elif depth and text.startswith('-/', i):
            depth -= 1
            i += 2
        elif depth:
            i += 1
        elif text.startswith('--', i):
            j = text.find('\n', i)
            if j < 0:
                break
            out.append('\n')
            i = j + 1
        else:
            out.append(text[i])
            i += 1
    return ''.join(out)


def validate_statement(source: str, target: str) -> str:
    _, statement, _, proof, _ = parts(source)
    stripped = strip_comments(statement)
    if len(DECLARATION.findall(stripped)) != 1:
        raise ValueError("Statement region must have exactly one declaration")
    if len(re.findall(rf"\btheorem\s+{re.escape(target)}\b", stripped)) != 1:
        raise ValueError(f"Expected exactly one theorem named {target}")
    if not re.search(r":=\s*by\s*\Z", stripped):
        raise ValueError("Theorem declaration must end in ':= by'")
    if BLOCKED.search(stripped):
        raise ValueError("Forbidden token in statement")
    if proof.strip() != 'sorry':
        raise ValueError("Statement phase must leave the proof placeholder as 'sorry'")
    return statement


def validate_id(identifier: str) -> str:
    if not NAME_PATTERN.fullmatch(identifier):
        raise ValueError("ID must match [A-Z][A-Z0-9_]{2,31} (for example CW004)")
    return identifier


class Experiment:
    def __init__(self, identifier: str, root: Path = ROOT):
        self.id = validate_id(identifier)
        self.root = Path(root)
        self.home = self.root / 'problems' / self.id
        self.lean = self.root / 'AutoformalizationMVP' / 'Generated' / f'{self.id}.lean'
        self.spec = self.home / 'source.md'
        self.manifest = self.home / 'manifest.json'
        self.statement_report = self.home / 'statement_check.json'
        self.lock = self.home / 'lock.json'
        self.verification_report = self.home / 'verification.json'
        self.target = self.id.lower()
        self.full_name = f'{NAMESPACE}.{self.target}'

    def load(self) -> dict:
        obj = read_json(self.manifest)
        if obj.get('problem') != self.id or obj.get('theorem') != self.full_name:
            raise ValueError('Invalid experiment manifest')
        return obj

    def source(self) -> str:
        return self.lean.read_text(encoding='utf-8')

    def integrity(self, manifest: dict, source: str, *, stage: str) -> None:
        if checksum(self.spec.read_text(encoding='utf-8')) != manifest['spec_sha256']:
            raise ValueError('Natural-language specification modified')
        if stage == 'statement' and checksum(outside_statement(source)) != manifest['scaffold_sha256']:
            raise ValueError('Statement phase changed the protected scaffold')

    def initialize(self, informal: str) -> None:
        if not informal.strip():
            raise ValueError('Provide a nonempty mathematical statement')
        if self.home.exists() or self.lean.exists():
            raise ValueError(f'{self.id} already exists; refusing to overwrite files')
        self.home.mkdir(parents=True)
        self.lean.parent.mkdir(parents=True, exist_ok=True)
        src = (f'import Mathlib\n\nnamespace {NAMESPACE}\n\n'
               f'-- LEANIFY_STATEMENT_BEGIN\n'
               f'-- Write exactly one Lean theorem named {self.target}, ending in `:= by`.\n'
               f'-- LEANIFY_STATEMENT_END\n'
               f'  -- LEANIFY_PROOF_BEGIN\n  sorry\n  -- LEANIFY_PROOF_END\n\n'
               f'#print axioms {self.target}\n\nend {NAMESPACE}\n')
        source_text = '# ' + self.id + ' — Original informal statement\n\n' + informal.strip() + '\n'
        self.lean.write_text(src, encoding='utf-8')
        self.spec.write_text(source_text, encoding='utf-8')
        manifest = {
            'format_version': 1, 'problem': self.id, 'theorem': self.full_name,
            'source_lean': str(self.lean.relative_to(self.root)),
            'source_spec': str(self.spec.relative_to(self.root)),
            'created_utc': now(), 'spec_sha256': checksum(source_text),
            'scaffold_sha256': checksum(outside_statement(src)),
            'allowed_axioms': sorted(ALLOWED_AXIOMS),
        }
        save_json(self.manifest, manifest)
        prompt_dir = self.home / 'prompts'
        prompt_dir.mkdir(exist_ok=True)
        (prompt_dir / 'statement.md').write_text(self.prompt('statement'), encoding='utf-8')
        (prompt_dir / 'proof.md').write_text(self.prompt('proof'), encoding='utf-8')

    def prompt(self, phase: str) -> str:
        if phase == 'statement':
            return f'''# Leanify {self.id} — statement-only agent task

Read `AGENTS.md`, `{self.spec.relative_to(self.root)}` and `{self.lean.relative_to(self.root)}`.
The historical CW-001 first-task paragraph in AGENTS.md is superseded by this explicit {self.id} task.

Translate the ORIGINAL informal mathematical statement faithfully into Lean 4.
Edit ONLY the text between `-- LEANIFY_STATEMENT_BEGIN` and
`-- LEANIFY_STATEMENT_END` in `{self.lean.relative_to(self.root)}`.
The statement must contain exactly one `theorem {self.target}` ending in `:= by`.
Keep the existing `sorry` proof untouched. Do not change the original specification,
manifest, prompts, marker lines, scripts, other files or theorem outside the marker region.
Do not weaken quantifiers, invent hypotheses, make the theorem vacuous, or use extra axioms.

Use Mathlib and Lean language diagnostics to elaborate the theorem. Run:
`python3 scripts/leanify.py statement-check {self.id}`
Stop after Stage A. Report the COMPLETE declaration, exact diagnostics, and
how every mathematical assumption/conclusion corresponds to Lean.
A passing Lean elaboration is NOT proof or semantic approval.
'''
        if phase == 'proof':
            return f'''# Leanify {self.id} — proof-only agent task

Read `AGENTS.md`, `{self.spec.relative_to(self.root)}` and
`{self.lean.relative_to(self.root)}`. The theorem statement has been human-audited
and frozen in `{self.lock.relative_to(self.root)}`.
The historical CW-001 first-task paragraph in AGENTS.md is superseded by this explicit {self.id} task.

Change ONLY the contents between `-- LEANIFY_PROOF_BEGIN` and
`-- LEANIFY_PROOF_END` in `{self.lean.relative_to(self.root)}`.
Never edit the declaration, specification, manifest, lock, markers, imports,
other project files, or verifier scripts. Do not use `sorry`, `admit`, `axiom`,
`unsafe` or `native_decide`. Use Mathlib lemmas and Lean MCP, inspect exact
Lean errors and proof states, and repair as necessary. Use at most 12 proof
iterations by default; if blocked, report the last goals and stop.

Run: `python3 scripts/leanify.py verify {self.id}`.
Report the complete proof, actual verification status, dependencies and
limitations. Never claim success from `sorry` elaboration.
'''
        raise ValueError('Invalid phase')

    def compile(self, timeout: int) -> tuple[int, str, float]:
        start = time.monotonic()
        proc = subprocess.run(
            ['lake', 'env', 'lean', str(self.lean.relative_to(self.root))],
            cwd=self.root, capture_output=True, text=True, timeout=timeout,
        )
        return proc.returncode, proc.stdout + proc.stderr, round(time.monotonic() - start, 2)

    def statement_check(self, timeout: int) -> int:
        result = {'problem': self.id, 'stage': 'A', 'status': 'not_checked'}
        try:
            if self.lock.exists():
                raise ValueError('Statement already approved; cannot re-autoformalize')
            manifest = self.load()
            source = self.source()
            self.integrity(manifest, source, stage='statement')
            statement = validate_statement(source, self.target)
            result['statement_sha256'] = checksum(statement)
            result['spec_sha256'] = manifest['spec_sha256']
            rc, output, seconds = self.compile(timeout)
            result.update(lean_returncode=rc, lean_output=output[-18000:], elapsed_seconds=seconds)
            if rc != 0:
                raise ValueError('Lean failed to elaborate the candidate (sorry placeholder allowed)')
            result['status'] = 'statement_elaborated_semantic_review_pending'
            result['note'] = 'Lean elaboration is not a proof. Independently review semantics.'
        except (OSError, ValueError, KeyError, json.JSONDecodeError, subprocess.TimeoutExpired) as e:
            result.update(status='failed', error=str(e))
        save_json(self.statement_report, result)
        print(json.dumps(result, indent=2))
        return 0 if result['status'] == 'statement_elaborated_semantic_review_pending' else 1

    def approve(self) -> int:
        if self.lock.exists():
            print('ERROR: Already approved; refusing to overwrite lock', file=sys.stderr)
            return 1
        if not sys.stdin.isatty():
            print('ERROR: Human approval requires an interactive terminal', file=sys.stderr)
            return 1
        try:
            manifest = self.load()
            report = read_json(self.statement_report)
            if report.get('status') != 'statement_elaborated_semantic_review_pending':
                raise ValueError('Successful statement-check required before approval')
            source = self.source()
            self.integrity(manifest, source, stage='statement')
            statement = validate_statement(source, self.target)
            if checksum(statement) != report.get('statement_sha256') or manifest['spec_sha256'] != report.get('spec_sha256'):
                raise ValueError('Statement or spec changed after elaboration check')
            print(f'\nMathematical source:\n{self.spec.read_text(encoding="utf-8")}')
            print(f'Candidate Lean theorem:\n{statement}')
            print('Carefully check quantifiers, hypotheses, edge cases and conclusion.')
            typed = input(f'Type exactly APPROVE {self.id} to record your independent semantic audit: ').strip()
            if typed != f'APPROVE {self.id}':
                raise ValueError('Approval not granted')
            save_json(self.lock, {
                'problem': self.id, 'status': 'human_semantic_review_recorded',
                'approved_utc': now(), 'audit_method': 'Human compared exact Lean statement against original informal source',
                'statement_sha256': checksum(statement),
                'spec_sha256': manifest['spec_sha256'],
                'frozen_source_sha256': checksum(outside_proof(source)),
                'allowed_axioms': sorted(ALLOWED_AXIOMS),
            })
            print(f'Frozen: {self.lock.relative_to(self.root)}')
            return 0
        except (OSError, ValueError, KeyError, json.JSONDecodeError) as e:
            print(f'ERROR: {e}', file=sys.stderr)
            return 1

    def frozen_integrity(self) -> tuple[dict, str]:
        manifest = self.load()
        lock = read_json(self.lock)
        if lock.get('problem') != self.id or lock.get('status') != 'human_semantic_review_recorded':
            raise ValueError('Missing valid semantic approval lock')
        src = self.source()
        self.integrity(manifest, src, stage='proof')
        if checksum(outside_proof(src)) != lock.get('frozen_source_sha256'):
            raise ValueError('FROZEN SOURCE MODIFIED outside the proof region')
        if checksum(self.spec.read_text(encoding='utf-8')) != lock.get('spec_sha256'):
            raise ValueError('Specification changed since audit')
        if checksum(parts(src)[1]) != lock.get('statement_sha256'):
            raise ValueError('Frozen theorem statement changed')
        return lock, src

    def verify(self, timeout: int) -> int:
        result = {'problem': self.id, 'stage': 'B', 'status': 'not_checked', 'proof_changed_only': False}
        try:
            lock, src = self.frozen_integrity()
            _, _, _, proof, _ = parts(src)
            result['proof_changed_only'] = True
            result['proof_sha256'] = checksum(proof)
            result['proof_bytes'] = len(proof.encode('utf-8'))
            result['proof_nonblank_lines'] = sum(bool(x.strip()) for x in proof.splitlines())
            if not proof.strip():
                raise ValueError('Empty proof')
            found = sorted(set(BLOCKED.findall(strip_comments(src))))
            if found:
                raise ValueError('Forbidden tokens: ' + ', '.join(found))
            rc, output, seconds = self.compile(timeout)
            result.update(lean_returncode=rc, lean_output=output[-18000:], elapsed_seconds=seconds)
            if rc != 0:
                raise ValueError('Lean compilation failed')
            if 'sorryAx' in output:
                raise ValueError('Lean reports sorryAx')
            pattern = re.escape(self.full_name)
            match = re.search(rf"'{pattern}' depends on axioms: \[([^\]]*)\]", output)
            no_axioms = re.search(rf"'{pattern}' does not depend on any axioms", output)
            if match:
                axioms = {x.strip() for x in match.group(1).split(',') if x.strip()}
            elif no_axioms:
                axioms = set()
            else:
                raise ValueError('Missing matching #print axioms report for target theorem')
            result['axioms'] = sorted(axioms)
            if not axioms.issubset(ALLOWED_AXIOMS):
                raise ValueError('Unexpected axioms: ' + ', '.join(sorted(axioms - ALLOWED_AXIOMS)))
            result['status'] = 'kernel_verified_semantic_audit_recorded'
            result['note'] = ('Kernel-checked Lean theorem and recorded human semantic audit; '
                              'neither this script nor Lean independently certifies informal-to-formal equivalence.')
        except (OSError, ValueError, KeyError, json.JSONDecodeError, subprocess.TimeoutExpired) as e:
            result.update(status='failed', error=str(e))
        save_json(self.verification_report, result)
        print(json.dumps(result, indent=2))
        return 0 if result['status'] == 'kernel_verified_semantic_audit_recorded' else 1

    def agent(self, phase: str, timeout: int, model: str | None = None) -> int:
        if not shutil.which('opencode'):
            print('ERROR: opencode command not found. Use printed task prompt in OpenCode manually.', file=sys.stderr)
            return 1
        if phase == 'proof':
            try:
                self.frozen_integrity()
            except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
                print('ERROR: proof agent blocked: ' + str(exc), file=sys.stderr)
                return 1
        else:
            if self.lock.exists():
                print('ERROR: Statement is already frozen', file=sys.stderr)
                return 1
            try:
                self.integrity(self.load(), self.source(), stage='statement')
            except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
                print('ERROR: statement agent blocked: ' + str(exc), file=sys.stderr)
                return 1
        logs = self.home / 'agent_runs'
        logs.mkdir(exist_ok=True)
        ordinal = 1
        while (logs / f'{phase}_{ordinal:03}.log').exists():
            ordinal += 1
        output_path = logs / f'{phase}_{ordinal:03}.log'
        argv = ['opencode', 'run', '--agent', 'build']
        if model:
            argv.extend(['--model', model])
        argv.append(self.prompt(phase))
        print(f'Launching OpenCode {phase} for {self.id}; log: {output_path.relative_to(self.root)}', flush=True)
        start = time.monotonic()
        rc: int | None = None
        try:
            with output_path.open('w', encoding='utf-8') as log:
                proc = subprocess.run(argv, cwd=self.root, stdout=log, stderr=subprocess.STDOUT, timeout=timeout)
                rc = proc.returncode
            if rc != 0:
                print(f'OpenCode exited {rc}; see {output_path.relative_to(self.root)}', file=sys.stderr)
        except (OSError, subprocess.TimeoutExpired) as exc:
            print(f'OpenCode invocation failed: {exc}', file=sys.stderr)
        finally:
            event = {'phase': phase, 'started_utc': now(), 'elapsed_seconds': round(time.monotonic() - start, 2),
                     'opencode_exit_code': rc, 'log': str(output_path.relative_to(self.root)), 'model': model or 'OpenCode default'}
            with (self.home / 'agent_runs.jsonl').open('a', encoding='utf-8') as f:
                f.write(json.dumps(event) + '\n')
        return 0 if rc == 0 else 1

    def status(self) -> dict:
        data = {'problem': self.id, 'source': str(self.spec.relative_to(self.root)),
                'lean': str(self.lean.relative_to(self.root)), 'stage': 'draft'}
        if self.statement_report.exists():
            rep = read_json(self.statement_report)
            data['statement_status'] = rep.get('status')
            if rep.get('status') == 'statement_elaborated_semantic_review_pending':
                data['stage'] = 'awaiting_semantic_review'
        if self.lock.exists():
            data['stage'] = 'approved_for_proof'
        if self.verification_report.exists():
            rep = read_json(self.verification_report)
            data['proof_status'] = rep.get('status')
            if rep.get('status') == 'kernel_verified_semantic_audit_recorded':
                try:
                    _, src = self.frozen_integrity()
                    if checksum(parts(src)[3]) != rep.get('proof_sha256'):
                        raise ValueError('Proof edited since last verification')
                    data['stage'] = 'kernel_verified'
                except (OSError, ValueError, KeyError, json.JSONDecodeError):
                    data['stage'] = 'source_changed_since_verification'
        return data


def next_id(root: Path) -> str:
    for i in range(1, 10000):
        candidate = f'THM{i:03d}'
        if not (root / 'problems' / candidate).exists() and not (root / 'AutoformalizationMVP' / 'Generated' / f'{candidate}.lean').exists():
            return candidate
    raise ValueError('No available THM IDs')


def positive_int(text: str) -> int:
    x = int(text)
    if x <= 0:
        raise argparse.ArgumentTypeError('Must be positive')
    return x


def cli(argv: list[str] | None = None, root: Path = ROOT) -> int:
    p = argparse.ArgumentParser(description='Reusable natural-language → Lean → proof workflow')
    commands = p.add_subparsers(dest='action', required=True)
    for command in ('new', 'run'):
        s = commands.add_parser(command, help='Initialize a new theorem' + (' and run Stage A with OpenCode' if command == 'run' else ''))
        s.add_argument('informal', nargs='?', help='Informal statement as a quoted string; alternatively --file')
        s.add_argument('--file', type=Path, help='Read the informal source from a UTF-8 file')
        s.add_argument('--id', help='Problem ID, e.g. CW004 (default: next THMnnn)')
        if command == 'run':
            s.add_argument('--model', help='Optional configured OpenCode provider/model')
            s.add_argument('--agent-timeout', type=positive_int, default=1800)
            s.add_argument('--lean-timeout', type=positive_int, default=300)
    for command in ('statement', 'statement-check', 'approve', 'continue', 'verify', 'status', 'prompt'):
        s = commands.add_parser(command)
        s.add_argument('id', help='Problem ID')
        if command in ('statement', 'continue'):
            s.add_argument('--model', help='Optional configured OpenCode provider/model')
            s.add_argument('--agent-timeout', type=positive_int, default=1800)
            s.add_argument('--lean-timeout', type=positive_int, default=300)
        if command in ('statement-check', 'verify'):
            s.add_argument('--lean-timeout', type=positive_int, default=300)
        if command == 'prompt':
            s.add_argument('--phase', choices=('statement', 'proof'), default='statement')
    args = p.parse_args(argv)
    try:
        if args.action in ('new', 'run'):
            if bool(args.informal) == bool(args.file):
                p.error('Provide exactly one of a quoted informal statement or --file')
            informal = args.file.read_text(encoding='utf-8') if args.file else args.informal
            ex = Experiment(args.id or next_id(root), root)
            ex.initialize(informal)
            print(f'Initialized {ex.id}: {ex.lean.relative_to(root)}')
            if args.action == 'new':
                print(f'Next: python3 scripts/leanify.py statement {ex.id}')
                print(f'Or read {ex.home.relative_to(root)}/prompts/statement.md in OpenCode')
                return 0
            if ex.agent('statement', args.agent_timeout, args.model):
                return 1
            if ex.statement_check(args.lean_timeout):
                return 1
            print(f'Next: independently audit statement, then python3 scripts/leanify.py approve {ex.id}')
            return 0
        ex = Experiment(args.id, root)
        ex.load()  # Require an initialized experiment, not just a valid name.
        if args.action == 'statement':
            return ex.agent('statement', args.agent_timeout, args.model) or ex.statement_check(args.lean_timeout)
        if args.action == 'statement-check':
            return ex.statement_check(args.lean_timeout)
        if args.action == 'approve':
            return ex.approve()
        if args.action == 'continue':
            return ex.agent('proof', args.agent_timeout, args.model) or ex.verify(args.lean_timeout)
        if args.action == 'verify':
            return ex.verify(args.lean_timeout)
        if args.action == 'prompt':
            print(ex.prompt(args.phase))
            return 0
        if args.action == 'status':
            print(json.dumps(ex.status(), indent=2))
            return 0
        raise ValueError('Unknown command')
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(cli())
