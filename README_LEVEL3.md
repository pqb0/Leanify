# Level 3 starter — CW-003

This **overlay** extends your existing `lean-autoformalization-mvp` project.
Merge the starter's `AutoformalizationMVP/`, `problems/`, `scripts/`, and `tests/`
folders into the matching directories in your project. Put the two
`AGENT_TASK_CW003_*.md` files at the project root. Preserve CW-001 and CW-002.

## Goal

Unlike CW-002, the agent does **not** receive a formal theorem statement.
It receives only the mathematical prose in `problems/CW003.md` and must
construct the Lean theorem itself. The first phase stops before proof search.

## Phase A — statement generation

1. Open OpenCode in the project root, with your free cloud model and Lean MCP.
2. Paste: `Read AGENT_TASK_CW003_STATEMENT.md and execute Stage A only.`
3. The agent edits **only** the statement region, leaving `sorry` in the proof.
4. It runs `python3 scripts/level3.py statement-check`. This checks syntactic
   elaboration with a deliberate proof hole. It does NOT certify the meaning.

The initial `CW003.lean` deliberately does not compile until the agent creates
the theorem statement. This is intentional.

## Phase A review — done by the human, not the model that drafted the statement

Inspect `AutoformalizationMVP/CW003.lean` against `problems/CW003.md`, following
the checklist in that file. Be particularly cautious of a theorem that is true
for a trivial/vacuous reason or proves a weaker statement.

Once `statement-check` has returned `statement_elaborated_semantic_review_pending`
and you have independently checked the exact Lean declaration, run **from a
separate terminal**:

```sh
python3 scripts/level3.py freeze
```

The script requests interactive confirmation and records a SHA-256 digest of
all source bytes except the proof region in `problems/CW003.lock.json`.
It refuses to freeze a statement that changed since the last elaboration check.

IMPORTANT: This is a reproducibility guardrail, not a cryptographic security
boundary against an agent with unrestricted filesystem privileges. Keep the
lock and scripts outside the proof agent's edit permissions and review Git diffs.

## Phase B — automated proving

OpenCode prompt: `Read AGENT_TASK_CW003_PROOF.md and execute Stage B only.`

When the agent reports completion, independently run:

```sh
python3 scripts/level3.py verify
```

Successful output is `kernel_verified_semantic_audit_recorded`. This means a
human-approved frozen statement compiled and passed a basic axiom/hole audit.
It does not itself establish that the informal and formal statements are
semantically equivalent; the frozen review is the separate evidence for that.
The verification report also records proof byte length and nonblank line count
as a baseline for later **proof-compression** experiments.

## Python unit tests (no Lean toolchain needed)

```sh
python3 -m unittest discover -s tests -p 'test_level3.py' -v
```

## What is NOT implemented

There is no direct DeepSeek API adapter, multi-agent auditor, or automatic
semantic equivalence checker in this overlay. The AI interaction is supplied
by your existing OpenCode + `lean-lsp-mcp` setup. Statement approval is manual,
as it should be for a first controlled Level 3 experiment.
