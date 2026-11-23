# Leanify CW004 — proof-only agent task

Read `AGENTS.md`, `problems/CW004/source.md` and
`AutoformalizationMVP/Generated/CW004.lean`. The theorem statement has been human-audited
and frozen in `problems/CW004/lock.json`.
The historical CW-001 first-task paragraph in AGENTS.md is superseded by this explicit CW004 task.

Change ONLY the contents between `-- LEANIFY_PROOF_BEGIN` and
`-- LEANIFY_PROOF_END` in `AutoformalizationMVP/Generated/CW004.lean`.
Never edit the declaration, specification, manifest, lock, markers, imports,
other project files, or verifier scripts. Do not use `sorry`, `admit`, `axiom`,
`unsafe` or `native_decide`. Use Mathlib lemmas and Lean MCP, inspect exact
Lean errors and proof states, and repair as necessary. Use at most 12 proof
iterations by default; if blocked, report the last goals and stop.

Run: `python3 scripts/leanify.py verify CW004`.
Report the complete proof, actual verification status, dependencies and
limitations. Never claim success from `sorry` elaboration.
