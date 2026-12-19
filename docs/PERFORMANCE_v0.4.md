# Leanify v0.4.0 optimization preview (not a release)

This is an experimental patch based on the **exact `scripts/leanify.py` file in the v0.3.0 Git tag**. It changes the orchestration policy and adds measurements; it does **not** replace Lean's independent final verification or remove semantic approval.

## Why optimize?

THM006 baseline on the user's Mac:

| Measurement | Seconds |
|---|---:|
| Stage A OpenCode | 156.30 |
| Stage A final Lean elaboration | 97.58 |
| Stage A wall time (`time -p`) | 253.98 |
| Stage B OpenCode | 482.01 |
| Stage B final Lean verification | 107.03 |
| Stage B wall time (`time -p`) | 589.09 |
| Combined active wall time | **843.07** |

The Stage B agent *also* ran the expensive official verifier twice internally: 92.10 s and 105.77 s. These two checks were included in Stage B's 482.01 s agent time, before the controller's mandatory final 107.03 s verification. An unrelated later manual recheck took 117.77 s and is excluded from the 843.07 s baseline.

## Changes in this preview

1. Generated agent prompts prefer persistent `lean-lsp-mcp` diagnostics for intermediate iterations. **Do not call the official `statement-check` or `verify` inside the agent.** The controller still performs exactly one final stage check after the agent exits. This avoids needless agent-invoked duplicate checks *if the model follows the prompt*.
2. New agent events record `started_utc` **before** invocation and `finished_utc` after it. Old events are still readable; the legacy `started_utc` value was actually recorded after completion and is flagged accordingly.
3. New `stage_runs.jsonl` records complete active Stage A and B wall time (OpenCode invocation plus the controller's final check), so future manual rechecks cannot overwrite our benchmark duration. `metrics` shows these *measured* stage times for new v0.4 runs, and a labeled *legacy snapshot* for older v0.3 runs.
4. `bench-imports` compares the present `import Mathlib` module against a candidate minimal import by compiling **temporary copies** of the exact same theorem. It alternates run order and reports medians, errors and axiom signatures. The frozen source, hash, and lock **are never modified**.

## Installation on a new branch

From the existing Leanify project root, and with an up-to-date clean v0.3.0 working tree:

```sh
git switch -c perf/v0.4.0
unzip -o ~/Downloads/Leanify_v0.4.0_optimization_preview.zip
python3 -m unittest discover -s tests -v
```

Review `git diff` before running OpenCode. The overlay changes `scripts/leanify.py` and adds this document and `tests/test_leanify_performance.py`.

## Capture baseline summary for an existing experiment

```sh
python3 scripts/leanify.py metrics THM006
```

For **THM006**, the directly measured baseline wall time was **843.07 seconds** (253.98 + 589.09). However, a later manual `verify` overwrote the latest proof report with a **117.77-second** check, so the **legacy snapshot** now sums to approximately **853.66 seconds** instead. This mismatch demonstrates why the new `stage_runs.jsonl` is necessary. A legacy snapshot is **not** a reliable end-to-end wall-clock benchmark. The v0.3.0 `started_utc` values were recorded after the agent completed; durations are reliable, timestamps are mislabeled.

## Benchmark alternate imports without modifying the theorem

```sh
python3 scripts/leanify.py bench-imports THM006 \
  --import Mathlib.GroupTheory.SpecificGroups.Cyclic.Subgroup \
  --repeats 2 --lean-timeout 300
```

This makes four Lean compilations in alternating baseline/candidate order. The selected module path is a **candidate** based on where the existing theorem is defined; it may not re-export everything needed by the proof and could fail to elaborate. A failed candidate is a valid experimental outcome: the controller records `not_comparable` rather than a speedup. If it works, inspect the medians and `median_speedup`. Results go to `problems/THM006/benchmarks/`. **Neither variant replaces the officially frozen proof.**

For more modules, repeat the flag:

```sh
python3 scripts/leanify.py bench-imports THM006 \
  --import Mathlib.GroupTheory.SpecificGroups.Cyclic.Subgroup \
  --import Mathlib.Tactic --repeats 2
```

Compile times vary with OS caching, process startup, memory pressure, and background load. Two repetitions are for smoke testing, not statistical certainty; use at least 3–5 paired repetitions for a performance comparison.

## Compare the new agent policy

Use the normal `run`, `approve`, and `continue` commands on a **new** theorem, timing Stage A and B individually with `/usr/bin/time -p`. Do not alter the locked THM006 statement to use a different import.

```sh
/usr/bin/time -p python3 scripts/leanify.py run \
  "Every subgroup of a cyclic group is cyclic." \
  --id THM007 --model opencode/deepseek-v4.1-flash-free
# Independently review AutoformalizationMVP/Generated/THM007.lean
python3 scripts/leanify.py approve THM007
/usr/bin/time -p python3 scripts/leanify.py continue THM007 \
  --model opencode/deepseek-v4.1-flash-free
python3 scripts/leanify.py metrics THM007
# Stage A/B wall-clock durations are also stored in problems/THM007/stage_runs.jsonl
```

This rerun has the same mathematical question but different agent context (THM006 source is available in the repo), so it is an **engineering smoke test, not a controlled model-performance experiment**. To evaluate generalization, use a held-out problem set with comparable difficulty and record attempts, source provenance, model versions and compilation environment.

## Acceptance checks retained

- Stage A elaboration still requires a single `lake env lean` run (with intentional `sorry`).
- Independent human audit and SHA-256 freeze are unchanged.
- The proof agent may edit only the proof region.
- The controller still runs `lake env lean` on the final proof and rejects `sorryAx`, unexpected axioms, forbidden source tokens, and modifications to the frozen theorem.
- The new import benchmarking command is **not** a replacement for the authoritative verifier.

## Limitations / follow-up work

- Agent prompt compliance is voluntary; the code does not sandbox or forbid the model from calling `verify` or `lake build`. For a hard cap, add an agent-execution permission wrapper and structured command logging.
- `metrics` uses recorded per-stage wall times when available (v0.4+). For old v0.3 runs it can only provide a *legacy snapshot sum*, not a reliable measured total. Neither method provides individual LSP/tool timings or CPU profiling.
- The generated Lean source still defaults to `import Mathlib`. We will modify import handling only **after** the isolated import benchmark shows a repeatable advantage and we design a workflow that doesn't invalidate approved statements.
- Do not tag this preview as v0.4.0 until the 36 existing tests and new optimization tests pass on the Mac, a real Lean benchmark is recorded, and the end-to-end pipeline succeeds on a new theorem.
