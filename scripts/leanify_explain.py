#!/usr/bin/env python3
"""Opt-in, local Ollama readability draft. It NEVER edits Lean or asserts proof validity.

Usage: python3 scripts/leanify_explain.py THM007 --model qwen3.5:9b
The generated JSON is unreviewed mathematical exposition, not a proof certificate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from urllib.request import Request, urlopen

import leanify as core

ROOT = Path(__file__).resolve().parents[1]
MODEL = re.compile(r'[A-Za-z0-9_.:+-]{1,100}\Z')
DISALLOWED_LATEX = re.compile(r'\\(?:input|include|write|openout|read|catcode|href|url|html\w*|require|newcommand|def|csname|endcsname|usepackage|includegraphics)\b', re.I)


def validate_model(value: str) -> str:
    if not isinstance(value, str) or not MODEL.fullmatch(value) or re.search(r'[-_:]cloud$', value):
        raise ValueError('Use an installed local Ollama model, e.g. qwen3.5:9b (cloud models are excluded)')
    return value


def normalized_draft(obj: object, proof_available: bool) -> dict:
    if not isinstance(obj, dict):
        raise ValueError('Ollama must return a JSON object')
    formula = obj.get('statement_latex')
    if not isinstance(formula, str) or not formula.strip() or len(formula) > 7000 or DISALLOWED_LATEX.search(formula):
        raise ValueError('Missing or unsafe statement LaTeX')
    items = obj.get('proof_steps', []) if proof_available else []
    if not isinstance(items, list) or len(items) > 18:
        raise ValueError('Invalid proof step list')
    result = []
    for step in items:
        if not isinstance(step, dict):
            raise ValueError('A proof step must be an object')
        text = step.get('text', '')
        math = step.get('math', '')
        if not isinstance(text, str) or not text.strip() or len(text) > 1400:
            raise ValueError('Invalid proof step narrative')
        if not isinstance(math, str) or len(math) > 2000 or DISALLOWED_LATEX.search(math):
            raise ValueError('Invalid or unsafe proof step math')
        result.append({'text': text.strip(), 'math': math.strip()})
    notes = obj.get('limitations', '')
    if not isinstance(notes, str):
        notes = ''
    return {'statement_latex': formula.strip(), 'proof_steps': result, 'limitations': notes[:1500]}


def build_prompt(statement: str, proof: str, spec: str, verified: bool) -> str:
    state = 'The Lean proof has a recorded kernel verification.' if verified else 'The proof is not independently verified or is incomplete.'
    return f'''Convert the FOLLOWING Lean 4 formal theorem into a readable mathematics presentation.
Strict requirements:
1. Use the Lean theorem, NOT the informal source, as authoritative: retain ALL quantifiers,
   domains, constraints and the exact conclusion. If Lean differs from the source, show Lean's meaning.
2. Output a SINGLE JSON object, with exactly these fields:
   "statement_latex": MathJax-compatible LaTeX math (no $ delimiters),
   "proof_steps": array of objects with "text" (plain English) and "math" (LaTeX math),
   "limitations": plain English caveats or omissions.
3. Proof steps must be a logically complete explanatory narrative where the formal proof supports it.
   If the Lean tactics are opaque or the proof is missing, clearly state the gap in limitations
   and do NOT invent a proof. No unsupported claims, invented hypotheses or omitted cases.
4. Do not use arbitrary TeX macros, HTML, links, file I/O commands, or Markdown fences.
5. The formula and proof are PRESENTATION DRAFTS, not verified output.
Verification context: {state}

LEAN STATEMENT:
{statement[:12000]}

LEAN PROOF:
{proof[:18000] if verified else '[Not kernel verified; generate an empty proof_steps array.]'}

INFORMAL REQUEST (only as cross-check, not source of mathematical facts):
{spec[:6000]}
'''


def call_ollama(model: str, prompt: str, timeout: int = 600) -> dict:
    body = json.dumps({'model': model, 'prompt': prompt, 'stream': False, 'format': 'json',
                       'options': {'temperature': 0.05, 'num_ctx': 8192, 'num_predict': 2800}}).encode()
    req = Request('http://127.0.0.1:11434/api/generate', body,
                  {'Content-Type': 'application/json'}, method='POST')
    with urlopen(req, timeout=timeout) as res:
        result = json.loads(res.read(400000))
    if not isinstance(result, dict) or not isinstance(result.get('response'), str):
        raise ValueError('Unexpected Ollama response')
    raw = result['response'].strip()
    # JSON mode should return JSON directly; do not repair/trust arbitrary model text.
    return json.loads(raw)


def main(argv=None) -> int:
    p=argparse.ArgumentParser(description='Draft human-readable mathematics from the actual Lean theorem, locally via Ollama')
    p.add_argument('id')
    p.add_argument('--model',required=True,help='Installed LOCAL Ollama model name, e.g. qwen3.5:9b')
    p.add_argument('--timeout',type=int,default=600)
    args=p.parse_args(argv)
    identifier=core.validate_id(args.id)
    model=validate_model(args.model)
    if args.timeout < 10 or args.timeout > 900:
        p.error('Timeout must be between 10 and 900 seconds')
    ex=core.Experiment(identifier, ROOT)
    ex.load()
    source=ex.source()
    _,statement,_,proof,_=core.parts(source)
    if not statement.strip():
        raise ValueError('No generated Lean theorem statement available')
    verified=(ex.status().get('stage')=='kernel_verified' and
              (core.read_json(ex.verification_report) or {}).get('status')=='kernel_verified_semantic_audit_recorded')
    spec=ex.spec.read_text(encoding='utf-8')
    print(f'Drafting math for {identifier} using LOCAL Ollama model {model}. Lean files will not be changed.',flush=True)
    obj=call_ollama(model,build_prompt(statement,proof,spec,verified),timeout=args.timeout)
    draft=normalized_draft(obj,proof_available=verified)
    # Reject writing explanations of outdated/modified proofs.
    if ex.source() != source:
        raise ValueError('Lean source changed during explanation generation; discard draft and retry')
    draft.update({'problem':identifier,'model':'ollama/'+model,'reviewed':False,
                  'source_sha256':hashlib.sha256(source.encode()).hexdigest(),
                  'lean_verified_when_generated':verified})
    path=ex.home/'readable_explanation.json'
    tmp=None
    try:
        with tempfile.NamedTemporaryFile('w',encoding='utf-8',dir=ex.home,
                                         prefix='.readable_',suffix='.json',delete=False) as f:
            tmp=Path(f.name)
            json.dump(draft,f,ensure_ascii=False,indent=2)
            f.write('\n')
        os.replace(tmp,path)
    finally:
        if tmp is not None and tmp.exists():tmp.unlink()
    print(f'Saved UNREVIEWED LaTeX explanation: {path.relative_to(ROOT)}',flush=True)
    return 0


if __name__=='__main__':
    try: raise SystemExit(main())
    except (ValueError,OSError,json.JSONDecodeError) as exc:
        print('Explanation generation failed:',exc,file=sys.stderr)
        raise SystemExit(1)
