import unittest

from blackjack_counter.counting import CardTracker, decks_remaining, hi_lo_value, true_count
from blackjack_counter.models import Card


class CountingTests(unittest.TestCase):
    def test_hi_lo_values(self):
        self.assertEqual(hi_lo_value(Card("2")), 1)
        self.assertEqual(hi_lo_value(Card("7")), 0)
        self.assertEqual(hi_lo_value(Card("A")), -1)

    def test_true_count_and_decks_remaining(self):
        self.assertAlmostEqual(decks_remaining(6, 52), 5.0)
        self.assertAlmostEqual(true_count(6, 3.0), 2.0)
        self.assertEqual(true_count(7, 3.0), 2.0)

    def test_manual_card_counts_immediately(self):
        tracker = CardTracker(total_decks=6)
        tracker.add_manual_card("player", Card("5"))

        self.assertEqual(tracker.running_count, 1)
        self.assertEqual(tracker.seen_cards, 1)
        self.assertEqual(tracker.current_zone_cards["player"], [Card("5")])
        self.assertEqual(tracker.history[-1].zone, "player")

    def test_reset_shoe(self):
        tracker = CardTracker(total_decks=6)
        tracker.add_manual_card("player", Card("K"))
        tracker.reset_shoe()
        state = tracker.game_state()

        self.assertEqual(state.running_count, 0)
        self.assertEqual(state.seen_cards, 0)
        self.assertEqual(state.active_player_hand, [])
        self.assertEqual(tracker.history, [])

    def test_clear_table_keeps_shoe_count_and_history(self):
        tracker = CardTracker(total_decks=6)
        tracker.add_manual_card("dealer", Card("10"))
        tracker.add_manual_card("player", Card("5"))

        tracker.clear_table()

        self.assertEqual(tracker.running_count, 0)
        self.assertEqual(tracker.seen_cards, 2)
        self.assertEqual(len(tracker.history), 2)
        self.assertEqual(tracker.current_zone_cards["dealer"], [])
        self.assertEqual(tracker.current_zone_cards["player"], [])

    def test_undo_last_manual_card_reverses_count_and_board(self):
        tracker = CardTracker(total_decks=6)
        tracker.add_manual_card("player", Card("5"))
        tracker.add_manual_card("player", Card("A"))

        event = tracker.undo_last_card()

        self.assertIsNotNone(event)
        self.assertEqual(tracker.running_count, 1)
        self.assertEqual(tracker.seen_cards, 1)
        self.assertEqual(tracker.current_zone_cards["player"], [Card("5")])

    def test_other_player_cards_count_but_do_not_change_player_hand(self):
        tracker = CardTracker(total_decks=6)
        tracker.add_manual_card("other", Card("5"))
        state = tracker.game_state()

        self.assertEqual(state.running_count, 1)
        self.assertEqual(state.seen_cards, 1)
        self.assertEqual(state.active_player_hand, [])
        self.assertEqual(tracker.current_zone_cards["other"], [Card("5")])


if __name__ == "__main__":
    unittest.main()
