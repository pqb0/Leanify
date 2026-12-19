# Leanify v0.4 dashboard hotfix — experiment creation

## Root cause

The previous dashboard wrote its `ui_runs` terminal transcript at
`problems/THMxxx/ui_runs/` **before** invoking `leanify.py new/run`. This created
`problems/THMxxx/` prematurely, triggering Leanify's correct refusal to
initialize an already-existing experiment.

## Changes

- During `new` or `run`, store the terminal transcript under
  `.leanify_ui_pending/THMxxx/`, *outside* the experiment directory.
- After `leanify.py` successfully creates an experiment manifest, move the
  transcript into `problems/THMxxx/ui_runs/`. When initialization fails, retain
  the transcript in pending storage for investigation.
- If a prior failed dashboard attempt left a directory containing **only**
  `ui_runs/job_*.log`, and no manifest or generated Lean file, automatically
  archive the whole directory under `.leanify_ui_orphans/` on the next attempt
  to create that ID. This preserves existing logs and permits reusing THM008 or
  THM009. Never archive a legitimate experiment or a directory with other data.
- Adds four regression tests: `new` and `run` job initialization, safe orphan
  archival, and protection of non-orphan data.

## Install

Stop the running local dashboard (Ctrl+C), then:

```sh
cd ~/Downloads/lean-autoformalization-mvp
unzip -o ~/Downloads/Leanify_v0.4_dashboard_creation_hotfix.zip
python3 -m unittest discover -s tests -v
python3 scripts/leanify_ui.py
```

The ZIP contains only `scripts/leanify_ui.py`, `tests/test_leanify_ui.py`, and
this documentation. It does not modify `scripts/leanify.py` or any theorem,
locks, or metrics.

## Retry THM009

Click **New theorem**, enter ID `THM009` and the desired mathematical statement,
then choose **Create & run Stage A**. If THM009 is merely a leftover directory
from the old logging bug, it is archived automatically. If it contains a real
manifest, generated Lean file or other user data, the UI refuses to overwrite
it. In that case, open the existing experiment and run Stage A or inspect the
files manually.

**Limits:** Python regression tests use mocked external tools; no live
OpenCode or Mathlib session was available in the build environment. The CLI's
existing semantic approval and proof integrity checks remain authoritative.
