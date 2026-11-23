# Lean 4 proof generation task CW-001

Given the mathematical specification below, write or repair a complete Lean 4
formalization in `AutoformalizationMVP/ConstantWeight.lean` using Mathlib pinned
at v4.36.0. Do not change the mathematical statement to make it easier.

Requirements:
1. Explicitly preserve the quantifiers, constant-weight assumption, and distinctness.
2. Use existing Mathlib lemmas; do not insert `sorry`, `admit`, or new axioms.
3. Run `lake env lean AutoformalizationMVP/ConstantWeight.lean`.
4. Report exact compiler errors and resolve them without weakening the theorem.
5. Check `#print axioms` outputs for `sorryAx` and unexpected dependencies.
6. Supply a human proof sketch to audit semantic faithfulness.
7. If the proof remains incomplete, say so and return diagnostics rather than claiming verification.

## Specification

# Problem CW-001: constant-weight codebook overlap versus Hamming distance

## Status
- Mathematical proof: established by elementary counting.
- Independent finite-instance audit: executable in `tests/test_constant_weight.py`.
- Lean code: candidate supplied in `AutoformalizationMVP/ConstantWeight.lean`.
- Kernel certification: NOT YET PERFORMED in the authoring environment.
- Novelty: project-specific theorem formulation; NOT a claim of original research or of exhaustive absence from every Lean library.

## Definitions
Fix an arbitrary type α with decidable equality. Represent a binary word by its finite support `a : Finset α`.

- `overlap(a,b) = |a ∩ b|`.
- `hamming(a,b) = |a \\ b| + |b \\ a|`.
- `C : Finset (Finset α)` is a codebook, with duplicate words discarded by set semantics.
- Constant-weight condition: `∀ a ∈ C, |a| = k`.
- `MaxOverlapAtMost(C,B)`: for all DISTINCT a,b in C, `overlap(a,b) ≤ B`.
- `MinHammingAtLeast(C,d)`: for all DISTINCT a,b in C, `hamming(a,b) ≥ d`.

## Target theorem
For naturals k, B with B ≤ k and a constant-weight codebook C:

`MaxOverlapAtMost(C,B) ↔ MinHammingAtLeast(C,2*(k-B))`.

## Mathematical proof
Because `a \\ b` and `a ∩ b` partition `a`, if |a|=k then
`|a \\ b| + |a ∩ b| = k`.
The same is true swapping a,b. Adding:
`hamming(a,b) + 2*overlap(a,b) = 2*k`.
Consequently `overlap(a,b) ≤ B` if and only if
`hamming(a,b) ≥ 2*(k-B)` when B≤k. Universally quantify over distinct pairs.

## Semantic failure cases to test
- Empty or singleton codebooks: both constraints are vacuous, as intended.
- `B=0`: supports must be disjoint; min Hamming distance is `2k`.
- `B=k`: overlap bound is automatic; distance lower bound is zero.
- Nonconstant weight: the pair identity fails in general; do not remove this hypothesis.
- Duplicate codewords: Finset discards them, and distinctness excludes self-pairs.

## Possible next theorem: Fano packing optimality
Any codebook of 3-subsets of `Fin 7` with overlaps ≤1 has at most 7 words.
Counting: each word contains 3 unordered coordinate pairs; no coordinate
pair can occur in two words, so `3*|C|≤choose(7,2)=21`.
The 7 cyclic translates of `{0,1,3}` modulo 7 realize equality.
This is an established combinatorial fact, not a new mathematical discovery;
it is an intentionally more ambitious *formalization* target for the next stage.


## Current candidate Lean code

```lean
import Mathlib

/-!
# Constant-weight codebook overlap and distance equivalence

Candidate autoformalization, version 0.1.

`overlap a b` is the number of shared active positions.
`hamming a b` is the number of positions active in exactly one pattern.
A finite `Finset` codebook contains no duplicate patterns.

The kernel-verification status must be determined by running `lake build`.
This source was not compiled in the environment where it was first drafted.
-/

namespace ConstantWeightCodebook

variable {α : Type*} [DecidableEq α]

/-- The number of active positions shared by two binary patterns. -/
def overlap (a b : Finset α) : ℕ := (a ∩ b).card

/-- Hamming distance between binary patterns represented by their supports. -/
def hamming (a b : Finset α) : ℕ :=
  (a \ b).card + (b \ a).card

/-- For constant-weight patterns, distance plus twice overlap is twice the weight. -/
theorem hamming_add_twice_overlap
    (a b : Finset α) (k : ℕ)
    (ha : a.card = k) (hb : b.card = k) :
    hamming a b + 2 * overlap a b = 2 * k := by
  unfold hamming overlap
  have h₁ := Finset.card_sdiff_add_card_inter a b
  have h₂ := Finset.card_sdiff_add_card_inter b a
  rw [ha] at h₁
  rw [hb, Finset.inter_comm b a] at h₂
  omega

/-- Comparing overlaps reverses the ordering of Hamming distances at fixed weight. -/
theorem overlap_le_iff_hamming_ge
    (a b c d : Finset α) (k : ℕ)
    (ha : a.card = k) (hb : b.card = k)
    (hc : c.card = k) (hd : d.card = k) :
    overlap a b ≤ overlap c d ↔ hamming c d ≤ hamming a b := by
  have h₁ := hamming_add_twice_overlap a b k ha hb
  have h₂ := hamming_add_twice_overlap c d k hc hd
  omega

/-- Every pair of distinct codewords has overlap at most `B`. -/
def MaxOverlapAtMost (C : Finset (Finset α)) (B : ℕ) : Prop :=
  ∀ a ∈ C, ∀ b ∈ C, a ≠ b → overlap a b ≤ B

/-- Every pair of distinct codewords has Hamming distance at least `d`. -/
def MinHammingAtLeast (C : Finset (Finset α)) (d : ℕ) : Prop :=
  ∀ a ∈ C, ∀ b ∈ C, a ≠ b → d ≤ hamming a b

/-- Codebook-level equivalence between a maximum overlap constraint and
    a minimum Hamming distance constraint, under constant weight. -/
theorem overlap_bound_iff_distance_bound
    (C : Finset (Finset α)) (k B : ℕ)
    (hC : ∀ a ∈ C, a.card = k)
    (hB : B ≤ k) :
    MaxOverlapAtMost C B ↔ MinHammingAtLeast C (2 * (k - B)) := by
  constructor
  · intro h
    intro a ha b hb hab
    have hm := hamming_add_twice_overlap a b k (hC a ha) (hC b hb)
    have hov : overlap a b ≤ B := h a ha b hb hab
    omega
  · intro h
    intro a ha b hb hab
    have hm := hamming_add_twice_overlap a b k (hC a ha) (hC b hb)
    have hdist : 2 * (k - B) ≤ hamming a b := h a ha b hb hab
    omega

-- Inspect these in the compiler output. In particular, reject `sorryAx`.
#print axioms ConstantWeightCodebook.hamming_add_twice_overlap
#print axioms ConstantWeightCodebook.overlap_le_iff_hamming_ge
#print axioms ConstantWeightCodebook.overlap_bound_iff_distance_bound

end ConstantWeightCodebook

```
