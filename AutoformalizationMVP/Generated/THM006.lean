import Mathlib

namespace Leanify.Generated

-- LEANIFY_STATEMENT_BEGIN
theorem thm006 (G : Type*) [Group G] (hG : IsCyclic G) (H : Subgroup G) : IsCyclic H := by
-- LEANIFY_STATEMENT_END
  -- LEANIFY_PROOF_BEGIN
  exact @Subgroup.isCyclic G _ hG H
  -- LEANIFY_PROOF_END

#print axioms thm006

end Leanify.Generated
