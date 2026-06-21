import unittest

from blackjack_counter.betting import BetAdvisor, floor_to_step
from blackjack_counter.config import BettingConfig


class BettingTests(unittest.TestCase):
    def test_floor_to_step(self):
        self.assertEqual(floor_to_step(987, 50), 950)

    def test_low_true_count_minimum(self):
        advisor = BetAdvisor(BettingConfig(min_bet_rub=100, max_bet_rub=5000, chip_step_rub=50))
        advice = advisor.recommend(10000, 0.5)
        self.assertEqual(advice.amount_rub, 100)
        self.assertIn("sit out", advice.reason.lower())

    def test_positive_ramp_rounding(self):
        advisor = BetAdvisor(BettingConfig(min_bet_rub=100, max_bet_rub=5000, chip_step_rub=50))
        advice = advisor.recommend(100000, 4)
        self.assertEqual(advice.amount_rub, 250)
        self.assertGreater(advice.edge_pct, 0)

    def test_max_bet_clamp(self):
        advisor = BetAdvisor(BettingConfig(min_bet_rub=100, max_bet_rub=500, chip_step_rub=50))
        advice = advisor.recommend(1_000_000, 8)
        self.assertEqual(advice.amount_rub, 500)

    def test_bankroll_value_is_used_directly(self):
        advisor = BetAdvisor(BettingConfig(min_bet_rub=100, max_bet_rub=5000, chip_step_rub=50))
        advice = advisor.recommend(200000, 5)
        self.assertEqual(advice.bankroll_rub, 200000)
        self.assertGreater(advice.amount_rub, 0)


if __name__ == "__main__":
    unittest.main()
