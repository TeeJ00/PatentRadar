
# Base in-class AVL operations
class Node:
    def __init__(self, key, value):
        self.key = key
        self.values = [value]   # every patent ID that expires on this date
        self.left = None
        self.right = None
        self.height = 1         # a single node has height 1


class AVLTreeMap:
    def __init__(self):
        self.root = None
        self.num_keys = 0
        self.num_values = 0
        self.rotations = 0

    def get_height(self, node):
        return node.height if node else 0
    # +1 indicates left heavy, below -1 indicates right heavy
    def get_balance(self, node):
        if node is None:
            return 0
        return self.get_height(node.left) - self.get_height(node.right)
    def update_height(self, node):
        node.height = 1 + max(self.get_height(node.left), self.get_height(node.right))

    def rotate_left(self, z):
        y = z.right
        t2 = y.left
        y.left = z          # z moves down to the left of y
        z.right = t2        # y's old left subtree moves under z
        self.update_height(z)   # z first: it is now below y
        self.update_height(y)
        self.rotations += 1
        return y            # y is the new root of this subtree
        
    def rotate_right(self, z):
        y = z.left
        t3 = y.right
        y.right = z
        z.left = t3
        self.update_height(z)
        self.update_height(y)
        self.rotations += 1
        return y


    def rebalance(self, node):
        self.update_height(node)
        balance = self.get_balance(node)

        if balance > 1:                                # left heavy
            if self.get_balance(node.left) < 0:        # left-right case: fix the child first
                node.left = self.rotate_left(node.left)
            return self.rotate_right(node)             # left-left case

        if balance < -1:                               # right heavy
            if self.get_balance(node.right) > 0:       # right-left case: fix the child first
                node.right = self.rotate_right(node.right)
            return self.rotate_left(node)              # right-right case

        return node                                    # already balanced


    def insert(self, key, value):
        self.root = self._insert(self.root, key, value)
        self.num_values += 1
    
    def _insert(self, node, key, value):
        if node is None:                       # empty spot found: new date
            self.num_keys += 1
            return Node(key, value)
        if key < node.key:
            node.left = self._insert(node.left, key, value)
        elif key > node.key:
            node.right = self._insert(node.right, key, value)
        else:                                  # date already in the tree
            node.values.append(value)          # shape unchanged, so no rebalancing
            return node
        return self.rebalance(node)            # fix balance on the way back up
    
    def get(self, key):
        node = self.root
        while node:
            if key < node.key:
                node = node.left
            elif key > node.key:
                node = node.right
            else:
                return node.values
        return []


# Bootstrap AVL Implementation

# PatentRadar will use expiry date to determine the desired range: from today + 5 years to max_key()
# search for earliest expiry date by descending left side of tree
# min_key( ) & max_key are O(log N)
    def min_key(self):
        if self.root is None:
            return None
        node = self.root
        while node.left:
            node = node.left
        return node.key

    def max_key(self):
        if self.root is None:
            return None
        node = self.root
        while node.right:
            node = node.right
        return node.key

    # generator function : calls recursive helper _range, starting at root; sequentially returns (date, list of patent IDs) pairs
    # does not built a full list first 
    def range_query(self, lo, hi):
        """Yield (key, values) for every key with lo <= key <= hi, in sorted order."""
        yield from self._range(self.root, lo, hi)

    # recursively perform in-order traversal (left->node->right) so dates come out sorted
    # O(log N + k) because it walks through log N nodes along the edges of the range, plus k nodes inside it
    def _range(self, node, lo, hi):
        if node is None:
            return
        if lo < node.key:
            yield from self._range(node.left, lo, hi)
        if lo <= node.key <= hi:
            yield node.key, node.values
        if node.key < hi:
            yield from self._range(node.right, lo, hi)

    def height(self):
        return self.get_height(self.root)
    
    # magic method to enable len(tree), total number of nodes in tree
    def __len__(self):
        return self.num_keys
    
# run functionality on full, cleaned patent dataset
if __name__ == "__main__":
    import math
    import pandas as pd

    # load relevant columns for AVL implementation: all filtered patent_id, expiry date pairs; runs when python avl_map.py is run
    df = pd.read_csv("data/patents_clean.csv", dtype=str, usecols=["patent_id", "expiry"])

    # build empty tree, insert each patent with corresponding expiry date
    tree = AVLTreeMap()
    for patent_id, expiry in zip(df["patent_id"], df["expiry"]):
        tree.insert(expiry,patent_id)

    # report build stats
    bound = 1.44 * math.log2(len(tree) + 2)
    print(f"Patents stored:      {tree.num_values:,}")
    print(f"Distinct dates (n):  {len(tree):,}")
    print(f"Tree height:         {tree.height()}  (AVL bound guarantee 1.44*log2(n+2) = {bound:.1f})")
    print(f"Rotations performed: {tree.rotations:,}")
    print(f"Earliest expiry:     {tree.min_key()}")
    print(f"Latest expiry:       {tree.max_key()}")

    # lo = 5 years in the future from today
    lo = (pd.Timestamp.today().normalize() + pd.DateOffset(years=5)).strftime("%Y-%m-%d")
    # find total patents rather than dates: add up length of each list of patents for each date
    avl_count = sum(len(ids) for _, ids in tree.range_query(lo, tree.max_key()))
    pandas_count = (df["expiry"] >= lo).sum()
    print(f"\nExpiring on/after {lo}: AVL = {avl_count:,}, pandas = {pandas_count:,}",
          "✓ match" if avl_count == pandas_count else "✗ MISMATCH")

