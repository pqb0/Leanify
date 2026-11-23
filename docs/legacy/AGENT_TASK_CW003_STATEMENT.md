# CW-003 — Stage A: natural language -> Lean statement

You are the **statement formalizer**, not the prover. The only mathematical
problem specification is `problems/CW003.md`.

1. Read that file and `AutoformalizationMVP/CW003.lean`.
2. Generate a faithful Lean 4 statement named `cw003_matching_bound` by
   replacing content strictly between `-- CW003_STATEMENT_BEGIN` and
   `-- CW003_STATEMENT_END`. End your declaration in `:= by`, with the existing
   proof region left untouched and equal to `sorry`.
3. Retain existing imports, namespace, markers, `#print axioms`, and all
   other source text verbatim. Do NOT edit any other file.
4. Run `python3 scripts/level3.py statement-check`. Fix syntax/elaboration
   errors by modifying **only** the statement region.
5. Report the precise Lean declaration in your final response, explain how
   its binders, hypotheses, and conclusion correspond to the informal source,
   and list any ambiguous mathematical interpretations.
6. STOP. Do not prove the theorem, execute `freeze`, change verifier scripts,
   or claim that successful elaboration certifies semantic fidelity.

No Lean theorem statement or proof has been preprovided for this experiment.
