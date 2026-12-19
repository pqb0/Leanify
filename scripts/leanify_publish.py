#!/usr/bin/env python3
"""Export an explicit allowlist of currently verified Leanify experiments to GitHub Pages.

The static snapshot intentionally contains no agent logs, local paths, prompts, or keys.
GitHub Pages cannot run Lean/OpenCode/Ollama: this is read-only publication.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import leanify as core

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / 'docs' / 'data' / 'experiments.json'


def extract_public_record(ex: core.Experiment) -> dict:
    status = ex.status()
    if status.get('stage') != 'kernel_verified':
        raise ValueError(f'{ex.id}: only currently kernel-verified, unchanged experiments can be published')
    lock, source = ex.frozen_integrity()
    verification = core.read_json(ex.verification_report)
    if verification.get('status') != 'kernel_verified_semantic_audit_recorded':
        raise ValueError(f'{ex.id}: missing successful verification report')
    _, statement, _, proof, _ = core.parts(source)
    _, imp, _ = core.import_parts(source)
    core.import_modules(source)
    if core.checksum(proof) != verification.get('proof_sha256'):
        raise ValueError(f'{ex.id}: current proof differs from the verified proof')
    if 'sorryAx' in json.dumps(verification) or core.BLOCKED.search(core.strip_comments(source)):
        raise ValueError(f'{ex.id}: prohibited proof placeholder detected')
    spec = ex.spec.read_text(encoding='utf-8')
    spec = re.sub(r'^# .*?\n\s*', '', spec).strip()
    # Conservative guard against accidental publication of obvious local/private material.
    sensitive = ('/Users/', '/home/', 'BEGIN PRIVATE KEY', 'Bearer ', 'api_key=', 'OPENAI_API_KEY=')
    if any(x in (spec + source) for x in sensitive):
        raise ValueError(f'{ex.id}: potential private data in source; inspect before publishing')
    if not spec or not statement.strip():
        raise ValueError(f'{ex.id}: missing source specification or formal statement')
    # Include ONLY the selected Lean import/statement/proof. Not other source comments
    # or repository-local commands, file names, logs, or model prompts.
    prefix = ('-- LEANIFY_IMPORTS_BEGIN\n' + imp.strip() + '\n-- LEANIFY_IMPORTS_END\n'
              'namespace Leanify.Generated\n-- LEANIFY_STATEMENT_BEGIN\n' + statement.strip()
              + '\n-- LEANIFY_STATEMENT_END\n  -- LEANIFY_PROOF_BEGIN\n'
              + proof.strip() + '\n  -- LEANIFY_PROOF_END\nend Leanify.Generated\n')
    if len(prefix) > 100_000 or len(spec) > 30_000:
        raise ValueError(f'{ex.id}: output too large for public snapshot')
    return {
        'problem': ex.id,
        'title': ' '.join(spec.split())[:94],
        'demo': False,
        'spec': spec,
        'lean': prefix,
        'status': {'stage': 'kernel_verified', 'problem': ex.id},
        'verification': {
            'status': 'kernel_verified_semantic_audit_recorded',
            'axioms': verification.get('axioms', []),
            'proof_nonblank_lines': verification.get('proof_nonblank_lines'),
            'proof_sha256': verification.get('proof_sha256'),
        },
        'metrics': {
            'stage_active_wall_seconds': ex.metrics().get('total_recorded_active_seconds'),
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description='Publish selected verified Leanify theorems to /docs/ for GitHub Pages')
    parser.add_argument('--ids', nargs='+', required=True, help='Explicit public theorem allowlist, e.g. THM007 THM009')
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args(argv)
    if len(set(args.ids)) != len(args.ids):
        parser.error('Duplicate experiment IDs')
    rows = []
    for identifier in args.ids:
        core.validate_id(identifier)
        ex = core.Experiment(identifier, ROOT)
        ex.load()
        rows.append(extract_public_record(ex))
    text = json.dumps(rows, ensure_ascii=False, indent=2) + '\n'
    if args.dry_run:
        print(f'Would publish {len(rows)} experiments: {", ".join(args.ids)}')
        print(f'Output file: {args.output}')
        return 0
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(text, encoding='utf-8')
    print(f'Published snapshot: {args.output}\nRecords: {", ".join(args.ids)}')
    print('This is a PUBLIC file. Inspect it and git diff before committing.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
