# Agent instructions for Lean research formalization

This repository is for **faithful mathematical formalization**, not merely making files compile. Before doing any work, read the current project's toolchain, its source specification, and `docs/ROADMAP.md` (or `ROADMAP.md`).

## Non-negotiable rules

1. Preserve the intended mathematical theorem, including all binders, types, parameters, hypotheses, definitions, and quantifiers. Distinguish mathematical assumptions from proof convenience.
2. Do not weaken a theorem or introduce a new axiom to force compilation. Do not use `sorry`, `admit` or unreviewed `native_decide` as a final solution.
3. Do not modify an audited/frozen statement while performing proof repair. Report if the statement itself seems incorrect and request a new statement audit.
4. Use Mathlib search (including Loogle/LeanSearch/local search when available) before reimplementing an existing result.
5. After every candidate, inspect exact diagnostics or Lean goal states. Give each repair a reason; cap attempts and report blockers.
6. A successful `lake build` is necessary but not sufficient: inspect `#print axioms` and audit semantics independently.
7. Report measured evidence only. If Lean is unavailable, label the code unverified. If a result may be previously formalized, say that a novelty search is incomplete.
8. Commit provenance and reproducibility information, not API keys, downloaded model weights, secret environment files or machine-specific caches.
9. Work only inside the project and prefer a restricted execution sandbox; do not execute unreviewed third-party installation scripts.
10. Never run parallel workers editing the same proof file or statement anchor.

## Proof task contract

For every assigned theorem, provide:

- source reference, mathematical statement and identified assumptions;
- exact target Lean declaration and unchanged statement checksum;
- relevant Mathlib dependencies and a concise mathematical proof plan;
- actual Lean diagnostics, tests and build commands executed;
- exact `#print axioms` result and any exceptions requiring review;
- separate statement-audit and proof-verification status;
- if blocked, a precise remaining goal and the attempts made, not a success claim.

## Default bounded proof cycle

Read specification -> retrieve Mathlib candidates -> propose -> inspect proof goals/diagnostics -> repair -> `lake build` -> inspect axioms -> independent source audit -> register status.

Use a maximum of 12 proof iterations by default, changing the limit only with an explicit experiment setting. A failure to prove is not a counterexample; a statement compiling with a different meaning is not success.

## First task

Start with `CW-001` in the existing `lean-autoformalization-mvp` project. Its proof was initially generated without a running Lean toolchain. Verify compilation, repair problems without changing the intended theorem, audit axioms, and produce a reproducible report before starting `CW-002`.
