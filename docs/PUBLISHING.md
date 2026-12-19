# Leanify Research Studio — public site / LaTeX / Ollama

This is an additive prototype over the installed v0.4.1 recovery dashboard.

## Scope and security

- `docs/index.html` is a **static, read-only** showcase suitable for GitHub Pages. GitHub Pages cannot run Lean, OpenCode, the local command console, or Ollama.
- `python3 scripts/leanify_ui.py` stays on **http://127.0.0.1:8765/** for the live experiment workflow. Keep it loopback-only; don't port-forward this developer API to the internet.
- The public site displays only the exact theorem records intentionally exported using `--ids`. No experiment data is fetched from the local dashboard by the public page.
- A LaTeX export contains the mathematical wording, a draft notation display for *recognized* theorem shapes, and the **actual formal Lean proof preserved as verbatim code**. It is not a general, formally proved conversion of Lean tactics into mathematical prose. Review drafts before reuse.
- The bundled public THM007 is an **illustrative record** from a previously reported verified experiment. Regenerate selected public records from your local project before publication.

## Test the local dashboard

1. Stop the previous dashboard, then run `python3 scripts/leanify_ui.py`.
2. Open `http://127.0.0.1:8765/` and select THM009 or THM010.
3. Click **LaTeX export** to copy the draft math, copy an editable `.tex` document, or download it.
4. Click **Find Ollama** next to Agent Model. It checks `/api/version`, `/api/tags` at `127.0.0.1:11434`, and `opencode models`.
5. Select an installed model **only if OpenCode lists it**; otherwise run `ollama launch opencode --config`, verify using `opencode models | grep ollama`, and scan again.
6. Continue/statement commands use the selected OpenCode model ID, e.g. `ollama/qwen3.5:9b`. Formal theorem generation still uses OpenCode and Lean LSP. The separate **Draft mathematical explanation** control calls a local Ollama model directly through a constrained CLI; it never changes or verifies Lean proofs.

## Publish to GitHub Pages

Run `python3 scripts/leanify_publish.py --ids THM007 THM009 THM010` to generate the explicitly chosen public snapshot. This validates the current frozen sources and their verification reports and refuses incomplete, changed, or unverified experiments. **The generated JSON and all formal statements/proofs are PUBLIC after pushing**; review `git diff -- docs/data/experiments.json` carefully.

Run a local static preview:

```bash
python3 -m http.server 8001 --directory docs
# Visit http://127.0.0.1:8001/
```

Commit the code and `docs/` on your development branch and push:

```bash
git add scripts/leanify_ui.py scripts/leanify_publish.py web/leanify docs tests/test_leanify_portal.py
# Inspect all staged changes before committing
git diff --cached --stat
git commit -m 'Add Pages proof gallery, LaTeX export and Ollama model picker'
git push -u origin dev/v0.4.2-web
```

In your repository, visit **Settings → Pages → Build and deployment → Deploy from a branch**, select branch `dev/v0.4.2-web` and folder `/docs`, and save. Your site would be at `https://pqb0.github.io/Leanify/` once GitHub Pages has built it. You can later merge the tested branch to `main` and change the Pages source to `main /docs`.

The GitHub connector currently has read-only permission, so this patch does not push to your repository or activate GitHub Pages for you.

## Limits / next steps

- A public *live* dashboard would require a separately authenticated, HTTPS-hosted compute backend with resource isolation and access controls; do not expose the local dashboard or Ollama's unauthenticated API.
- Automatic human-readable proof translation from arbitrary Lean code is a research problem. The current export keeps the correct, kernel-checked Lean code intact and marks all mathematical typesetting as a draft.
- The external MathJax CDN enhances equation preview; if offline, raw LaTeX remains available and all copy/download actions still work.

## Readable mathematics and testing

The dashboard now displays a symbolic rendering of the **generated Lean statement** in the Overview, LaTeX export, and Human approval dialog. The public static site renders the same theorem-derived mathematical representation and a conservative, unverified proof outline. The optional local Ollama explanation is intentionally **not** published in `docs/data/experiments.json`. See `docs/READABLE_MATH_v0.4.2.md`.

Before publishing, check the selected verified theorem export with `--dry-run`, then open a local preview and inspect the browser console for JavaScript or MathJax errors. The `docs/data/experiments.json` file is shipped as `[]` so that no demonstration or private experiment is published implicitly.
