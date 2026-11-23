import Mathlib

namespace AutoformalizationMVP

/-!
CW-002: Fano-plane packing bound.
This file is a theorem-proving experiment, not a completed formalization.
The theorem statement is frozen. The agent may edit ONLY the proof region.
-/

-- CW002_STATEMENT_BEGIN
theorem fano_packing_bound
    (C : Finset (Finset (Fin 7)))
    (hweight : ∀ A ∈ C, A.card = 3)
    (hoverlap :
      ∀ A ∈ C, ∀ B ∈ C,
        A ≠ B → (A ∩ B).card ≤ 1) :
    C.card ≤ 7 := by
-- CW002_STATEMENT_END
  -- CW002_PROOF_BEGIN
  classical
  -- Each block contributes exactly three two-element subsets.
  have hthree : ∀ A ∈ C, (A.powersetCard 2).card = 3 := by
    intro A hA
    rw [Finset.card_powersetCard, hweight A hA]
    norm_num
  -- Distinct blocks cannot share a two-element subset, by the overlap bound.
  have hdisj : ∀ A ∈ C, ∀ B ∈ C, A ≠ B →
      Disjoint (A.powersetCard 2) (B.powersetCard 2) := by
    intro A hA B hB hAB
    rw [Finset.disjoint_left]
    intro P hPA hPB
    rw [Finset.mem_powersetCard] at hPA hPB
    have hsub : P ⊆ A ∩ B := Finset.subset_inter hPA.1 hPB.1
    have hle : P.card ≤ (A ∩ B).card := Finset.card_le_card hsub
    have hover : (A ∩ B).card ≤ 1 := hoverlap A hA B hB hAB
    omega
  have hpd : (C : Set (Finset (Fin 7))).PairwiseDisjoint
      (fun A => A.powersetCard 2) := by
    intro A hA B hB hAB
    exact hdisj A hA B hB hAB
  -- Double counting the pairs contained in the blocks.
  have hcard_union : (C.biUnion fun A => A.powersetCard 2).card = C.card * 3 := by
    rw [Finset.card_biUnion hpd]
    calc ∑ A ∈ C, (A.powersetCard 2).card = ∑ _A ∈ C, 3 :=
          Finset.sum_congr rfl hthree
      _ = C.card * 3 := by simp [Finset.sum_const]
  -- All these pairs are two-element subsets of `Fin 7`, of which there are 21.
  have hsub : C.biUnion (fun A => A.powersetCard 2) ⊆
      (Finset.univ : Finset (Fin 7)).powersetCard 2 := by
    intro P hP
    rw [Finset.mem_biUnion] at hP
    obtain ⟨A, _hA, hPA⟩ := hP
    rw [Finset.mem_powersetCard] at hPA ⊢
    exact ⟨hPA.1.trans (Finset.subset_univ A), hPA.2⟩
  have hle21 : (C.biUnion fun A => A.powersetCard 2).card ≤ 21 := by
    calc (C.biUnion fun A => A.powersetCard 2).card
        ≤ ((Finset.univ : Finset (Fin 7)).powersetCard 2).card :=
          Finset.card_le_card hsub
      _ = 21 := by
          rw [Finset.card_powersetCard, Finset.card_univ, Fintype.card_fin]
          decide
  have hfinal : C.card * 3 ≤ 21 := by
    rw [← hcard_union]
    exact hle21
  omega
  -- CW002_PROOF_END

#print axioms fano_packing_bound

end AutoformalizationMVP
