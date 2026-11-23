# Leanify THM005 — proof-only agent task

Read `AGENTS.md`, `problems/THM005/source.md` and
`AutoformalizationMVP/Generated/THM005.lean`. The theorem statement has been human-audited
and frozen in `problems/THM005/lock.json`.
The historical CW-001 first-task paragraph in AGENTS.md is superseded by this explicit THM005 task.

Change ONLY the contents between `-- LEANIFY_PROOF_BEGIN` and
`-- LEANIFY_PROOF_END` in `AutoformalizationMVP/Generated/THM005.lean`.
Never edit the declaration, specification, manifest, lock, markers, imports,
other project files, or verifier scripts. Do not use `sorry`, `admit`, `axiom`,
`unsafe` or `native_decide`. Use Mathlib lemmas and Lean MCP, inspect exact
Lean errors and proof states, and repair as necessary. Use at most 12 proof
iterations by default; if blocked, report the last goals and stop.

Run: `python3 scripts/leanify.py verify THM005`.
Report the complete proof, actual verification status, dependencies and
limitations. Never claim success from `sorry` elaboration.
