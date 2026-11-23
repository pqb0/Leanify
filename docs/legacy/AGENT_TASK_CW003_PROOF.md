# CW-003 — Stage B: frozen statement -> verified Lean proof

This stage begins only when the human reviewer has run
`python3 scripts/level3.py freeze` and a lock file exists at
`problems/CW003.lock.json`.

1. Read the existing statement and the source problem.
2. Do NOT edit the theorem declaration, imports, source spec, lock file,
   verifier scripts, or anything outside the `CW003_PROOF` markers.
3. Generate a Lean proof autonomously. Use Mathlib search, `lean-lsp-mcp`,
   and compiler-guided repair. You may use at most 12 substantive proof
   attempts. Do not ask the human for a proof strategy.
4. No `sorry`, `admit`, `axiom`, `unsafe`, or `native_decide` may appear in
   the final proof.
5. Run `python3 scripts/level3.py verify`, inspect the report, and correct
   compiler errors without modifying the frozen statement.
6. Report the result, complete Lean proof, number of attempts, any remaining
   errors, and whether the statement audit was already recorded.

Treat the independent verifier as authoritative for source integrity and Lean
compilation, but do not claim it automates semantic audit.
