# Lean 4 Autoformalization Pipeline — MVP 0.1

This is an **initial, auditable scaffold**, not an autonomous AI system.
The input specification, candidate Lean proof, independent finite-instance tests,
agent prompt generation, kernel check, and JSON reporting are implemented.
An automatic model-provider adapter and error-driven repair loop are NOT implemented yet.

## First theorem

For a finite codebook of binary supports, each of cardinality `k`, and `B ≤ k`:

`max_pairwise_overlap ≤ B` iff `min_pairwise_Hamming_distance ≥ 2*(k-B)`.

The statement is a project-specific formulation assembled from standard set identities.
It is not claimed to be a new mathematical theorem or conclusively absent from all Lean libraries.

## Prerequisites

- Python 3.9+
- [elan](https://github.com/leanprover/elan) to install Lean 4 and Lake
- Internet access for first-time Mathlib setup

The repo pins Lean and Mathlib to `v4.36.0`.

## Commands

```sh
lake update
lake exe cache get
python3 -m unittest discover -s tests -v
python3 scripts/pipeline.py prompt
python3 scripts/pipeline.py verify
```

- `prompt` writes `reports/agent_prompt.md` for a model or coding agent.
- `verify` checks for holes and unsafe declarations, invokes the Lean compiler,
  and writes `reports/verification.json`.
- `verify` reports `kernel_compiled_axiom_review_needed` rather than claiming
  mathematical certification from compilation alone.
- Review Lean's `#print axioms` output for unexpected axioms and manually audit
  the formal theorem against `problems/constant_weight.md`.

## States

- `verification_unavailable`: no Lean/Lake installed.
- `hole_or_unsafe_declaration`: a prohibited token appeared in the source.
- `compilation_failed`: Lean rejected the proof.
- `untrusted_axiom`: a `sorryAx` or sorry warning appeared.
- `timeout`: Lean failed to complete in the configured time.
- `kernel_compiled_axiom_review_needed`: Lean compiler accepted the source,
  the preliminary hole scan passed; final semantic/axiom audit still required.

## Planned next phases

1. Add a model-provider interface to generate candidate formal statements (separate from proofs).
2. Retrieve Mathlib theorem signatures and project-neighboring lemmas, not just free-text results.
3. Typecheck generated statements before proof search.
4. Add specification audits: generated examples, boundary cases, model-theoretic sanity tests,
   independent human or model review, and regression tests against altered assumptions.
5. Add a bounded, reproducible propose/compile/repair loop with structured failure codes.
6. Track provenance, versioned dependencies, kernel audit, and separate statement/proof status.
7. Progress to the Fano-plane optimal codebook theorem in `problems/constant_weight.md`.
   Note: a Fano-plane design has already been formalized by third parties; the
   coding-theoretic upper bound is a distinct target that requires a fresh audit.

## Environment disclosure

Lean/Lake were unavailable in the initial authoring environment and outbound
network setup was unavailable, so the bundled Lean code is **not certified to compile**.
The Python specification tests were executed separately and do not substitute
for Lean checking.
