import unittest
from analyzer import counts_from_hand, shanten, theoretical_ukeire

class ShantenTests(unittest.TestCase):
    def test_complete_standard_hand_is_minus_one(self):
        hand = ["1m"]*3 + ["2m"]*3 + ["3m"]*3 + ["4m"]*3 + ["5m"]*2
        self.assertEqual(shanten(counts_from_hand(hand)), -1)

    def test_one_away_standard_hand(self):
        hand = ["1m","2m","3m","4m","5m","6m","7m","8m","9m","1p","2p","3p","E"]
        self.assertEqual(shanten(counts_from_hand(hand)), 0)

    def test_honors_map_to_valid_indices(self):
        c = counts_from_hand(["E","S","W","N","P","F","C","1m","2m","3m","1p","2p","3p"])
        self.assertEqual(len(c), 34)
        self.assertEqual(sum(c), 13)

    def test_ukeire_nonnegative(self):
        c = counts_from_hand(["1m","2m","3m","4m","5m","6m","7m","8m","9m","1p","2p","3p","E"])
        total, tiles = theoretical_ukeire(c)
        self.assertGreaterEqual(total, 0)

if __name__ == "__main__":
    unittest.main()
