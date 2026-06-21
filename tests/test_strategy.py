import unittest

from blackjack_counter.config import RulesConfig
from blackjack_counter.models import Action, Card
from blackjack_counter.strategy import StrategyEngine, TableOptions


class StrategyTests(unittest.TestCase):
    def setUp(self):
        self.engine = StrategyEngine(RulesConfig(decks=6, dealer_hits_soft_17=True, double_after_split=True, late_surrender=True))

    def test_late_surrender_15_vs_10(self):
        advice = self.engine.advise([Card("10"), Card("5")], Card("K"), true_count=0)
        self.assertEqual(advice.action, Action.SURRENDER)

    def test_pair_aces_split(self):
        advice = self.engine.advise([Card("A"), Card("A")], Card("9"), true_count=0)
        self.assertEqual(advice.action, Action.SPLIT)

    def test_soft_18_vs_9_hits(self):
        advice = self.engine.advise([Card("A"), Card("7")], Card("9"), true_count=0)
        self.assertEqual(advice.action, Action.HIT)

    def test_deviation_16_vs_10_when_surrender_unavailable(self):
        advice = self.engine.advise(
            [Card("10"), Card("6")],
            Card("10"),
            true_count=0,
            options=TableOptions(can_surrender=False),
        )
        self.assertEqual(advice.action, Action.STAND)
        self.assertTrue(advice.is_deviation)

    def test_insurance_at_plus_three(self):
        advice = self.engine.insurance_advice(Card("A"), 3)
        self.assertIsNotNone(advice)
        self.assertEqual(advice.action, Action.INSURANCE)


if __name__ == "__main__":
    unittest.main()

