# Leanify

**Leanify** is an experimental, reproducible pipeline for translating informal mathematics into Lean 4 statements and obtaining kernel-checked proofs using an AI coding agent, Mathlib, and a local Lean toolchain.

**Documented baseline:** v0.3.0 (23 November 2026). This is a research prototype, not a general-purpose automatic mathematician. Six small experiments have reported successful formal proof verification; the scope and reliability of the system beyond these examples remain unmeasured.

## How it works

I provide a mathematical statement in ordinary language. Leanify's Python controller creates an experiment with a source specification, a Lean file, and agent instructions. In **Stage A**, OpenCode runs a configured AI model to interpret the statement, consult Lean/Mathlib as needed, and generate a Lean theorem declaration. Lean elaborates the declaration with a temporary `sorry` proof hole. I review the generated binders, hypotheses, and conclusion against the original mathematics; if they match, I approve the statement and Leanify freezes its contents with SHA-256 checksums. In **Stage B**, OpenCode asks the model to find a proof, using Mathlib retrieval, Lean diagnostics, and iterative repair. Finally, an independent Python verifier ensures the approved statement has not changed, checks for prohibited proof holes, compiles the proof with Lean, audits reported axiom dependencies, and writes reproducible results. The semantic audit is **human**, while the formal proof check is performed by **Lean**.

```text
Natural-language theorem
       |
       v
Experiment initialization (Python)
       |
       v
Stage A: AI formalization + Lean elaboration (temporary sorry)
       |
       v
Human semantic review + SHA-256 statement freeze
       |
       v
Stage B: AI proof search + Mathlib + compiler-guided repair
       |
       v
Independent Lean compilation + axiom/integrity checks
       |
       v
Verified formal theorem + reports
```

## Quick start

Run from the root of your local Leanify checkout. Python 3.10+, Lean 4/Lake, Mathlib, and an OpenCode CLI with a working model are required.

```bash
python3 -m unittest discover -s tests -v

python3 scripts/leanify.py run \
  "Every subgroup of a cyclic group is cyclic." \
  --id THM006 \
  --model "opencode/deepseek-v4.1-flash-free"
```

`run` initializes and executes **Stage A only**. The example uses the historical ID `THM006`; **use a new unused ID** for a fresh run. The model identifier is an example of the previously tested configuration and is subject to provider availability.

After Stage A, review the generated declaration against `problems/<ID>/source.md`:

```bash
cat AutoformalizationMVP/Generated/<ID>.lean
python3 scripts/leanify.py approve <ID>
python3 scripts/leanify.py continue <ID> --model "PROVIDER/MODEL-ID"
python3 scripts/leanify.py status <ID>
```

Replace `<ID>` with the exact experiment ID (e.g., `THM007`) and `PROVIDER/MODEL-ID` with a configured OpenCode model. `approve` requires a real interactive terminal and explicit confirmation. Do not approve a declaration simply because it compiles with `sorry`.

**Detailed commands, troubleshooting, timing, and reproducibility:** [docs/USAGE.md](docs/USAGE.md).  
**Technical controller protocol:** [docs/UNIVERSAL_PIPELINE.md](docs/UNIVERSAL_PIPELINE.md).  
**Research roadmap:** [docs/ROADMAP.md](docs/ROADMAP.md).

## Recorded experiments

| ID | Area | Demonstrated capability | Reported result |
| --- | --- | --- | --- |
| CW-001 | Coding theory | Verification of supplied constant-weight set identities | Lean compilation and finite-instance tests passed |
| CW-002 | Combinatorics | Autonomous proof of a Fano-style packing upper bound | Kernel verified; independent semantic review not recorded in report |
| CW-003 | Combinatorics | Natural-language statement + autonomous matching-bound proof | Semantic review recorded; kernel verified |
| CW-004 | Combinatorics | First end-to-end run of reusable controller | Semantic review recorded; kernel verified |
| THM005 | Arithmetic | Autoformalized sum of cubic differences; induction proof | Semantic review recorded; kernel verified |
| THM006 | Abstract algebra | Autoformalized cyclic-subgroup theorem; Mathlib retrieval | Semantic review recorded; kernel verified |

The results above are experimental demonstrations, **not newly discovered mathematical theorems**. In THM006, the agent reused the existing Mathlib instance `Subgroup.isCyclic` and simplified its proof to one line. In THM005, it generated a five-line induction proof using `Finset.sum_range_succ` and `ring`.

## Benchmark snapshot

Times below are **individual final Lean compilation runs**, not full agent execution durations. Distinct runs can vary even when the proof is unchanged.

| Experiment | Final Lean check | Proof size (source) |
| --- | ---: | ---: |
| CW-002 | 77.15 s | Not recorded |
| CW-003 | 78.60 s | 972 bytes / 22 nonblank lines |
| CW-004 | 75.32 s | 723 bytes / 15 nonblank lines |
| THM005 | 85.40 s | 97 bytes / 5 nonblank lines |
| THM006 | 107.03 s (controller); later manual run 117.77 s | 36 bytes / 1 line |

For **THM006**, the two command-level wall-clock timings were:

| Phase | OpenCode agent | Final Lean check | Total wall-clock |
| --- | ---: | ---: | ---: |
| Stage A: statement | 156.30 s | 97.58 s | 253.98 s |
| Stage B: proof | 482.01 s | 107.03 s | 589.09 s |
| **Combined** | **638.31 s** | **204.61 s** | **843.07 s (~14m 03s)** |

This excludes time spent on human semantic review. **Agent duration includes tool calls, Mathlib lookup, and intermediate Lean checks**, not solely model inference. During THM006, the agent also ran official verification twice internally (92.10 s and 105.77 s), so repeated cold checks are an important optimization target.

## Trust model and limitations

- An elaborated theorem containing `sorry` is **not** a proved theorem.
- Lean verifies the **formal** claim, not its fidelity to the original natural-language source; this remains a separate human audit.
- SHA-256 statement locks protect against ordinary changes; they are **not** a security boundary if an agent can edit the verifier or lock files.
- `#print axioms` is checked against the current allowlist: `propext`, `Classical.choice`, `Quot.sound`. The token scanner is heuristic, not a Lean parser.
- Shorter tactic source is not necessarily a smaller underlying proof term; automated proof compression has **not yet been implemented**.
- The controller does not enforce a hard model iteration cap or provide full per-call latency/tokens/cost metrics; it relies on agent task instructions for its default 12-attempt budget.
- Timing fields `elapsed_seconds` are measured for agent execution and final Lean compilation. In the current controller, the `started_utc` key in `agent_runs.jsonl` is populated **after** the process returns and must not be treated as the actual start instant until corrected.
- The generator currently imports the full `Mathlib`; targeted imports and warm LSP checks may improve performance but have **not been benchmarked** yet.

## Next priorities

1. Benchmark targeted Mathlib imports and persistent Lean LSP diagnostics against repeated `lake env lean` calls.
2. Keep the final independent kernel verification while avoiding redundant official verification inside the agent loop.
3. Record proof attempts, individual compilation calls, model/tool latency, and total run time in a structured performance report.
4. Evaluate on harder, multi-lemma theorems and negative/underspecified statements to measure reliability and semantic drift.
5. Add verified proof optimization with explicit source and elaborated-proof-term metrics.

This repository retains the original CW-001/002/003 experiment scripts for reproducibility. New experiments use `scripts/leanify.py`.
