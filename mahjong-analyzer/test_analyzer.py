import unittest
from analyzer import counts_from_hand, shanten, theoretical_ukeire, extract_games

class ShantenTests(unittest.TestCase):
    def test_complete_standard_hand_is_minus_one(self):
        hand = ["1m"]*3 + ["2m"]*3 + ["3m"]*3 + ["4m"]*3 + ["5m"]*2
        self.assertEqual(shanten(counts_from_hand(hand)), -1)

    def test_tenpai_hand_is_zero(self):
        hand = ["1m","2m","3m","4m","5m","6m","7m","8m","9m","1p","2p","3p","E"]
        self.assertEqual(shanten(counts_from_hand(hand)), 0)

    def test_red_five_and_honor_notation(self):
        c = counts_from_hand(["0m","1m","2m","3m","1p","2p","3p","1s","2s","3s","1z","2z","3z"])
        self.assertEqual(len(c), 34)
        self.assertEqual(sum(c), 13)
        self.assertEqual(c[4], 1)

    def test_ukeire_nonnegative(self):
        c = counts_from_hand(["1m","2m","3m","4m","5m","6m","7m","8m","9m","1p","2p","3p","E"])
        total, tiles = theoretical_ukeire(c)
        self.assertGreaterEqual(total, 0)

    def test_decoded_replay_adapter(self):
        obj = {
            "head": {"uuid":"sample", "startTime":1797210000,
                     "accounts":[{"accountId":8475991,"seat":2},{"accountId":123,"seat":0}]},
            "details":[{"name":".lq.RecordNewRound",
                        "data":{"tiles0":["1m"]*13,"tiles1":["2m"]*13,
                                "tiles2":["3m"]*13,"tiles3":["4m"]*13}}]
        }
        games = extract_games(obj)
        self.assertEqual(len(games), 2)
        self.assertEqual(next(g["players"][0]["account_id"] for g in games if g["players"][0]["account_id"] == 8475991), 8475991)
        self.assertEqual(len(games[1]["players"][0]["starting_hand"]), 13)

if __name__ == "__main__":
    unittest.main()
