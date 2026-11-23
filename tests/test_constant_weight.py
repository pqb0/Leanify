"""Independent finite-instance specification audit; NOT a Lean proof."""

from itertools import combinations
from math import comb
import unittest


def overlap(a, b):
    return len(a & b)


def hamming(a, b):
    return len(a ^ b)


def overlap_bound(code, B):
    return all(overlap(a, b) <= B for a, b in combinations(code, 2))


def distance_bound(code, d):
    return all(hamming(a, b) >= d for a, b in combinations(code, 2))


class ConstantWeightTests(unittest.TestCase):
    def test_pair_identity(self):
        for n in range(8):
            universe = range(n)
            for k in range(n + 1):
                words = [frozenset(c) for c in combinations(universe, k)]
                for a, b in combinations(words, 2):
                    self.assertEqual(hamming(a, b) + 2 * overlap(a, b), 2 * k)

    def test_codebook_bound_equivalence(self):
        # Exhaust all codebooks of size ≤3, for small instances.
        checked = 0
        for n in range(7):
            for k in range(min(3, n) + 1):
                words = [frozenset(c) for c in combinations(range(n), k)]
                for size in range(min(3, len(words)) + 1):
                    for code in combinations(words, size):
                        for B in range(k + 1):
                            self.assertEqual(
                                overlap_bound(code, B),
                                distance_bound(code, 2 * (k - B)),
                            )
                            checked += 1
        print(f"Audited {checked} codebook/threshold instances")

    def test_fano_construction(self):
        code = [frozenset(((x + d) % 7 for d in (0, 1, 3))) for x in range(7)]
        self.assertEqual(len(set(code)), 7)
        self.assertTrue(all(len(w) == 3 for w in code))
        self.assertTrue(overlap_bound(code, 1))
        self.assertTrue(distance_bound(code, 4))
        self.assertEqual(3 * len(code), comb(7, 2))

    def test_fixed_weight_is_essential(self):
        a, b = frozenset((0,)), frozenset((0, 1))
        self.assertNotEqual(hamming(a, b) + 2 * overlap(a, b), 4)


if __name__ == "__main__":
    unittest.main()
