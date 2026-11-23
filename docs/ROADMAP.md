# Lean 4 Research Autoformalization Pipeline — Roadmap

Version: 0.1 • Date: 2026-11-23 • Status: implementation plan (not a claim of completed formalization)

## 1. Mission and acceptance contract

**Goal:** Transform an informal mathematical source into a semantically faithful Lean 4 theorem statement and a kernel-checked Lean proof, with full evidence and provenance. Scale incrementally to collections of interdependent theorems and research papers.

**Out of scope in v0.1:** Training a prover model, inventing a full interactive theorem proving environment, or claiming new mathematics solely because a Lean proof compiles.

A theorem is **accepted** only if all of the following hold:

1. **Source provenance:** Exact source passage, edition/version, and definitions are recorded.
2. **Statement seal:** An independent audit confirms that the elaborated Lean declaration preserves the original assumptions, quantified variables, domains, and conclusion. The declaration is frozen before proof search.
3. **Kernel seal:** Reproducible Lean compilation succeeds for the frozen statement and complete proof.
4. **Trust seal:** No `sorry`, `admit`, unauthorized `axiom`, unexpected hidden assumptions, or unreviewed axiomatic dependencies; `#print axioms` checked against the project policy.
5. **Reproducibility:** Lean toolchain, Mathlib revision, source and statement hashes, dependency versions, compilation logs and audit records are preserved.

**Do not equate** (a) statement elaboration, (b) Lean proof compilation, and (c) faithfulness to the mathematical source. Store separate statuses.

## 2. Tooling

| Layer | Initial choice | Notes |
|---|---|---|
| User-facing agent | Codex or Claude Code | One lead agent initially; no autonomous swarm |
| Interaction | `oOo0oOo/lean-lsp-mcp` | Diagnostics, goals, local/mathlib theorem search |
| Workflow | `cameronfreer/lean4-skills` | Draft/formalize, prove, review, checkpoint |
| Kernel | Lean 4 + Mathlib | Reuse the versions pinned in the existing MVP |
| Controller | Python | State machine, bounded attempts, reports, replay |
| Continuous integration | GitHub Actions | Fresh environment `lake build` and checks |
| Larger papers (later) | Archon / Archon Horizon | Dependency orchestration when simple loop is insufficient |
| Model fine-tuning (later) | LeanDojo/Pantograph, specialized provers | Only after recording baseline failure traces |

Upstream sources: https://github.com/oOo0oOo/lean-lsp-mcp ; https://github.com/cameronfreer/lean4-skills ; https://github.com/frenzymath/Archon ; https://github.com/scottnarmstrong/LeanAutoformalizationSkills . Pin revisions before implementing integration.

## 3. Pipeline and data model

```
Source intake --> normalized specification --> formal statement candidates
    --> elaboration and independent semantic audit --> FROZEN statement
    --> Mathlib retrieval + lemma dependency graph --> proof attempts
    --> goal-directed diagnostics and bounded repair
    --> kernel build + axiom audit --> second semantic review --> verified registry
```

If the statement is flawed: return to specification, invalidate the previous statement seal, and obtain renewed approval. A proof agent must not silently edit a frozen theorem signature. A genuinely false statement receives a **refuted** or **counterexample found** status, not an ever-increasing search budget.

**Statuses:** `received`, `spec_drafted`, `statement_elaborated`, `statement_audited`, `statement_frozen`, `proof_searching`, `compile_failed`, `axiom_review_pending`, `proof_verified`, `verified_and_audited`, `refuted`, `blocked`.

For each theorem, record:

- `id`, title, source URI/path, page/theorem number, source SHA256;
- natural language statement, definitions, hidden assumptions, examples;
- exact Lean declaration and its SHA256, source-to-symbol mapping, reviewer and audit notes;
- proof file, retrieval hits, dependency IDs, attempts and exact diagnostics;
- Lean and Mathlib revisions, `lake build` exit code and log, `#print axioms` results;
- independent final audit, final status, model/agent/tool versions, optional token/cost information.

## 4. Proposed repository layout

The existing MVP already has `AutoformalizationMVP/`, `problems/`, `scripts/`, `tests/`, `.github/workflows/`, `reports/`. Preserve these initially. Adopt the following as the pipeline matures:

