# Leanify v0.4.1 — Failure recovery, attempt provenance, and timing

Status: **development preview**, to be evaluated on a real Lean 4/Mathlib toolchain and OpenCode. No changes are made to approved theorem statements, locks, or existing experiment logs by installing the patch.

## Why

THM010's first proof invocation generated `exact hf.continuous`, then OpenCode exited 1 due to a free-usage limit. The proof compiled when checked manually. The v0.4 metrics displayed only the **third** proof-agent invocation (0.35 s), hiding the first invocation (22.70 s) and the second (0.34 s). A complete experimental record must retain all attempts and independently check a proof after the agent exits unsuccessfully.

## New behavior

- After **any proof-stage agent exit**, whether zero or nonzero, Leanify invokes the same independent `verify` gate **provided a semantic-approval lock exists**. Passing means a Lean exit code of zero, exact frozen-statement/import integrity, no prohibited tokens, and an allowed `#print axioms` result. An agent exit 1 with a successful proof check yields CLI success, but the log still records `agent_exit_code: 1` and an explicit recovered outcome. This does not waive formal validity requirements. Failed Stage A agents are not automatically elaborated.
- Failed, incomplete, or invalid proofs remain `approved_for_proof`; a changed frozen statement/import is flagged `source_changed_since_verification`. Retry proof generation with a different OpenCode model, or manually run `verify` to check a saved proof. There is **no automatic replacement of the original file from snapshots**.
- Every **new agent invocation** saves exact before/after Lean snapshots under `problems/ID/attempt_snapshots/`, hashes both sources and their proof regions, and records whether protected material was edited. Snapshots are evidence and may contain broken or untrusted Lean code; they are not automatically executed or restored.
- Append-only `problems/ID/verification_runs.jsonl` records each new independent `verify` invocation, its origin (`manual` or `post_agent_exit`), source/proof hashes, result, elapsed time, and linked agent log. `verification.json` remains the latest report.
- New `stage_runs.jsonl` schema 2 adds `outcome`, linked agent log and before/after hashes, and check exit status. New `agent_runs.jsonl` schema 3 adds model, before/after snapshots, source and proof hashes, and mutation flags.
- `metrics ID` keeps older `agent_phases`, `stage_wall_times`, and `legacy_snapshot_sum_seconds` keys for compatibility. New `agent_attempts`, `stage_attempts`, `verification_attempts`, `agent_attempt_totals`, `cumulative_stage_wall_seconds`, `cumulative_agent_seconds`, `manual_verification_seconds`, `total_recorded_active_seconds`, and `verified_after_agent_failure_count` describe the full observable history.
- The dashboard shows cumulative metrics, attempts, independent verification history, failure/recovery status, snapshots and hashes, plus controls to retry or verify a saved proof. Approval remains gated by independent review.

### Precise outcome names

- `verified_after_agent_success`: agent exited 0, independent check passed.
- `verified_after_agent_failure`: agent exited nonzero, **changed the proof**, and independent check passed.
- `verified_existing_proof_after_agent_failure`: agent exited nonzero, did **not** change the proof, but the current proof independently passed.
- `verified_existing_proof_without_agent`: no new agent event was recorded (e.g. executable unavailable), and the current proof passed.
- `agent_failed_proof_not_verified`: agent failed, independent check rejected saved proof.
- `proof_not_verified`: agent exited successfully, independent check rejected proof.

A successful check is **not** interpreted as an agent success or as proof that the agent originally wrote the complete mathematical proof. Source hashes and actual log contents remain necessary for provenance analysis.

### Historical metrics caveat

Old v0.3/v0.4 runs do not include before/after source hashes, snapshot paths, or individual standalone verification events. They cannot be retroactively reconstructed. `cumulative_stage_wall_seconds` can sum their existing stage events; `legacy_unattributed_proof_check_seconds` may expose the last standalone report but is deliberately **excluded** from the new `total_recorded_active_seconds` because its provenance was not recorded.

For example, the historical THM010 events supplied by the user total 123.27 + 22.70 + 0.34 + 0.35 = **146.66 s** across stage invocations. The independent standalone verification later measured **11.57 s**, giving **158.23 s** of separately documented work. The v0.4.1 dashboard cannot count that historical check as a *new-style verification history event* unless it is run again.

## Save the working v0.4 code and create a dev branch

Execute in your existing local repository BEFORE installing the ZIP. Review staged changes carefully so experiments and logs do not get committed accidentally.

```bash
cd ~/Downloads/lean-autoformalization-mvp
git switch perf/v0.4.0
git status --short
git add scripts/leanify.py scripts/leanify_ui.py web/leanify tests docs
git diff --cached --stat
git diff --cached --check
git commit -m "Checkpoint working v0.4 pipeline and dashboard"
git branch snapshot/v0.4-before-recovery
git switch -c dev/v0.4.1-recovery
```

If the checkpoint is already committed, skip the `git add`/`git commit` and create the new branch from that commit. If git reports unrelated local modifications, review them rather than force switching. Do **not** use `git add -A` in this repository unless you have reviewed experiment outputs.

Then install the ZIP:

```bash
# Stop the dashboard server first (Ctrl+C).
unzip -o ~/Downloads/Leanify_v0.4.1_recovery_patch.zip
python3 -m unittest discover -s tests -v
python3 -m py_compile scripts/leanify.py scripts/leanify_ui.py
python3 scripts/leanify_ui.py
```

Test in your actual Lean environment (no cloud model credits needed):

```bash
python3 scripts/leanify.py status THM010
python3 scripts/leanify.py metrics THM010
python3 scripts/leanify.py verify THM010
python3 scripts/leanify.py metrics THM010
```

New standalone `verify` calls will be appended to `verification_runs.jsonl`. They do **not** alter the frozen theorem, but they refresh the latest verification report. For the autonomous failure-recovery path, run a **new** approved, intentionally simple test theorem with a mock/failing model **only after** its proof is already valid, or wait until a real provider outage occurs. Do not intentionally introduce `sorry` into a locked proof just to test the recovery workflow on valuable work.

## Validation and limits

- Python controller/dashboard regression tests were run with mocked Lean/OpenCode in a container. These tests do **not** establish performance improvements or new mathematical proof results. Run a live integration test on the Mac before declaring v0.4.1 stable.
- The UI runs on localhost only, with a per-server session token; it is not a hardened service for remote/public access.
- The dashboard does not support arbitrary shell commands or automatic rollback. If restoring partial proofs manually, preserve the original lock and statement/import regions and verify again.
- A successful kernel check certifies the formal theorem, not automatically the intended correspondence with the informal claim. Independent semantic review remains mandatory.
- New runs record wall times with `time.monotonic`; agent time includes internal Lean LSP interactions. Human review and idle time are excluded.
