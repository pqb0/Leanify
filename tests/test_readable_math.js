'use strict';
const fs=require('fs'),vm=require('vm'),assert=require('node:assert/strict');
const file=__dirname+'/../web/leanify/latex.js';
const ctx={};vm.runInNewContext(fs.readFileSync(file,'utf8'),ctx);
const L=ctx.LeanifyLatex;
function entry(text,proof='sorry',status='awaiting_semantic_review'){
return {problem:'TEST',spec:'Original informal theorem.',status:{stage:status},
verification:status==='kernel_verified'?{status:'kernel_verified_semantic_audit_recorded'}:{},
lean:'-- LEANIFY_STATEMENT_BEGIN\n'+text+'\n-- LEANIFY_STATEMENT_END\n-- LEANIFY_PROOF_BEGIN\n'+proof+'\n-- LEANIFY_PROOF_END'};
}
const examples=[
  `theorem thm007 (α : Type*) (A B C : Set α) : A ∩ (B ∪ C) = (A ∩ B) ∪ (A ∩ C) := by`,
  `theorem thm010 {𝕜 E F : Type*} (f : E → F) (hf : Differentiable 𝕜 f) : Continuous f := by`,
  `theorem thm011 (N : ℕ) [NeZero N] (A : Matrix (Fin N) (Fin N) ℂ) (hA : A.IsHermitian) : ∀ (x : EuclideanSpace ℂ (Fin N)), (Finset.univ.inf' Finset.univ_nonempty hA.eigenvalues) * ‖x‖ ^ 2 ≤ (dotProduct (star (x : Fin N → ℂ)) (A.mulVec (x : Fin N → ℂ))).re ∧ (dotProduct (star (x : Fin N → ℂ)) (A.mulVec (x : Fin N → ℂ))).re ≤ (Finset.univ.sup' Finset.univ_nonempty hA.eigenvalues) * ‖x‖ ^ 2 := by`,
  `theorem fresh_generic (n : ℕ) (f : Fin n → ℝ) (h : ∀ i, f i ≥ 0) : ∑ i, f i ≥ 0 := by`,
  `theorem boolean_comp (P Q : Prop) : (P → Q) ↔ (¬ Q → ¬ P) := by`
];
for(const [index,text] of examples.entries()){
  const o=L.result(entry(text));
  assert.ok(o.formula.length>12,`no formula ${index}`);
  assert.ok(o.tex.includes('Mathematical statement (derived from Lean syntax)'));
  assert.ok(o.tex.includes('Readable proof outline'));
  assert.equal(o.verified,false);
  assert.equal(o.formulaKind,'syntax-derived');
}
const r=L.result(entry(examples[2]));
assert.ok(r.formula.includes('\\lambda_{\\min}'));
assert.ok(r.formula.includes('\\lambda_{\\max}'));
assert.ok(r.formula.includes('\\operatorname{Hermitian}(A)'));
assert.ok(r.formula.includes('\\operatorname{Re}(x^{*}Ax)'));
assert.ok(!r.formula.includes('lambda\\_min'));
const verified=L.result(entry(examples[0],'exact Set.inter_union_distrib_left A B C','kernel_verified'));
assert.equal(verified.verified,true);
assert.ok(verified.proofSteps.length>0);
assert.ok(verified.tex.includes('Exact formal Lean proof'));
const draft=entry(examples[0],'exact Set.inter_union_distrib_left A B C','kernel_verified');
draft.explanation={statement_latex:'A\\cap(B\\cup C)=(A\\cap B)\\cup(A\\cap C)',
  proof_steps:[{text:'Distributivity follows by elementwise membership.',math:'A\\cap(B\\cup C)=(A\\cap B)\\cup(A\\cap C)'}]};
const enriched=L.result(draft);
assert.equal(enriched.formulaKind,'local-model-unreviewed-draft');
assert.equal(enriched.proofSteps[0].text,draft.explanation.proof_steps[0].text);
assert.ok(!L.escapeTex('back\\x_{a}').includes('\\textbackslash\\{'));
console.log('All generic LaTeX renderer tests passed');
// Regression: THM009's long induction helper and MathJax-unsupported syntax
// must not generate a huge broken mathematical display or widen the page.
const tripleStatement=`theorem thm009 (n : ℕ) (F : Finset (Finset (Fin (3*n+2))))
  (hthree : ∀ A ∈ F, A.card = 3)
  (hdisj : ∀ A ∈ F, ∀ B ∈ F, A ≠ B → Disjoint A B) : F.card ≤ n := by`;
const tripleProof=`  classical
  intro G _ hthreeG hdisjG
  have hUexists : ∀ G : Finset (Finset (Fin (3*n+2))), (∀ A ∈ G, A.card = 3) →
      (∀ A ∈ G, ∀ B ∈ G, A ≠ B → Disjoint A B) →
      ∃ U : Finset (Fin (3*n+2)), U.card = G.card * 3 ∧ ∀ A ∈ G, A ⊆ U := by
    induction G using Finset.induction_on with
    | empty => simp
    | @insert A G ha ih =>
      have hAB : A ≠ B := by exact h
      have hUle : U.card ≤ 3 * n + 2 := by omega
      have hcard : (U.image Fin.val).card = U.card := by
        simpa [Finset.card_image_iff] using Fin.val_injective
      exact ih
  constructor
  omega`;
const overflowCase=L.result(entry(tripleStatement,tripleProof,'kernel_verified'));
assert.ok(overflowCase.formulaParts.length>=4,'statement broken into digestible parts');
assert.ok(overflowCase.proofSteps.some(x=>x.text.includes('hUexists')&&!x.math),'complex helper is text, not garbage math');
assert.ok(overflowCase.proofSteps.some(x=>x.math?.includes('\\lvert U \\rvert')),'short valid helper displayed mathematically');
assert.ok(!overflowCase.proofSteps.some(x=>x.math&&/\\coloneqq|\\operatorname\{U\\.image\}/.test(x.math)),'Lean tactics not mis-rendered');
assert.ok(!overflowCase.tex.includes('\\coloneqq'),'no MathJax-unsupported colon equals');
console.log('THM009 long-proof and container regression passed');