```
lean-autoformalization/
├── lean-toolchain                 # pinned
├── lakefile.lean                  # pinned Mathlib dependency
├── lake-manifest.json            # lockfile, commit to git
├── AGENTS.md                      # immutable-statement and trust policy
├── docs/
│   ├── ROADMAP.md
│   ├── TRUST_POLICY.md
│   └── EVALUATION.md
├── sources/                       # quoted passages, source IDs, license notes
├── cases/
│   └── CW-001/
│       ├── spec.md                # source-preserving math statement
│       ├── mapping.md             # source-to-Lean definitions
│       ├── statement.lean         # locked audited declaration
│       ├── audit.json             # statement and proof seals
│       └── attempts/              # diagnostics / prompts / diffs
├── Autoformalization/             # compilable Lean modules and proofs
├── pipeline/
│   ├── intake.py
│   ├── statement.py
│   ├── retrieval.py
│   ├── prover.py
│   ├── verification.py
│   ├── registry.py
│   └── cli.py
├── tests/                          # mathematical & integration tests
├── reports/                        # machine-readable experiment results
└── .github/workflows/lean.yml
```

Do not create all modules before they are needed: the layout describes responsibilities, not an instruction to write a large framework before the first proof compiles.

## 5. Milestones and exit tests

### M0 — Reproduce existing MVP

- [ ] Extract `lean-autoformalization-mvp.zip`; check the README and pinned toolchain.
- [ ] Verify `elan`, `lake`, `lean`, Mathlib cache, LSP adapter, skill integration.
- [ ] Run `python3 -m unittest discover -s tests -v`.
- [ ] Run `lake build` and `python3 scripts/pipeline.py verify`.
- [ ] Save the full diagnostics and exact environment versions.
- [ ] Confirm CI on a clean runner.

**Exit:** Lean successfully runs locally and in CI; initial candidate's *actual* compilation status is recorded. The original source has not been claimed to compile without evidence.

### M1 — First fully verified mathematical result

- [ ] Independently audit the constant-weight codebook statement and all definitions.
- [ ] Make explicit whether an empty/singleton codebook produces vacuous conditions; this is acceptable only if mathematically intended.
- [ ] Freeze the audited statement and preserve its hash.
- [ ] Repair the candidate Lean proof using `lean-lsp-mcp` and Mathlib retrieval.
- [ ] Inspect all `#print axioms` outputs and the final `lake build` result.
- [ ] Re-review exact source-to-Lean equivalence after completion.

**Exit:** `CW-001` obtains both statement and proof seals without trust violations.

### M2 — Bounded agentic repair (without training)

- [ ] Implement `propose -> inspect diagnostics -> repair -> verify` with configurable max attempts (default 12).
- [ ] Route compilation errors into typed categories: parse/elaboration, missing premise, unknown declaration, unsolved goals, timeout, resource limit, forbidden axiom, semantic mismatch.
- [ ] Record each candidate diff and compile log. Restore last successful checkpoint when a repair regresses.
- [ ] Test on at least three intentionally broken proofs; maintain fixed theorem statements.
- [ ] Distinguish `blocked` from `refuted` and from `verified`.

**Exit:** Repeatable automatic proof repair, structured failure reports and successful replay of test cases.

### M3 — Automatic statement formalization

- [ ] Ingest Markdown/LaTeX claims and definitions; extract theorem-level text, hypotheses and dependencies.
- [ ] Map terminology to existing Mathlib definitions where possible, recording exact declarations.
- [ ] Produce 2-3 candidate Lean statements with explicit source-to-symbol mapping.
- [ ] Run an independent specification audit, finite examples and counterexample searches; flag assumptions that cannot be inferred from the source.
- [ ] Obtain statement approval/freeze; only then perform proof search.
- [ ] Test with true and deliberately false/underspecified claims to detect semantic drift.

**Exit:** An unseen informal theorem becomes a faithful statement with an audited proof, while test cases with broken semantics are rejected.

### M4 — Research paper workflow

- [ ] Begin with one source containing approximately 3-6 dependent results, not an entire book.
- [ ] Extract a dependency DAG, including external citations and hypotheses.
- [ ] Assign a verified or unresolved status to every node; never silently assume a missing result.
- [ ] Prove prerequisites before higher-level results; isolate independent workers and merge only checked results.
- [ ] Maintain navigable provenance from Lean declarations back to the exact passage.

**Exit:** A short research source has a fully traceable and compiled theorem graph, with explicit unresolved nodes if complete formalization is impossible.

### M5 — Evaluation and selective model research

- [ ] Establish an agent-only baseline, same agent/model, same budget and test set.
- [ ] Add external statement benchmarks such as AutoformBench, respecting benchmark licensing and no-training constraints.
- [ ] Measure statement audit accuracy, rate of accepted proofs, false-acceptance rate, proof attempts, compile errors, time and token cost.
- [ ] Evaluate optional Pantograph/LeanDojo or open-weight specialized provers against the baseline.
- [ ] Consider RL or fine-tuning only when reproducible failures show that proof generation, rather than semantic interpretation or retrieval, is the bottleneck.

**Exit:** A reproducible empirical report identifies the effect of each added component.

## 6. First two pilot tasks

### CW-001: constant-weight codebook overlap/distance equivalence

