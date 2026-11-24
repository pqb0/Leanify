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
import statistics
import tempfile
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
IBEGIN = "-- LEANIFY_IMPORTS_BEGIN\n"
IEND = "-- LEANIFY_IMPORTS_END\n"
IMPORT_LINE = re.compile(r"import Mathlib(?:\.[A-Za-z][A-Za-z0-9_]*)*\Z")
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


def import_parts(source: str) -> tuple[str, str, str]:
    """For scaffold v2, extract the unique mutable import region."""
    if source.count(IBEGIN) != 1 or source.count(IEND) != 1:
        raise ValueError('Expected exactly one import-region begin/end marker')
    before, tail = source.split(IBEGIN, 1)
    imports_text, after = tail.split(IEND, 1)
    return before, imports_text, after


def import_modules(source: str) -> list[str]:
    """Validate a narrow list of allowed Mathlib modules, not arbitrary Lean code."""
    _, block, _ = import_parts(source)
    lines = [line.strip() for line in block.splitlines() if line.strip()]
    if not 1 <= len(lines) <= 12 or any(not IMPORT_LINE.fullmatch(line) for line in lines):
        raise ValueError('Import region must contain 1-12 standalone `import Mathlib[.Module]` lines')
    modules = [line[len('import '):] for line in lines]
    if len(set(modules)) != len(modules):
        raise ValueError('Duplicate import module')
    if 'Mathlib' in modules and len(modules) != 1:
        raise ValueError('Use either full Mathlib or targeted imports, not both')
    return modules


def replace_import_modules(source: str, modules: list[str]) -> str:
    before, _, after = import_parts(source)
    new = before + IBEGIN + ''.join(f'import {name}\n' for name in modules) + IEND + after
    import_modules(new)
    return new


