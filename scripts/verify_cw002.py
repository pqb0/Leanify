#!/usr/bin/env python3
"""CW-002 verification: frozen statement + no proof holes + Lean compilation.

This script is a local reproducibility check, not a cryptographic security boundary.
Do not let the proof agent edit this script or the template/checksum.
"""
from __future__ import annotations
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'AutoformalizationMVP' / 'CW002.lean'
START = '  -- CW002_PROOF_BEGIN\n'
END = '  -- CW002_PROOF_END\n'
# SHA-256 of all source text outside the two proof markers, computed in this starter.
FROZEN_SHA256 = '68ddce7a020e61d22dbc6c229bdf059499ceb2f179b667a57cd4ded907289ce4'

def split_parts(text: str):
    if text.count(START) != 1 or text.count(END) != 1:
        raise ValueError('Proof markers absent or duplicated')
    prefix, rest = text.split(START, 1)
    proof, suffix = rest.split(END, 1)
    return prefix, proof, suffix

def main() -> int:
    report = {'problem':'CW-002', 'status':'not_checked', 'proof_changed_only': False}
    try:
        prefix, proof, suffix = split_parts(SOURCE.read_text(encoding='utf-8'))
        frozen = prefix + START + END + suffix
        digest = hashlib.sha256(frozen.encode('utf-8')).hexdigest()
        if digest != FROZEN_SHA256:
            raise ValueError('FROZEN SOURCE MODIFIED: target statement or surrounding code changed')
        report['proof_changed_only'] = True
        without_comments = re.sub(r'/\-.*?\-/', '', proof, flags=re.S)
        without_comments = re.sub(r'--[^\n]*', '', without_comments)
        forbidden = re.findall(r'\b(?:sorry|admit|axiom|unsafe|native_decide)\b', without_comments)
        if forbidden:
            raise ValueError('Prohibited tokens in proof region: ' + ', '.join(sorted(set(forbidden))))
        if not proof.strip():
            raise ValueError('Proof body is empty')
        begin = time.monotonic()
        result = subprocess.run(['lake','env','lean','AutoformalizationMVP/CW002.lean'],
                                cwd=ROOT, capture_output=True, text=True, timeout=300)
        report['elapsed_seconds'] = round(time.monotonic() - begin, 2)
        output = result.stdout + result.stderr
        report['lean_returncode'] = result.returncode
        report['lean_output'] = output[-15000:]
        if result.returncode != 0:
            raise ValueError('Lean compile failed')
        if 'sorryAx' in output or re.search(r'declaration uses [\x27\x22]sorry', output):
            raise ValueError('Lean reports sorryAx')
        match = re.search(r"'AutoformalizationMVP\.fano_packing_bound' depends on axioms: \[([^\]]*)\]", output)
        if match is None:
            raise ValueError('Missing expected #print axioms output; needs manual review')
        axioms = set(s.strip() for s in match.group(1).split(',') if s.strip())
        allowed = {'propext','Classical.choice','Quot.sound'}
        if axioms - allowed:
            raise ValueError('Unexpected axioms: ' + ', '.join(sorted(axioms - allowed)))
        report['axioms'] = sorted(axioms)
        report['status'] = 'kernel_verified_semantic_review_pending'
    except (ValueError, subprocess.TimeoutExpired, FileNotFoundError) as e:
        report['status'] = 'failed'
        report['error'] = str(e)
    (ROOT / 'reports').mkdir(exist_ok=True)
    (ROOT / 'reports' / 'cw002_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report, indent=2))
    return 0 if report['status'] == 'kernel_verified_semantic_review_pending' else 1

if __name__ == '__main__':
    sys.exit(main())
