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
