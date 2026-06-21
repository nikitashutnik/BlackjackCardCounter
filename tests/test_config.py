import unittest

from blackjack_counter.config import AppConfig


class ConfigTests(unittest.TestCase):
    def test_rules_and_betting_round_trip_from_dict(self):
        config = AppConfig.from_dict(
            {
                "rules": {"decks": 8},
                "betting": {"min_bet_rub": 200, "max_bet_rub": 10000},
            }
        )

        self.assertEqual(config.rules.decks, 8)
        self.assertEqual(config.betting.min_bet_rub, 200)
        self.assertEqual(config.betting.max_bet_rub, 10000)

    def test_old_extra_fields_are_ignored(self):
        config = AppConfig.from_dict(
            {
                "rules": {"decks": 6, "legacy_debug": True},
                "betting": {"min_bet_rub": 300, "legacy_threshold": 0.1},
                "legacy_block": {"enabled": True},
            }
        )

        self.assertEqual(config.rules.decks, 6)
        self.assertEqual(config.betting.min_bet_rub, 300)


if __name__ == "__main__":
    unittest.main()
