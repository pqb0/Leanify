# Leanify — User guide

**Documented workflow:** v0.3.0, 23 November 2026. This guide describes the current implementation of `scripts/leanify.py`. All shell commands are run from the **repository root**. Experiment IDs such as `THM007` are examples; use an unused ID.

## 1. Prepare the environment

Leanify needs Python 3.10+, Lean 4 and Lake (`elan`), the pinned Mathlib dependency, OpenCode, and an OpenCode model. To use Lean MCP diagnostics in OpenCode, configure `lean-lsp-mcp` as described by `opencode.json`.

```bash
cd ~/Downloads/lean-autoformalization-mvp    # or your Leanify checkout
python3 --version
lake --version
opencode --version
python3 -m unittest discover -s tests -v
```

On first setup, fetch the existing pinned Mathlib artifacts:

```bash
lake exe cache get
```

Do not update Lean or Mathlib during a benchmark. The repository's `lean-toolchain`, `lakefile.lean`, and `lake-manifest.json` determine the tested environment. You can list model IDs with `opencode models`; choose a model you have access to. An OpenCode billing error is **not** a Lean failure.

## 2. Start a new theorem (Stage A)

Give Leanify a complete mathematical statement as a quoted string:

```bash
python3 scripts/leanify.py run \
  'For every natural number n, the sum of the first n odd natural numbers is n squared.' \
  --id THM007 \
  --model 'opencode/deepseek-v4.1-flash-free'
```

The provided model ID was used in previous local experiments; provider availability and costs may change. To use your OpenCode default, omit `--model`. Do **not** reuse an ID that already exists; the controller deliberately refuses to overwrite existing experiments.

`run` does the following:

1. Creates `AutoformalizationMVP/Generated/THM007.lean`, with an intentionally empty statement and a `sorry` proof placeholder.
2. Saves the exact informal statement under `problems/THM007/source.md`, together with a manifest, hashes, and generated agent tasks.
3. Invokes `opencode run --agent build` to generate the Lean declaration (statement region only).
4. Runs a fresh Lean elaboration check using `lake env lean`; the proof is still `sorry`.
5. Stops with `statement_elaborated_semantic_review_pending` if the declaration elaborates. **This is not a proof.**

Inspect the result:

```bash
cat AutoformalizationMVP/Generated/THM007.lean
cat problems/THM007/source.md
cat problems/THM007/statement_check.json
python3 scripts/leanify.py status THM007
```

A `sorry` warning and `sorryAx` in **Stage A** are expected. Other Lean errors should be investigated before approving.

### Optional: initialize without launching AI

```bash
python3 scripts/leanify.py new 'Your mathematical statement' --id THM007
python3 scripts/leanify.py statement THM007 --model 'PROVIDER/MODEL-ID'
```

For a long specification, pass `--file path/to/specification.md` with `new` or `run` instead of a quoted string. These commands also accept `--agent-timeout 1800` and `--lean-timeout 300`, in seconds, where applicable.

## 3. Independently audit and freeze the statement

Read the generated theorem declaration. Check **all** of the following before approval: the domain of every variable, all assumptions and typeclasses, quantifier order, exact conclusion, empty/boundary cases, and whether the theorem was made vacuous or unnecessarily restricted. Compare against the original text, not against what the agent claims it intended. If uncertain, do not approve.

If the declaration is faithful, run from an **interactive terminal**:

```bash
python3 scripts/leanify.py approve THM007
```

Type the exact confirmation printed by the program, e.g. `APPROVE THM007`. This saves `problems/THM007/lock.json` and fingerprints the approved statement and protected scaffold. The human approval is a recorded review decision, not a proof of semantic equivalence.

If the draft statement is incorrect, do **not** freeze it. Correct or re-run the statement-generation phase, then run:

```bash
python3 scripts/leanify.py statement-check THM007
```

Approve only after the revised statement has elaborated and been independently re-reviewed. The model is instructed to edit only the statement region.

## 4. Generate the proof (Stage B)

```bash
python3 scripts/leanify.py continue THM007 \
  --model 'opencode/deepseek-v4.1-flash-free'
```

`continue` requires a valid approval lock. OpenCode is tasked with modifying **only the proof region**. Its usual loop is: search relevant Mathlib results, propose a Lean proof, run compiler/LSP checks, inspect diagnostics, revise, and repeat. The agent's prompt asks for at most 12 attempts by default; **the Python controller currently does not enforce this exact count**.

After OpenCode exits successfully, the controller performs an independent final check. It verifies the frozen statement hashes, rejects forbidden hole/axiom tokens, calls `lake env lean`, looks for `sorryAx`, and checks the target theorem's `#print axioms` output against the allowed list. Success is reported as:

```text
kernel_verified_semantic_audit_recorded
```

Check the results:

```bash
python3 scripts/leanify.py status THM007
cat problems/THM007/verification.json
cat AutoformalizationMVP/Generated/THM007.lean
```

Run a standalone independent verification without restarting the agent:

```bash
python3 scripts/leanify.py verify THM007
```

This repeats a full Lean compile and can take over a minute. It is useful for a clean final check but is not a fast proof-development command.

## 5. Watch progress, failures, and resuming

OpenCode logs are numbered automatically (`statement_001.log`, `proof_001.log`, etc.). To find the latest:

```bash
ls -lt problems/THM007/agent_runs/
tail -f problems/THM007/agent_runs/proof_001.log
```

If a model request fails (for example, insufficient provider balance), select a usable model and **resume the existing experiment**, rather than re-running `run` with the same ID:

