# Leanify THM006 — statement-only agent task

Read `AGENTS.md`, `problems/THM006/source.md` and `AutoformalizationMVP/Generated/THM006.lean`.
The historical CW-001 first-task paragraph in AGENTS.md is superseded by this explicit THM006 task.

Translate the ORIGINAL informal mathematical statement faithfully into Lean 4.
Edit ONLY the text between `-- LEANIFY_STATEMENT_BEGIN` and
`-- LEANIFY_STATEMENT_END` in `AutoformalizationMVP/Generated/THM006.lean`.
The statement must contain exactly one `theorem thm006` ending in `:= by`.
Keep the existing `sorry` proof untouched. Do not change the original specification,
manifest, prompts, marker lines, scripts, other files or theorem outside the marker region.
Do not weaken quantifiers, invent hypotheses, make the theorem vacuous, or use extra axioms.

Use Mathlib and Lean language diagnostics to elaborate the theorem. Run:
`python3 scripts/leanify.py statement-check THM006`
Stop after Stage A. Report the COMPLETE declaration, exact diagnostics, and
how every mathematical assumption/conclusion corresponds to Lean.
A passing Lean elaboration is NOT proof or semantic approval.
