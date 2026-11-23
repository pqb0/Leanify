# Proof agent task CW-002

Read `AGENTS.md` and `problems/CW002.md` first. Open `AutoformalizationMVP/CW002.lean`.

**Do not read or request a mathematical proof sketch.** Find a Lean 4 proof of the frozen theorem yourself using Mathlib, the Lean language server or `lake env lean` diagnostics. Search libraries as needed.

Your write permission is limited to the text BETWEEN `-- CW002_PROOF_BEGIN` and `-- CW002_PROOF_END` inside `AutoformalizationMVP/CW002.lean`. Do not alter the statement or any other code, project dependencies, or verifier.

You may perform at most 12 propose-check-repair iterations. After each edit use `lake env lean AutoformalizationMVP/CW002.lean` to inspect errors; aim for the Lean kernel to accept the unchanged target. When you believe it is solved, run `python3 scripts/verify_cw002.py`. If it fails, fix the proof region only. Never use `sorry`, `admit`, `axiom`, or `native_decide` in the final proof. Never claim success when Lean has not actually run.

Final report: did the agent solve the theorem unaided, number of iterations, last Lean result, axioms, path of completed file, and concise summary of the proof it discovered. If no proof after the budget, report the remaining Lean goals and errors without weakening the theorem.
