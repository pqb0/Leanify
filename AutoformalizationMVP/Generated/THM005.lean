import Mathlib

namespace Leanify.Generated

-- LEANIFY_STATEMENT_BEGIN
theorem thm005 (n : ℕ) :
    ∑ k ∈ Finset.range n, (3 * k ^ 2 + 3 * k + 1) = n ^ 3 := by
-- LEANIFY_STATEMENT_END
  -- LEANIFY_PROOF_BEGIN
  induction n with
  | zero => simp
  | succ n ih =>
    rw [Finset.sum_range_succ, ih]
    ring
  -- LEANIFY_PROOF_END

#print axioms thm005

end Leanify.Generated
