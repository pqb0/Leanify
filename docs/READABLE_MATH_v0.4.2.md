# Leanify v0.4.2 — Readable mathematics from the actual Lean theorem

The mathematical preview is derived from the **formal Lean statement** in
`AutoformalizationMVP/Generated/THMXXX.lean`, never from the original informal
prompt. This matters when an agent changes a quantifier, domain, or hypothesis.

## Automatic, offline rendering

The local dashboard **Overview** and **LaTeX export** tabs and the **Review &
approve** dialog now display typeset mathematics even for theorem statements
that do not match prebuilt examples. The JavaScript renderer handles
universals, binder declarations, standard number systems, common set relations,
logical connectives, inequalities, norms, common matrices, and a useful subset
of matrix Rayleigh quotients. Unrecognized Lean identifiers are typeset
literally instead of being silently omitted. The original Lean declaration
is always available immediately below the rendering.

This generic syntax renderer **does not elaborate Lean** and is not a guaranteed
semantic translation for arbitrary Lean notation or typeclass machinery.
Human semantic approval must still check the actual Lean source.

## Proof rendering

The dashboard and downloaded `.tex` file always include a proof section. The
baseline renderer extracts intermediate `have` assertions and other formal
proof steps where possible. This is an explanatory **outline**, not
necessarily a full textbook-style argument; the exact Lean proof remains
visible and is included verbatim in the LaTeX document.

For richer, genuinely explanatory mathematics, use an installed *local* Ollama
model to draft a human-readable statement and numbered proof steps:

1. Open the dashboard and select a theorem.
2. Use **Find Ollama**, select an available local model such as `ollama/qwen3.5:9b`.
3. Go to **LaTeX export** and click **Draft mathematical explanation (local Ollama)**.
4. View the result after the background job finishes. It replaces the syntax
   presentation with an **unreviewed local-model draft** in the dashboard.
5. Compare against the Lean source. Edit the downloaded LaTeX before quoting
   the prose as a mathematical proof.

Equivalent CLI:

```bash
python3 scripts/leanify_explain.py THM007 --model qwen3.5:9b
```

- The AI request goes only to `http://127.0.0.1:11434/api/generate`.
  Cloud-designated Ollama models are rejected, but verify your locally installed
  model and its provider yourself.
- This draft does **not** change the `.lean` file, semantic review status,
  controller proofs, or the kernel verification result.
- During Stage A, the model may draft the statement, but will not generate
  a full proof from unverified proof text.
- A full AI narrative is requested only when an existing proof's verification
  is recorded as successful.
- The draft is stored in `problems/THMXXX/readable_explanation.json` and is
  invalidated automatically when the full Lean source changes. The draft is
  ignored by Git to prevent accidental publication.
- The public GitHub Pages exporter **does not publish** unreviewed AI drafts.
  It generates a conservative syntax-based statement and proof outline from
  the explicitly selected, verified Lean source snapshot.

## LaTeX export

The `.tex` file contains the original specification, a math statement from
Lean, a readable proof outline, the exact Lean statement and proof, and the
verification note. Compile with `xelatex` or `lualatex` because Lean source
contains Unicode in a `verbatim` environment.

```bash
xelatex -interaction=nonstopmode THM007.tex
```

## Limitations and correctness

- A typeset formula is **not verified by Lean**; only the frozen `.lean`
  declaration/proof is checked by the kernel.
- An AI-generated proof is **not guaranteed to be correct**, even when the
  formal Lean proof is verified. Review the exposition before publication.
- Some notations and implicit typeclass assumptions cannot be displayed as
  polished mathematics by static parsing alone; in those cases the renderer
  shows literal Lean-derived symbolic structure rather than inventing content.
- The fallback always displays something, but it may be less understandable
  than a carefully reviewed model draft for advanced theorems.
