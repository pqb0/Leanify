import Mathlib

namespace AutoformalizationMVP

/-!
CW-003 — Level 3 autoformalization experiment.
The agent must supply a theorem statement from problems/CW003.md.
No mathematical theorem statement is supplied in this starter file.
Only the statement region is editable in Phase A; only the proof region in Phase B.
-/

-- CW003_STATEMENT_BEGIN
theorem cw003_matching_bound
    (E : Finset (Finset (Fin 9)))
    (hedge : ∀ e ∈ E, e.card = 2)
    (hdisjoint : ∀ e ∈ E, ∀ f ∈ E, e ≠ f → Disjoint e f) :
    E.card ≤ 4 := by
-- CW003_STATEMENT_END
  -- CW003_PROOF_BEGIN
  classical
  -- The members of `E` are pairwise disjoint two-element sets.
  have hpd : (E : Set (Finset (Fin 9))).PairwiseDisjoint (fun e => e) := by
    intro e he f hf hef
    exact hdisjoint e he f hf hef
  -- Double counting: the union of all pairs has `2 * E.card` elements.
  have hcard : (E.biUnion fun e => e).card = E.card * 2 := by
    rw [Finset.card_biUnion hpd]
    calc ∑ e ∈ E, (e : Finset (Fin 9)).card = ∑ _e ∈ E, 2 :=
          Finset.sum_congr rfl (fun e he => hedge e he)
      _ = E.card * 2 := by simp [Finset.sum_const]
  -- That union lies in the nine-point ground set.
  have hsub : E.biUnion (fun e => e) ⊆ (Finset.univ : Finset (Fin 9)) :=
    Finset.subset_univ _
  have hle : (E.biUnion fun e => e).card ≤ 9 := by
    calc (E.biUnion fun e => e).card
        ≤ (Finset.univ : Finset (Fin 9)).card := Finset.card_le_card hsub
      _ = 9 := by simp
  have hnine : E.card * 2 ≤ 9 := by
    rw [← hcard]
    exact hle
  omega
  -- CW003_PROOF_END

#print axioms cw003_matching_bound

end AutoformalizationMVP