Source: `problems/constant_weight.md` from prior MVP.

For constant-weight `k` subsets of a finite universe and threshold `B ≤ k`, the pairwise overlap bound `≤ B` is equivalent to pairwise Hamming distance bound `≥ 2*(k-B)` for distinct codewords.

**Checks:** semantic fidelity; Hamming cardinality identity; `omega` goals; empty/singleton codebooks; no secret strengthening or weakening of assumptions; kernel/axiom audit.

**Current status:** candidate proof exists; previously **not** checked by a locally installed Lean kernel. Must actually compile before marking verified.

### CW-002: Fano-plane packing upper bound

Statement: for a family of distinct triples on seven points, if every two distinct triples intersect in at most one point, the family has cardinality at most seven. Proof idea: each triple contains three distinct pairs, each pair is used at most once, and there are `21` pairs total. For sharpness, seven cyclic translates of `{0,1,3}` modulo seven exhibit equality.

**Checks:** distinguish upper bound from existence/equality claim; formalize pair incidence and injective counting; avoid assuming the seven-element universe automatically implies nonempty codebook; use an independent finite enumeration as a sanity check.

**Originality caution:** do not assert the theorem has never been formalized; search Mathlib and relevant Lean repositories first and report evidence, not guesses.

## 7. Verification and trust policy

- Compile a single target with `lake env lean <file>` for fast diagnostics; use `lake build` as the integration gate.
- Audit *elaborated* declarations and their dependencies, not just source text.
- Run `#print axioms <theorem>`; reject `sorryAx` and every non-whitelisted assumption. Common foundational axioms must be documented, not silently accepted.
- Ban new `axiom` declarations and hole tactics in generated solutions. Keyword scanning is an extra preliminary guard; it is not a proof of trustworthiness.
- Never alter a frozen statement inside a proof-repair cycle; begin a new statement-audit version if revision is genuinely required.
- Use independent statement review (different agent/session/person from proof author); a human review is preferable for research-level results.
- Preserve compile diagnostics and relevant hashes; do not report “Lean verified” when `lake` did not run.
- Use sandboxed tool execution and review third-party install scripts before executing; protect credentials and unrelated files.

## 8. Controller algorithm (design)

```
for theorem in dependency_order(project):
    spec = parse_source(theorem.source)
    statement_candidates = draft_statements(spec, retrieval=Mathlib)
    statement = independent_semantic_audit(statement_candidates, spec)
    if statement is not approved: report NEEDS_CLARIFICATION; continue
    freeze(statement, checksum)

    for attempt in range(MAX_ATTEMPTS):
        proof_candidate = prover.propose(statement, prior_feedback)
        diagnostics = lean_lsp.check(proof_candidate)
        record(attempt, proof_candidate, diagnostics)
        if diagnostics.success:
            if check_frozen_signature() and full_lake_build() and check_axioms():
                if independent_final_semantic_audit():
                    register_verified(theorem)
                    break
        prior_feedback = classify(diagnostics)
    else:
        register_blocked(theorem, last_diagnostics)
```

Subtlety: `diagnostics.success` is only a preliminary condition. The explicit final kernel, axiom, frozen-header, and semantic checks are required for acceptance.

## 9. Initial CLI contract (target API, not all implemented yet)

```
python3 -m pipeline.cli doctor
python3 -m pipeline.cli formalize cases/CW-001/spec.md
python3 -m pipeline.cli prove CW-001 --max-attempts 12
python3 -m pipeline.cli verify CW-001
python3 -m pipeline.cli report --format json
```

Until these commands are implemented, use the actual existing MVP commands in `FIRST_RUN.md`. Do not advertise this proposed CLI as already available.

## 10. Evaluation protocol

Track at least:

- **S:** semantic-statement acceptance rate under independent audit;
- **P:** proof verification success rate **conditional on frozen, approved statements**;
- **E:** end-to-end accepted theorem rate (`statement + kernel + axioms + final audit`);
- **F:** false-acceptance count on deliberately invalid or changed statements (target: zero in test suite);
- **C:** attempts, wall-clock runtime, tool invocations, token/API cost;
- **R:** reproducibility of clean CI build and availability of provenance.

Keep failure taxonomy distinct: missing mathematics, unsupported library feature, wrong translation, wrong theorem, inference timeout, and environment error are not interchangeable.

## 11. Immediate action order

1. **Compile the existing candidate** instead of writing additional infrastructure.
2. Fix any Lean errors and seal CW-001.
3. Integrate the skill/LSP tools into the coding agent.
4. Build the small repair loop and its tests.
5. Prove CW-002 (Fano packing bound) to validate actual theorem development.
6. Only then begin automatic statement generation from new mathematical sources.

This order keeps the system small, auditable and useful at every milestone.
