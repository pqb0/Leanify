# First run of the existing Lean MVP

1. Extract the previous `lean-autoformalization-mvp.zip` archive (do not use the planning kit in place of that project).
2. Put `ROADMAP.md` under the MVP's `docs/` directory and copy `AGENTS.md` into its project root.
3. Install Lean using the official [elan instructions](https://github.com/leanprover/elan). Make sure `lake --version` and `lean --version` work.
4. From the MVP project root:

```bash
lake exe cache get
python3 -m unittest discover -s tests -v
lake build
python3 scripts/pipeline.py verify
```

If `lake exe cache get` fails because the Mathlib dependency is not fetched, run `lake update` once and commit the generated `lake-manifest.json` before proceeding. Do not keep updating dependencies during the experiment.

5. Install `uv` using its [official guide](https://docs.astral.sh/uv/getting-started/installation/).
6. For Claude Code, configure the MCP server in the Lean project root:

```bash
claude mcp add lean-lsp -s project uvx lean-lsp-mcp
```

For Codex or other clients, use the MCP configuration documented at https://github.com/oOo0oOo/lean-lsp-mcp . Install `lean4-skills` using the instructions for your chosen coding agent at https://github.com/cameronfreer/lean4-skills .

7. Give the agent the following task:

> Work on CW-001 only. Read AGENTS.md, docs/ROADMAP.md, problems/constant_weight.md and the candidate Lean file. First run `lake build`, inspect diagnostics and confirm whether the candidate compiles. Audit the Lean theorem signature against the mathematical source; freeze it when approved. Repair the proof with LSP goal inspection and Mathlib search, with at most 12 candidate attempts. Do not weaken the theorem, add axioms or accept proof holes. Run `lake build` and `#print axioms`, record the full evidence and final status. Do not start CW-002 until CW-001 is both compiled and audited.

8. Required output files: `reports/verification.json`, full compiler log, exact theorem source, toolchain and Mathlib revision, source-to-Lean audit and `#print axioms` evidence.

9. If it cannot be completed, return the exact unsolved goals, failed attempts and a classification of the blocker.

**Notice:** The initial candidate has not been kernel verified in this chat environment. Do not treat it as proven based on Python tests or plausibility alone.
