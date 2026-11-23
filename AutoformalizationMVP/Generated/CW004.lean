import Mathlib

namespace Leanify.Generated

-- LEANIFY_STATEMENT_BEGIN
theorem cw004
    {V : Type*} [Fintype V] [DecidableEq V]
    (hcard : Fintype.card V = 11)
    (C : Finset (Finset V))
    (htriple : ∀ T ∈ C, T.card = 3)
    (hdisjoint : ∀ T ∈ C, ∀ U ∈ C, T ≠ U → Disjoint T U) :
    C.card ≤ 3 := by
-- LEANIFY_STATEMENT_END
  -- LEANIFY_PROOF_BEGIN
  have hpair : (C : Set (Finset V)).PairwiseDisjoint (fun T => T) := by
    intro T hT U hU hTU
    exact hdisjoint T hT U hU hTU
  have hcard_union : (C.biUnion (fun T => T)).card = C.sum (fun T => T.card) :=
    Finset.card_biUnion hpair
  have hsum : C.sum (fun T => T.card) = 3 * C.card := by
    calc C.sum (fun T => T.card) = C.sum (fun _ => 3) :=
          Finset.sum_congr rfl (fun T hT => htriple T hT)
      _ = C.card * 3 := by simp
      _ = 3 * C.card := by omega
  have hle : 3 * C.card ≤ 11 := by
    calc 3 * C.card = (C.biUnion (fun T => T)).card := by rw [hcard_union, hsum]
      _ ≤ (Finset.univ : Finset V).card := Finset.card_le_card (Finset.subset_univ _)
      _ = 11 := by simp [hcard]
  omega
  -- LEANIFY_PROOF_END

#print axioms cw004

end Leanify.Generated
