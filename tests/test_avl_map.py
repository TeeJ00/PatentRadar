import math
import random
import unittest
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from avl_map import AVLTreeMap


# generate a random set of ISO string dates for testing
def make_dates(n, seed=0):
    """n random ISO dates between 2030 and about 2043 (repeats allowed)."""
    rng = random.Random(seed)
    start = date(2030, 1, 1)
    return [(start + timedelta(days=rng.randint(0, 5000))).isoformat() for _ in range(n)]

def check_avl(test, node):
    """Walk the whole tree, checking every node's stored height and balance.
    Returns the subtree's height."""
    if node is None:
        return 0
    left_h = check_avl(test, node.left)
    right_h = check_avl(test, node.right)
    test.assertEqual(node.height, 1 + max(left_h, right_h), f"wrong stored height at {node.key}")
    test.assertLessEqual(abs(left_h - right_h), 1, f"unbalanced at {node.key}")
    return node.height

# unit tests for avl map operations
class TestBasics(unittest.TestCase):

    def test_empty_tree(self):
        tree = AVLTreeMap()
        self.assertEqual(len(tree), 0)
        self.assertEqual(tree.height(), 0)
        self.assertIsNone(tree.min_key())
        self.assertIsNone(tree.max_key())
        self.assertEqual(tree.get("2035-01-01"), [])
        self.assertEqual(list(tree.range_query("2030-01-01", "2040-01-01")), [])


    def test_insert_and_get(self):
        tree = AVLTreeMap()
        tree.insert("2035-01-01", "P1")
        tree.insert("2031-06-15", "P2")
        self.assertEqual(tree.get("2035-01-01"), ["P1"])
        self.assertEqual(tree.get("2031-06-15"), ["P2"])
        self.assertEqual(tree.get("2099-01-01"), [])

    def test_duplicate_dates_share_one_node(self):
        tree = AVLTreeMap()
        for pid in ["P1", "P2", "P3"]:
            tree.insert("2035-01-01", pid)
        self.assertEqual(len(tree), 1)            # one date = one node
        self.assertEqual(tree.num_values, 3)      # but three patents
        self.assertEqual(tree.get("2035-01-01"), ["P1", "P2", "P3"])
    
    def test_min_and_max(self):
        dates = make_dates(500)
        tree = AVLTreeMap()
        for i, date in enumerate(dates):
            tree.insert(date, f"P{i}")
        self.assertEqual(tree.min_key(), min(dates))
        self.assertEqual(tree.max_key(), max(dates))

    

class TestRangeQuery(unittest.TestCase):
    def setUp(self):
        self.dates = make_dates(1000)
        self.tree = AVLTreeMap()
        for i, d in enumerate(self.dates):
            self.tree.insert(d, f"P{i}")

    # slower O(N) process to benchmark against AVL search
    def test_matches_brute_force(self):
        rng = random.Random(1)
        for _ in range(50):
            lo, hi = sorted(rng.sample(self.dates, 2))
            expected_keys = sorted({d for d in self.dates if lo <= d <= hi})
            # sum together every value in range (True returns 1, sum of all 1's provides the count)
            expected_count = sum(lo <= d <= hi for d in self.dates)

            # check against AVL range_query
            results = list(self.tree.range_query(lo, hi))
            self.assertEqual([k for k, _ in results], expected_keys)
            self.assertEqual(sum(len(ids) for _, ids in results), expected_count)

    def test_results_are_sorted_and_complete(self):
        keys = [k for k, _ in self.tree.range_query(self.tree.min_key(), self.tree.max_key())]
        self.assertEqual(keys, sorted(set(self.dates)))
    
    def test_inclusive_endpoints(self):
        tree = AVLTreeMap()
        for d in ["2031-01-01", "2032-01-01", "2033-01-01"]:
            tree.insert(d, d)
        keys = [k for k, _ in tree.range_query("2031-01-01", "2033-01-01")]
        self.assertEqual(keys, ["2031-01-01", "2032-01-01", "2033-01-01"])
        keys = [k for k, _ in tree.range_query("2032-01-01", "2032-01-01")]
        self.assertEqual(keys, ["2032-01-01"])

    def test_empty_ranges(self):
        tree = AVLTreeMap()
        for d in ["2031-01-01", "2032-01-01", "2033-01-01"]:
            tree.insert(d, d)
        self.assertEqual(list(tree.range_query("2099-01-01", "2099-12-31")), [])  # after all keys
        self.assertEqual(list(tree.range_query("2031-06-01", "2031-12-31")), [])  # gap between keys
        self.assertEqual(list(tree.range_query("2033-01-01", "2031-01-01")), [])  # lo > hi

    

class TestBalance(unittest.TestCase):
    def test_height_bound_after_sorted_and_reversed_inserts(self):
        n = 1000
        start = date(2030, 1, 1)
        dates = [(start + timedelta(days=i)).isoformat() for i in range(n)]
        for order in (dates, list(reversed(dates))):
            tree = AVLTreeMap()
            for d in order:
                tree.insert(d, d)
            # test if the tree actually has a height of log2(N), and not N
            self.assertLessEqual(tree.height(), 1.44 * math.log2(n + 2))
            self.assertGreater(tree.rotations, 0)
            check_avl(self, tree.root)

    def test_avl_rules_hold_after_random_inserts(self):
        tree = AVLTreeMap()
        for i, d in enumerate(make_dates(2000, seed=7)):
            tree.insert(d, f"P{i}")
        check_avl(self, tree.root)

FIXTURE = Path("tests/fixture.csv")

@unittest.skipUnless(FIXTURE.exists(), "tests/fixture.csv not found")

class TestFixture(unittest.TestCase):

    def test_fixture_matches_pandas(self):
        df = pd.read_csv(FIXTURE, dtype=str, usecols=["patent_id", "expiry"])
        tree = AVLTreeMap()
        for patent_id, expiry in zip(df["patent_id"], df["expiry"]):
            tree.insert(expiry, patent_id)
 
        lo = sorted(df["expiry"])[len(df) // 2]          # median expiry date, meaningful test as it ensures some nodes are excluded and some aren't
        avl_count = sum(len(ids) for _, ids in tree.range_query(lo, "9999-12-31"))
        self.assertEqual(avl_count, (df["expiry"] >= lo).sum())

        all_ids = [patent_id for _, ids in tree.range_query("0000-01-01", "9999-12-31") for patent_id in ids]
        self.assertEqual(sorted(all_ids), sorted(df["patent_id"]))


if __name__ == "__main__":
    unittest.main()