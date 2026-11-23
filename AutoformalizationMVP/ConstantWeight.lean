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
#print axioms hamming_add_twice_overlap
#print axioms overlap_le_iff_hamming_ge
#print axioms overlap_bound_iff_distance_bound

end ConstantWeightCodebook
