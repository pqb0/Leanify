# Leanify reusable autoformalization pipeline (v0.2)

This is the **first generic controller** following CW-001, CW-002, and CW-003.
Instead of preparing one verification script and agent prompt per theorem, it creates
all metadata, Lean source, prompts, and reports from a single informal statement.

## Prerequisites

- Run commands in the **project root** (`lean-autoformalization-mvp`, or your Leanify checkout).
- Python 3.10+, Lean/Lake/Mathlib already configured in this repo.
- OpenCode CLI installed and configured with a working model and `lean-lsp-mcp`.
- The OpenCode `build` agent must be able to edit local project files.
- Use `opencode run --help` to check your installed OpenCode CLI. If your version
  uses a different CLI syntax, use the generated `prompt` command in the TUI instead.

No Python dependencies are added. The controller does not modify legacy CW files.

## Fastest path: one command to start a theorem

```bash
python3 scripts/leanify.py run \
  'Take eleven labeled points. Form a collection of unordered triples of distinct points, with no point shared by two different triples. Prove that the collection contains at most three triples.' \
  --id CW004
```

`run` creates `CW004`, invokes `opencode run --agent build` with the generated
statement task, then runs a Lean statement check. A **successful statement
check is not a proof and is not an informal/formal semantics certificate**.

Read the Lean declaration in `AutoformalizationMVP/Generated/CW004.lean` and
compare it against `problems/CW004/source.md`. An agent cannot grant approval
on your behalf. Then run, from a real interactive terminal:

```bash
python3 scripts/leanify.py approve CW004
```

Only approve after checking binders, types, hypotheses, quantifiers, and
conclusion. The approval records a SHA-256 lock of the entire Lean file
**except the proof region** and the natural-language specification.

Then run:

```bash
python3 scripts/leanify.py continue CW004
python3 scripts/leanify.py status CW004
```

`continue` invokes OpenCode with the proof-only task, then independently runs
`lake env lean` and checks `#print axioms`. If OpenCode exits unsuccessfully,
fix the blocker and rerun `continue` (or use `verify` on a manually completed
proof). Logs are saved under `problems/CW004/agent_runs/` and excluded from Git.

## Manual OpenCode alternative

If you prefer the interactive OpenCode interface, start with:

```bash
python3 scripts/leanify.py new 'Your mathematical theorem' --id THM001
python3 scripts/leanify.py prompt THM001 --phase statement
```

Paste the printed task into OpenCode and let it edit the statement region.
Then:

```bash
python3 scripts/leanify.py statement-check THM001
python3 scripts/leanify.py approve THM001
python3 scripts/leanify.py prompt THM001 --phase proof
```

Paste the proof task into OpenCode, and afterwards run:

```bash
python3 scripts/leanify.py verify THM001
```

You can also initiate OpenCode agent phases from Python:

```bash
python3 scripts/leanify.py statement THM001
python3 scripts/leanify.py continue THM001
```

Omit `--id` to allocate the next unused `THMnnn` identifier automatically.
Use `--file example.tex` rather than a quoted string for a longer problem.
Use `--model provider/model` with `run`, `statement`, or `continue` to override
the model configured in OpenCode. If omitted, your current configured default
model is used. A run timeout can be set with `--agent-timeout 1800` and a Lean
compiler timeout with `--lean-timeout 300` (seconds).

## Files generated for each new problem

```text
AutoformalizationMVP/Generated/CW004.lean  # One Lean module, statement/proof regions
problems/CW004/
  source.md                                # Exact informal mathematical source
  manifest.json                            # Original-source and scaffold SHA-256
  prompts/statement.md                     # Generated Stage A task
  prompts/proof.md                         # Generated Stage B task
  statement_check.json                     # Produced after elaboration
  lock.json                                # Produced only after human approval
  verification.json                        # Produced after proof check
  agent_runs.jsonl                         # OpenCode invocations and timing
  agent_runs/                               # Raw OpenCode logs, Git-ignored
```

The theorem is named `Leanify.Generated.cw004` in this example.

## Meaning of each result

| Stage | Status | What it establishes |
| --- | --- | --- |
| A | `statement_elaborated_semantic_review_pending` | Lean elaborated candidate with intentional `sorry`; no proof and no semantic certificate |
| Audit | `human_semantic_review_recorded` | A human records approval of the exact declaration against original prose |
| B | `kernel_verified_semantic_audit_recorded` | Frozen declaration compiled; proof contains no prohibited tokens and the target theorem's reported axioms are allowlisted |
| Any | `failed` | Inspect the report and agent logs |

The SHA-256 guards detect *ordinary or accidental edits* to frozen regions.
They are **not a secure sandbox** against an agent allowed to change verifier
code, lock files, or model output. For stronger isolation, enforce filesystem
permissions or run the agent in a sandbox with write access limited to the
appropriate region/artifact, and compare Git diffs. Human review remains a
separate mathematical responsibility.

The raw source proof byte count and nonblank-line count are baseline *surface*
metrics, not measures of actual compiled proof-term complexity. Final Lean
compilation times exclude OpenCode generation time; agent runs record separate
timing, but not the model's complete internal iteration count.

## Tests

```bash
python3 -m unittest discover -s tests -p 'test_leanify.py' -v
python3 -m unittest discover -s tests -v
```

The generic controller tests use mocked Lean compiler outputs to validate
workflow logic. They are **not** demonstrations of an actual theorem being
kernel-checked. The already recorded CW-003 experiment supplies that precedent;
run the first real CW004 before claiming the generic orchestration works end-to-end.

## Git cleanup

Add the included `.gitignore` to the project root. Git ignores don't untrack
previously committed caches. To remove tracked caches without deleting local
copies, run from the repository root:

```bash
git rm -r --cached --ignore-unmatch .lake .DS_Store tests/__pycache__ scripts/__pycache__
git status --short
```

Inspect all staged changes before committing. Avoid staging secrets or raw
agent transcripts. The existing CW-001/002/003 proofs and verification reports
are retained unchanged.

## Next release targets

- A *separate*, structured semantic reviewer with examples/counterexamples;
  still require human approval for research-level claims.
- Robust machine-readable model events and bounded, resumable, error-classified
  repair loops; the current agent performs its own internal attempts.
- Mathlib retrieval, theorem-neighborhood indexing, and proof-term metrics.
- Regression harness for multiple novel natural-language problems.
