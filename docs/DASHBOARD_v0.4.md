# Leanify v0.4 — Local research dashboard (preview)

This dashboard wraps the existing Python CLI, which remains the **only authority** for theorem initialization, Lean elaboration, semantic approval, proof generation, frozen-source integrity, and kernel verification. The dashboard does **not** replace or change `scripts/leanify.py`.

## Install (on the existing `perf/v0.4.0` branch)

1. Back up or commit your current changes; the overlay adds files but should not replace the controller or experiments.
2. Extract `Leanify_v0.4_dashboard_preview.zip` at the root of `~/Downloads/lean-autoformalization-mvp`:

   ```sh
   cd ~/Downloads/lean-autoformalization-mvp
   unzip -l ~/Downloads/Leanify_v0.4_dashboard_preview.zip
   unzip -o ~/Downloads/Leanify_v0.4_dashboard_preview.zip
   python3 -m unittest discover -s tests -v
   python3 scripts/leanify_ui.py
   ```

3. The server opens the dashboard in your default web browser at **http://127.0.0.1:8765/**. Stop the server with **Ctrl+C** in the terminal where it is running. To avoid automatically opening a browser, use `--no-browser`; to change ports, `--port 9876`.

Only Python's standard library and a modern browser are required for the dashboard itself. Lean + Mathlib and OpenCode are still needed for the underlying live formalization and proof commands.

## Available functionality

- **Experiment explorer**: all `problems/THM...` / `CW...` experiments in the existing repository, with effective status and verified-proof counters.
- **Workflow controls**: initialize or run a new experiment; restart statement phase for an unlocked experiment; check statement elaboration; review and approve; continue the proof agent; independently verify; benchmark imports.
- **Human semantic review**: dialog presents the original source and exact Lean file; requires explicit checked acknowledgement plus typing `APPROVE THMxxx`. Its hashes are checked before invoking the **actual** CLI `approve` subcommand in a pseudo-terminal. The CLI writes the existing lock and enforces integrity. The dashboard never writes the lock itself.
- **Live agent logs**: reads `problems/<ID>/agent_runs/*.log` while OpenCode is running, refreshing roughly every second. Controller console output is saved separately to `problems/<ID>/ui_runs/*.log`.
- **Command console**: interactive terminal-style UI for recognized Leanify commands (`new`, `run`, `statement`, `statement-check`, `continue`, `verify`, `status`, `metrics`, `bench-imports`), **not an unrestricted macOS terminal**. No shell interpolation, no `rm`, no `git`, no arbitrary programs. Use the real macOS/VS Code terminal for operating-system commands.
- **Timing and performance view**: renders Stage A and B agent/check durations, their authoritative stage wall times, latest import benchmark median times/speedup, and the underlying raw JSON report.
- **Safe managed run**: only one controller task runs at a time, to avoid concurrent OpenCode / Lean runs from the dashboard. A Stop button sends SIGTERM to the managed process group (may leave an unfinished attempt; no verification claims are made for cancelled work).
- **Model selection**: enter a valid configured OpenCode model ID, e.g. `opencode/deepseek-v4.1-flash-free` or `ollama/qwen3.5:9b` if properly configured in OpenCode. The dashboard does not download or configure providers.

## Example workflow: new harder theorem

Use **New theorem**, specify the informal claim and model, then **Create & run Stage A**. When it finishes, open **Source files** and confirm the Lean statement and imports faithfully preserve the original claim. Use **Review & approve** (never approve a theorem solely because it elaborates). After freezing, click **Continue proof**. Watch live OpenCode output under **Agent logs**, and the controller's checks under **Command console**. Read the **Metrics** tab once it finishes. To compare imports, click **Benchmark imports**, select the proposed modules, and choose 3–5 repetitions. Existing verified THM007 will appear automatically once the dashboard starts in your current project.

## What the timing figures mean

**Stage A** = OpenCode statement agent time + the controller's last statement elaboration check. **Stage B** = OpenCode proof agent time + the controller's last proof verification check. The dashboard uses `stage_runs.jsonl` for **authoritative Stage A and B measured wall times**. The human semantic-review interval is **not included**. OpenCode's internal LSP/Lean calls, if any, remain within **agent time**, not the final check. For pre-v0.4 experiments, `legacy_snapshot_sum_seconds` is an approximate combination of the latest reports, not a reliable actual end-to-end wall time. The dashboard intentionally does not substitute that snapshot for the newer stage wall-time metric.

Import benchmarking tests temporary files. It may report lower or higher times on different runs due to cache/memory effects; neither proof-term compression nor full-pipeline speedup should be inferred from import compiler numbers alone.

## Security and limitations

- Dashboard binds **only to `127.0.0.1`**, checks Host/Origin, and requires a random per-launch session token for every state-changing POST. It is intended for **one trusted local user** and should never be exposed by port forwarding or reverse proxies. It is not a multi-user hardened web application.
- It **does not** provide arbitrary shell access or run foreign executables from its console. Managed tasks execute the whitelisted controller with argument arrays (`shell=False`).
- The UI is a supervisor; quitting the server while a task is running is **not** a guaranteed safe cancellation. Let the task complete, or use the Stop button and inspect the log.
- Refreshes the list every five seconds, agent/command logs every second. The in-memory active job history is reset when the dashboard server restarts; agent and CLI log files remain on disk.
- Local Python unit tests cover the dashboard's API, command restrictions, snapshot approval, and actual pseudo-terminal CLI approval with mocked Lean state. Browser rendering was checked with mock data. The actual macOS Lean/OpenCode pipeline still requires a live test in the user's environment.
- A model must already be configured in OpenCode. The dashboard cannot reset a provider's free quota.

## Files added by the patch

```text
scripts/leanify_ui.py
web/leanify/index.html
web/leanify/app.js
web/leanify/style.css
tests/test_leanify_ui.py
docs/DASHBOARD_v0.4.md
```

No existing Lean source, manifest, lock, verification report, core controller, or OpenCode configuration is included or replaced.