```bash
python3 scripts/leanify.py statement THM007 --model 'PROVIDER/MODEL-ID'
# Or after an approved statement:
python3 scripts/leanify.py continue THM007 --model 'PROVIDER/MODEL-ID'
```

If the agent failed but left a candidate proof, check it with `verify` once the file is ready. An agent exit code of zero does not by itself mean the Lean proof is accepted. If integrity checks say `FROZEN SOURCE MODIFIED`, restore or re-audit the statement; **do not** bypass the lock.

You may also work manually with OpenCode by generating task prompts:

```bash
python3 scripts/leanify.py prompt THM007 --phase statement
python3 scripts/leanify.py prompt THM007 --phase proof
```

After using a prompt manually, run `statement-check` or `verify` as appropriate. There is no interactive proof approval: proof acceptance is by the verifier.

## 6. Where the files go

```text
AutoformalizationMVP/Generated/THM007.lean    # statement and proof, marked regions
problems/THM007/
  source.md                                   # exact informal source
  manifest.json                               # provenance and initial hashes
  prompts/statement.md                        # Stage A agent instructions
  prompts/proof.md                            # Stage B agent instructions
  statement_check.json                        # Lean elaboration results
  lock.json                                   # human approval + frozen hashes
  verification.json                           # final independent proof check
  agent_runs.jsonl                            # agent invocation durations, exit codes, model
  agent_runs/                                 # raw agent logs (normally ignored by Git)
```

Previous experiments CW-001/CW-002/CW-003 use historical scripts (`pipeline.py`, `verify_cw002.py`, and `level3.py`). New experiments use `scripts/leanify.py`.

## 7. Measure and compare timing

On macOS, wrap the Stage A and Stage B commands with `/usr/bin/time -p`:

```bash
/usr/bin/time -p python3 scripts/leanify.py run \
  'Your new mathematical statement' \
  --id THM008 \
  --model 'PROVIDER/MODEL-ID'

# After inspecting and approving THM008:
/usr/bin/time -p python3 scripts/leanify.py continue THM008 \
  --model 'PROVIDER/MODEL-ID'
```

`real` is the command's wall-clock duration. `user` and `sys` are **local** CPU times, not inference times. Each experiment also records OpenCode execution durations in `agent_runs.jsonl`:

```bash
cat problems/THM008/agent_runs.jsonl
cat problems/THM008/statement_check.json
cat problems/THM008/verification.json
```

The reports' `elapsed_seconds` fields are for the **final Lean elaboration or final Lean verification**, and exclude the AI agent invocation. OpenCode duration includes model requests, tool calls, Mathlib searches, and any Lean checks the agent runs internally; it is not pure neural inference time. Final Lean checks may be repeated *inside* the agent phase and afterward by the controller, increasing total time.

**Current timestamp limitation:** In this controller version, `agent_runs.jsonl` records `started_utc` after the agent returns. Until this bug is fixed, do not use that field as a true invocation start time. The `elapsed_seconds` duration remains measured with a monotonic clock.

**THM006 reference measurements** (reported from the user's local run):

| Metric | Stage A | Stage B |
| --- | ---: | ---: |
| OpenCode execution | 156.30 s | 482.01 s |
| Final Lean check | 97.58 s | 107.03 s |
| Entire CLI command | 253.98 s | 589.09 s |

Combined command time: **843.07 s (~14m 03s)**, not including the human review interval. Verification runs for the same one-line proof varied from roughly 92 to 118 seconds; this is a reason to collect multiple trials before claiming a speedup.

## 8. Trust, safety, and reproducibility

- A `sorry`-elaborated theorem is *not* proved. Human semantic approval is separate from Lean's kernel check.
- The verifier's textual hole scan is a preliminary safeguard. The Lean checker and target axiom inspection are authoritative for the compiled formal theorem.
- Hash locks catch ordinary changes but do not securely isolate an agent that has unrestricted local filesystem access. Inspect Git diffs, and consider an execution sandbox for more sensitive projects.
- `proof_bytes` and `proof_nonblank_lines` measure **source text only**. They cannot demonstrate smaller kernel proof terms by themselves.
- The proof agent may reuse existing Mathlib theorems; that is expected, and is not evidence of a new mathematical result.
- Keep exact toolchain versions and commit manifests, specifications, generated Lean sources, human review locks, and verification JSON for reproducibility. Avoid committing personal secrets, `.lake/` caches, or raw model logs.

## 9. Commit a verified experiment

For example:

```bash
git add AutoformalizationMVP/Generated/THM008.lean problems/THM008
# Review exactly what will be committed.
git diff --cached --stat
git diff --cached

git commit -m 'THM008: autoformalize and verify theorem'
git push origin main
```

With a proper `.gitignore`, raw `agent_runs/` logs are excluded while `agent_runs.jsonl` and verification records remain. Check `git status --short` before every commit.

## 10. Known optimization work

1. Compare targeted imports against `import Mathlib`; do not assume faster compile times until measured.
2. Use a persistent Lean language server for intermediate checks and reserve an independent full kernel compile for the final proof.
3. Avoid duplicate full `verify` calls from within the agent and controller.
4. Capture individual tool/compile calls and actual proof-attempt counts for meaningful runtime and cost benchmarks.
5. Add negative/ambiguous specifications and multi-lemma theorems to test semantic fidelity and reliability.
6. Explore proof compression only after defining metrics for source size, elaborated proof terms, dependency reuse, and kernel time.