def outside_statement_and_imports(source: str) -> str:
    """Version 2 statement scaffold: statement and import blocks are editable."""
    return replace_import_modules(outside_statement(source), ['Mathlib'])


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
        if stage == 'statement':
            if manifest.get('format_version', 1) >= 2:
                import_modules(source)
                actual = checksum(outside_statement_and_imports(source))
            else:
                actual = checksum(outside_statement(source))
            if actual != manifest['scaffold_sha256']:
                raise ValueError('Statement phase changed the protected scaffold')

    def initialize(self, informal: str) -> None:
        if not informal.strip():
            raise ValueError('Provide a nonempty mathematical statement')
        if self.home.exists() or self.lean.exists():
            raise ValueError(f'{self.id} already exists; refusing to overwrite files')
        self.home.mkdir(parents=True)
        self.lean.parent.mkdir(parents=True, exist_ok=True)
        src = (f'{IBEGIN}import Mathlib\n{IEND}\nnamespace {NAMESPACE}\n\n'
               f'-- LEANIFY_STATEMENT_BEGIN\n'
               f'-- Write exactly one Lean theorem named {self.target}, ending in `:= by`.\n'
               f'-- LEANIFY_STATEMENT_END\n'
               f'  -- LEANIFY_PROOF_BEGIN\n  sorry\n  -- LEANIFY_PROOF_END\n\n'
               f'#print axioms {self.target}\n\nend {NAMESPACE}\n')
        source_text = '# ' + self.id + ' — Original informal statement\n\n' + informal.strip() + '\n'
        self.lean.write_text(src, encoding='utf-8')
        self.spec.write_text(source_text, encoding='utf-8')
        manifest = {
            'format_version': 2, 'problem': self.id, 'theorem': self.full_name,
            'source_lean': str(self.lean.relative_to(self.root)),
            'source_spec': str(self.spec.relative_to(self.root)),
            'created_utc': now(), 'spec_sha256': checksum(source_text),
            'scaffold_sha256': checksum(outside_statement_and_imports(src)),
            'allowed_axioms': sorted(ALLOWED_AXIOMS),
        }
        save_json(self.manifest, manifest)
        prompt_dir = self.home / 'prompts'
        prompt_dir.mkdir(exist_ok=True)
        (prompt_dir / 'statement.md').write_text(self.prompt('statement'), encoding='utf-8')
        (prompt_dir / 'proof.md').write_text(self.prompt('proof'), encoding='utf-8')

    def prompt(self, phase: str) -> str:
        if phase == 'statement' and self.manifest.exists() and self.load().get('format_version', 1) < 2:
            return f'''# Leanify {self.id} — legacy statement-only agent task

Read `AGENTS.md`, `{self.spec.relative_to(self.root)}` and `{self.lean.relative_to(self.root)}`.
Translate the informal statement faithfully into exactly one Lean theorem named
`{self.target}` ending in `:= by`. Modify ONLY the statement between
`-- LEANIFY_STATEMENT_BEGIN` and `-- LEANIFY_STATEMENT_END`.
This legacy experiment has NO editable import block. Do not change imports,
proof placeholder, markers, spec, scripts, or other project files.
Prefer warm lean-lsp-mcp diagnostics; do not run the official statement checker
when launched through the Python controller (it runs after the agent exits).
No new assumptions, weakened conclusions, extra axioms, or hidden proof holes.
Stop after generating the statement. Human semantic approval is required.
'''
        if phase == 'statement':
            return f'''# Leanify {self.id} — statement-only agent task

Read `AGENTS.md`, `{self.spec.relative_to(self.root)}` and `{self.lean.relative_to(self.root)}`.
The historical CW-001 first-task paragraph in AGENTS.md is superseded by this explicit {self.id} task.

Translate the ORIGINAL informal mathematical statement faithfully into Lean 4.
You may edit the contents of exactly TWO regions in `{self.lean.relative_to(self.root)}`:
(1) `-- LEANIFY_IMPORTS_BEGIN` through `-- LEANIFY_IMPORTS_END`: choose one
    or more targeted Mathlib imports, e.g. `import Mathlib.GroupTheory...`.
(2) `-- LEANIFY_STATEMENT_BEGIN` through `-- LEANIFY_STATEMENT_END`:
    provide precisely one `theorem {self.target}` ending in `:= by`.
Search Mathlib for declarations/modules needed for the STATEMENT, and favor a
small number of specific module imports over `import Mathlib` when possible.
The import block must consist ONLY of standalone `import Mathlib...` lines;
no comments, commands, other imports, or edits outside these two regions.
Do not spend excessive attempts minimizing imports; `import Mathlib` is a safe
fallback. The controller will test the candidate and automatically fall back
if the exact same statement elaborates only with full Mathlib.
Keep the `sorry` proof untouched. Do not change the original specification,
manifest, prompts, marker lines, scripts, other files, or frozen artifacts.
Do not weaken quantifiers, invent hypotheses, make the theorem vacuous, or use extra axioms.

Use Mathlib and the persistent Lean language server (lean-lsp-mcp) for
intermediate elaboration checks and goal diagnostics. Prefer warm LSP diagnostics;
avoid repeated cold `lake env lean` or `lake build` runs unless LSP is unavailable.
For this experiment, this incremental policy supersedes generic build guidance in AGENTS.md.
IMPORTANT: Do NOT run `python3 scripts/leanify.py statement-check {self.id}`.
The Python controller performs the single authoritative Stage A check after you exit.
If you are running this task MANUALLY outside the controller, the user must
run `python3 scripts/leanify.py statement-check {self.id}` afterward.
Stop after Stage A. Report the COMPLETE declaration, selected Mathlib modules,
diagnostics observed, and how every assumption and conclusion corresponds to Lean.
A passing elaboration is NOT proof or semantic approval.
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

Use warm lean-lsp-mcp proof-goal and diagnostic calls for intermediate checks;
do not repeatedly run slow `lake env lean`, `lake build`, or the standalone
verifier during the repair loop. For this experiment, this incremental policy
supersedes generic build guidance in AGENTS.md.
IMPORTANT: Do NOT run `python3 scripts/leanify.py verify {self.id}` yourself.
The Python controller performs the single authoritative verifier check after
you exit. If this task is run MANUALLY outside the controller, the user must
run `python3 scripts/leanify.py verify {self.id}` afterward.
Report the complete candidate proof, diagnostics you actually observed,
Mathlib dependencies, number of attempts and limitations. Do not claim
kernel verification until the controller produces its independent report.
'''
        raise ValueError('Invalid phase')

    def compile(self, timeout: int) -> tuple[int, str, float]:
        start = time.monotonic()
        proc = subprocess.run(
            ['lake', 'env', 'lean', str(self.lean.relative_to(self.root))],
            cwd=self.root, capture_output=True, text=True, timeout=timeout,
        )
        return proc.returncode, proc.stdout + proc.stderr, round(time.monotonic() - start, 2)

    def compile_temporary(self, source_text: str, timeout: int) -> tuple[int, str, float]:
        """Elaborate exact candidate source in a disposable project-local Lean file."""
        with tempfile.TemporaryDirectory(prefix='.leanify_import_trial_', dir=self.root) as tmp:
            path = Path(tmp) / 'ImportTrial.lean'
            path.write_text(source_text, encoding='utf-8')
            t0 = time.monotonic()
            proc = subprocess.run(
                ['lake', 'env', 'lean', str(path.relative_to(self.root))],
                cwd=self.root, capture_output=True, text=True, timeout=timeout,
            )
            return proc.returncode, proc.stdout + proc.stderr, round(time.monotonic() - t0, 2)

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
            if manifest.get('format_version', 1) >= 2:
                candidate_imports = import_modules(source)
                result['proposed_imports'] = candidate_imports
            else:
                candidate_imports = None
            rc, output, seconds = self.compile(timeout)
            checks = [{'imports': candidate_imports or ['Mathlib'],
                       'returncode': rc, 'elapsed_seconds': seconds,
                       'output_tail': output[-4000:]}]
            result['import_fallback_used'] = False
            if rc != 0 and candidate_imports is not None and candidate_imports != ['Mathlib']:
                fallback_source = replace_import_modules(source, ['Mathlib'])
                full_rc, full_output, full_seconds = self.compile_temporary(fallback_source, timeout)
                checks.append({'imports': ['Mathlib'], 'returncode': full_rc,
                               'elapsed_seconds': full_seconds, 'output_tail': full_output[-4000:]})
                if full_rc == 0:
                    # Only change the imports AFTER the exact same theorem with full
                    # Mathlib has passed. Never alter the statement or other code.
                    self.lean.write_text(fallback_source, encoding='utf-8')
                    source, rc, output = fallback_source, full_rc, full_output
                    result['import_fallback_used'] = True
            result['import_checks'] = checks
            result['selected_imports'] = (import_modules(source) if candidate_imports is not None
                                          else ['Mathlib'])
            result.update(lean_returncode=rc, lean_output=output[-18000:],
                          elapsed_seconds=round(sum(x['elapsed_seconds'] for x in checks), 2))
            if rc != 0:
                raise ValueError('Lean failed to elaborate candidate even after allowed import fallback')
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
            if manifest.get('format_version', 1) >= 2:
                selected_imports = import_modules(source)
                if selected_imports != report.get('selected_imports'):
                    raise ValueError('Imports changed after statement elaboration check')
                print('Selected imports: ' + ', '.join(selected_imports))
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
                'selected_imports': import_modules(source) if manifest.get('format_version', 1) >= 2 else ['Mathlib'],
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
        if manifest.get('format_version', 1) >= 2:
            modules = import_modules(src)
            if modules != lock.get('selected_imports'):
                raise ValueError('Frozen Mathlib imports modified')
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
        started_utc = now()  # Capture BEFORE invoking the agent (fixed in v0.4).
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
            finished_utc = now()
            event = {'phase': phase, 'started_utc': started_utc, 'finished_utc': finished_utc,
                     'elapsed_seconds': round(time.monotonic() - start, 2),
                     'opencode_exit_code': rc, 'log': str(output_path.relative_to(self.root)),
                     'model': model or 'OpenCode default', 'schema_version': 2}
            with (self.home / 'agent_runs.jsonl').open('a', encoding='utf-8') as f:
                f.write(json.dumps(event) + '\n')
        return 0 if rc == 0 else 1

    def run_phase(self, phase: str, agent_timeout: int, lean_timeout: int,
                  model: str | None = None) -> int:
        """Run one agent then exactly one authoritative controller check.

        This wrapper records the complete active Stage A/B wall duration before
        any future standalone `verify` can replace the last verification report.
        """
        if phase not in ('statement', 'proof'):
            raise ValueError('Phase must be statement or proof')
        started_utc = now()
        start = time.monotonic()
        agent_rc = None
        check_rc = None
        try:
            agent_rc = self.agent(phase, agent_timeout, model)
            if agent_rc == 0:
                check_rc = (self.statement_check(lean_timeout) if phase == 'statement'
                            else self.verify(lean_timeout))
            return 1 if agent_rc != 0 else check_rc
        finally:
            event = {'schema_version': 1, 'phase': phase,
                     'started_utc': started_utc, 'finished_utc': now(),
                     'elapsed_seconds': round(time.monotonic() - start, 2),
                     'agent_exit_code': agent_rc, 'final_check_exit_code': check_rc,
                     'model': model or 'OpenCode default'}
            with (self.home / 'stage_runs.jsonl').open('a', encoding='utf-8') as f:
                f.write(json.dumps(event) + '\n')
            print(f'Leanify {phase} stage elapsed: {event["elapsed_seconds"]:.2f} s '
                  '(agent + controller check; excludes human audit)', flush=True)

    def metrics(self) -> dict:
        """Last recorded agent run per phase + final checks. Review gap excluded.

        Historical v0.3 events recorded `started_utc` *after* completion, so
        older timestamps are explicitly labeled non-start timestamps.
        """
        result: dict = {'problem': self.id, 'agent_phases': {}, 'lean_checks': {}}
        records = self.home / 'agent_runs.jsonl'
        if records.exists():
            for line in records.read_text(encoding='utf-8').splitlines():
                if not line.strip():
                    continue
                event = json.loads(line)
                phase = event.get('phase')
                if phase not in ('statement', 'proof'):
                    continue
                result['agent_phases'][phase] = {
                    'elapsed_seconds': event.get('elapsed_seconds'),
                    'model': event.get('model'),
                    'opencode_exit_code': event.get('opencode_exit_code'),
                    'started_utc': event.get('started_utc'),
                    'finished_utc': event.get('finished_utc'),
                    'timestamp_note': ('accurate_start' if 'finished_utc' in event
                                       else 'v0.3: started_utc was recorded at completion'),
                }
        for phase, path in [('statement', self.statement_report), ('proof', self.verification_report)]:
            if path.exists():
                report = read_json(path)
                result['lean_checks'][phase] = {
                    'elapsed_seconds': report.get('elapsed_seconds'),
                    'status': report.get('status'),
                }
        durations = [x.get('elapsed_seconds') for x in result['agent_phases'].values()]
        durations += [x.get('elapsed_seconds') for x in result['lean_checks'].values()]
        result['legacy_snapshot_sum_seconds'] = round(sum(x for x in durations if isinstance(x, (int, float))), 2)
        # Stage wall times are authoritative for v0.4+ pipeline runs; report
        # overwrites from a later manual `verify` cannot retroactively change them.
        stage_events_path = self.home / 'stage_runs.jsonl'
        if stage_events_path.exists():
            result['stage_wall_times'] = {}
            for line in stage_events_path.read_text(encoding='utf-8').splitlines():
                if line.strip():
                    event = json.loads(line)
                    if event.get('phase') in ('statement', 'proof'):
                        result['stage_wall_times'][event['phase']] = event
            result['stage_active_wall_seconds'] = round(sum(
                entry['elapsed_seconds'] for entry in result['stage_wall_times'].values()), 2)
        result['note'] = ('Stage wall times (v0.4+) are captured during each actual pipeline stage, '
                          'excluding human review. Legacy snapshot sum combines latest agent events '
                          'and latest stage reports; manual verification can overwrite a report, '
                          'so do NOT treat that legacy sum as a measured end-to-end runtime. '
                          'Intermediate Lean calls inside agent time remain unseparated.')
        return result

    def benchmark_imports(self, imports: list[str], repeats: int, timeout: int) -> int:
        """Compile temporary copies with baseline and alternate imports.

        Never edits the audited source or lock; benchmark results are NOT an
        acceptance-verification result. Run on the user's real Lean machine.
        """
        for item in imports:
            if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_.]*', item):
                raise ValueError(f'Invalid module name: {item!r}')
        if not imports or not repeats > 0:
            raise ValueError('Provide at least one --import and positive --repeats')
        source = self.source()
        if IBEGIN in source:
            import_modules(source)  # Validate original source first.
        elif not source.startswith('import Mathlib\n') or source.count('import Mathlib\n') != 1:
            raise ValueError('Import benchmark requires a recognized Mathlib source scaffold')
        if self.lock.exists():
            self.frozen_integrity()
        else:
            self.integrity(self.load(), source, stage='statement')
        if IBEGIN in source:
            baseline = replace_import_modules(source, ['Mathlib'])
            alternate = replace_import_modules(source, imports)
        else:
            baseline = source
            alternate = ''.join(f'import {name}\n' for name in imports) + source[len('import Mathlib\n'):]
        trial_source = {'baseline': baseline, 'candidate': alternate}
        results = []
        with tempfile.TemporaryDirectory(prefix='.leanify_bench_', dir=self.root) as tmp:
            benchdir = Path(tmp)
            for repeat in range(repeats):
                # Alternate order to mitigate warm-cache and scheduling bias.
                variants = ('baseline', 'candidate') if repeat % 2 == 0 else ('candidate', 'baseline')
                for variant in variants:
                    path = benchdir / f'{variant}.lean'
                    path.write_text(trial_source[variant], encoding='utf-8')
                    t0 = time.monotonic()
                    try:
                        proc = subprocess.run(
                            ['lake', 'env', 'lean', str(path.relative_to(self.root))],
                            cwd=self.root, capture_output=True, text=True, timeout=timeout)
                        results.append({'variant': variant, 'repeat': repeat + 1,
                                        'elapsed_seconds': round(time.monotonic() - t0, 2),
                                        'returncode': proc.returncode,
                                        'output_tail': (proc.stdout + proc.stderr)[-4000:]})
                    except (OSError, subprocess.TimeoutExpired) as exc:
                        results.append({'variant': variant, 'repeat': repeat + 1,
                                        'elapsed_seconds': round(time.monotonic() - t0, 2),
                                        'returncode': None, 'error': str(exc)})
        summary = {}
        for variant in ('baseline', 'candidate'):
            subset = [x for x in results if x['variant'] == variant]
            success = len(subset) == repeats and all(x['returncode'] == 0 for x in subset)
            measurements = [x['elapsed_seconds'] for x in subset if x['returncode'] == 0]
            summary[variant] = {
                'all_compiled': success,
                'median_seconds': round(statistics.median(measurements), 2) if measurements else None,
                'observations': len(subset),
            }
        # Ensure candidate really proves the same target and has the same axiom dependencies.
        def axioms_of(output: str) -> set[str] | None:
            name = re.escape(self.full_name)
            m = re.search(rf"'{name}' depends on axioms: \[([^\]]*)\]", output)
            if m:
                return {s.strip() for s in m.group(1).split(',') if s.strip()}
            if re.search(rf"'{name}' does not depend on any axioms", output):
                return set()
            return None
        baseline_axioms = [axioms_of(r.get('output_tail', '')) for r in results if r['variant'] == 'baseline']
        candidate_axioms = [axioms_of(r.get('output_tail', '')) for r in results if r['variant'] == 'candidate']
        # The experiment may have a sorry hole at Stage A; that's okay for a speed
        # comparison but not a verified proof. Do not claim success if axiom report missing.
        same_axioms = (all(x is not None for x in baseline_axioms + candidate_axioms)
                       and len(baseline_axioms) == repeats and len(candidate_axioms) == repeats
                       and all(x == baseline_axioms[0] for x in baseline_axioms + candidate_axioms))
        valid = summary['baseline']['all_compiled'] and summary['candidate']['all_compiled'] and same_axioms
        b = summary['baseline']['median_seconds']
        c = summary['candidate']['median_seconds']
        result = {'problem': self.id, 'status': 'comparable' if valid else 'not_comparable',
                  'source_sha256': checksum(source), 'candidate_imports': imports, 'repeats': repeats,
                  'summary': summary, 'axioms_match': same_axioms, 'runs': results,
                  'median_speedup': round(b/c, 3) if valid and b and c else None,
                  'note': ('Temporary-file experiment only; no verified source file was edited. '
                           'If changing imports in a frozen theorem, re-audit/re-freeze before using it as a new baseline.')}
        directory = self.home / 'benchmarks'
        directory.mkdir(exist_ok=True)
        output = directory / f'imports_{datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")}.json'
        save_json(output, result)
        print(json.dumps(result, indent=2))
        print(f'Benchmark saved: {output.relative_to(self.root)}')
        return 0 if valid else 1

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
    for command in ('statement', 'statement-check', 'approve', 'continue', 'verify', 'status', 'prompt', 'metrics', 'bench-imports'):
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
        if command == 'bench-imports':
            s.add_argument('--import', dest='imports', action='append', required=True,
                           help='Candidate Lean module; repeat for multiple modules')
            s.add_argument('--repeats', type=positive_int, default=2)
            s.add_argument('--lean-timeout', type=positive_int, default=300)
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
            if ex.run_phase('statement', args.agent_timeout, args.lean_timeout, args.model):
                return 1
            print(f'Next: independently audit statement, then python3 scripts/leanify.py approve {ex.id}')
            return 0
        ex = Experiment(args.id, root)
        ex.load()  # Require an initialized experiment, not just a valid name.
        if args.action == 'statement':
            return ex.run_phase('statement', args.agent_timeout, args.lean_timeout, args.model)
        if args.action == 'statement-check':
            return ex.statement_check(args.lean_timeout)
        if args.action == 'approve':
            return ex.approve()
        if args.action == 'continue':
            return ex.run_phase('proof', args.agent_timeout, args.lean_timeout, args.model)
        if args.action == 'verify':
            return ex.verify(args.lean_timeout)
        if args.action == 'prompt':
            print(ex.prompt(args.phase))
            return 0
        if args.action == 'status':
            print(json.dumps(ex.status(), indent=2))
            return 0
        if args.action == 'metrics':
            print(json.dumps(ex.metrics(), indent=2))
            return 0
        if args.action == 'bench-imports':
            return ex.benchmark_imports(args.imports, args.repeats, args.lean_timeout)
        raise ValueError('Unknown command')
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(cli())
