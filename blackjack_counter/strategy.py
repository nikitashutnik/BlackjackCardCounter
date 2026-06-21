from __future__ import annotations

from dataclasses import dataclass

from .config import RulesConfig
from .models import Action, Advice, Card, best_hand_value, dealer_upcard_value, is_pair


@dataclass(frozen=True, slots=True)
class TableOptions:
    can_double: bool = True
    can_split: bool = True
    can_surrender: bool = True
    can_insure: bool = True


class StrategyEngine:
    def __init__(self, rules: RulesConfig | None = None) -> None:
        self.rules = rules or RulesConfig()

    def advise(
        self,
        player_cards: list[Card],
        dealer_upcard: Card | None,
        true_count: float = 0.0,
        options: TableOptions | None = None,
    ) -> Advice:
        options = options or TableOptions(can_surrender=self.rules.late_surrender)
        if not player_cards:
            return Advice(Action.HIT, "No player cards detected yet.")
        if dealer_upcard is None:
            return Advice(Action.HIT, "No dealer upcard detected yet.")

        basic = self.basic_action(player_cards, dealer_upcard, options)
        deviation = self.deviation_action(player_cards, dealer_upcard, true_count, basic, options)
        if deviation is not None and deviation != basic:
            return Advice(
                action=deviation,
                reason=f"Hi-Lo deviation at TC {true_count:.2f}: {deviation.value} instead of {basic.value}.",
                is_deviation=True,
                basic_action=basic,
            )
        return Advice(action=basic, reason="Basic strategy for 6D H17 DAS late surrender.", basic_action=basic)

    def insurance_advice(self, dealer_upcard: Card | None, true_count: float) -> Advice | None:
        if dealer_upcard is None or dealer_upcard.rank != "A":
            return None
        if true_count >= 3:
            return Advice(Action.INSURANCE, "Insurance deviation: take insurance at TC >= +3.", True)
        return Advice(Action.HIT, "Do not take insurance below TC +3.", False)

    def basic_action(self, player_cards: list[Card], dealer_upcard: Card, options: TableOptions) -> Action:
        up = dealer_upcard_value(dealer_upcard)

        surrender = self._late_surrender_action(player_cards, up, options)
        if surrender is not None:
            return surrender

        if is_pair(player_cards):
            pair_action = self._pair_action(player_cards, up, options)
            if pair_action is not None:
                return pair_action

        value = best_hand_value(player_cards)
        if value.soft and len(player_cards) == 2:
            return self._soft_action(value.total, up, options)
        return self._hard_action(value.total, up, options)

    def deviation_action(
        self,
        player_cards: list[Card],
        dealer_upcard: Card,
        true_count: float,
        basic: Action,
        options: TableOptions,
    ) -> Action | None:
        value = best_hand_value(player_cards)
        if value.soft or is_pair(player_cards):
            return None
        up = dealer_upcard_value(dealer_upcard)
        total = value.total

        if basic == Action.SURRENDER:
            return None

        positive_stand = {
            (16, 10): 0,
            (15, 10): 4,
            (12, 3): 2,
            (12, 2): 3,
            (16, 9): 5,
        }
        negative_hit = {
            (13, 2): -1,
            (12, 4): 0,
            (12, 5): -2,
            (12, 6): -1,
            (13, 3): -2,
        }
        double_more = {
            (11, 11): 1,
            (10, 10): 4,
            (10, 11): 4,
            (9, 2): 1,
            (9, 7): 3,
            (10, 9): 4,
            (9, 3): -1,
        }

        if (total, up) in positive_stand and true_count >= positive_stand[(total, up)]:
            return Action.STAND
        if (total, up) in negative_hit and true_count <= negative_hit[(total, up)]:
            return Action.HIT
        if options.can_double and len(player_cards) == 2 and (total, up) in double_more:
            threshold = double_more[(total, up)]
            if true_count >= threshold:
                return Action.DOUBLE
        return None

    def _late_surrender_action(self, player_cards: list[Card], up: int, options: TableOptions) -> Action | None:
        if not self.rules.late_surrender or not options.can_surrender or len(player_cards) != 2:
            return None
        if is_pair(player_cards) and min(player_cards[0].blackjack_value, 10) == 8:
            return None
        value = best_hand_value(player_cards)
        if value.soft:
            return None
        if value.total == 16 and up in {9, 10, 11}:
            return Action.SURRENDER
        if value.total == 15 and up == 10:
            return Action.SURRENDER
        if self.rules.dealer_hits_soft_17 and value.total == 17 and up == 11:
            return Action.SURRENDER
        return None

    def _pair_action(self, cards: list[Card], up: int, options: TableOptions) -> Action | None:
        pair_value = self._pair_value(cards)
        if not options.can_split:
            return None
        if pair_value == 11:
            return Action.SPLIT
        if pair_value == 10:
            return Action.STAND
        if pair_value == 9:
            return Action.SPLIT if up in {2, 3, 4, 5, 6, 8, 9} else Action.STAND
        if pair_value == 8:
            return Action.SPLIT
        if pair_value == 7:
            return Action.SPLIT if up in {2, 3, 4, 5, 6, 7} else Action.HIT
        if pair_value == 6:
            return Action.SPLIT if up in {2, 3, 4, 5, 6} else Action.HIT
        if pair_value == 5:
            return self._hard_action(10, up, TableOptions(can_double=options.can_double))
        if pair_value == 4:
            return Action.SPLIT if self.rules.double_after_split and up in {5, 6} else Action.HIT
        if pair_value in {2, 3}:
            return Action.SPLIT if up in {2, 3, 4, 5, 6, 7} else Action.HIT
        return None

    @staticmethod
    def _pair_value(cards: list[Card]) -> int:
        if cards[0].rank == "A" and cards[1].rank == "A":
            return 11
        return min(cards[0].blackjack_value, 10)

    def _soft_action(self, total: int, up: int, options: TableOptions) -> Action:
        if total >= 20:
            return Action.STAND
        if total == 19:
            if options.can_double and up == 6:
                return Action.DOUBLE
            return Action.STAND
        if total == 18:
            if options.can_double and up in {2, 3, 4, 5, 6}:
                return Action.DOUBLE
            if up in {7, 8}:
                return Action.STAND
            return Action.HIT
        if total == 17:
            return Action.DOUBLE if options.can_double and up in {3, 4, 5, 6} else Action.HIT
        if total in {15, 16}:
            return Action.DOUBLE if options.can_double and up in {4, 5, 6} else Action.HIT
        if total in {13, 14}:
            return Action.DOUBLE if options.can_double and up in {5, 6} else Action.HIT
        return Action.HIT

    @staticmethod
    def _hard_action(total: int, up: int, options: TableOptions) -> Action:
        if total >= 17:
            return Action.STAND
        if 13 <= total <= 16:
            return Action.STAND if up in {2, 3, 4, 5, 6} else Action.HIT
        if total == 12:
            return Action.STAND if up in {4, 5, 6} else Action.HIT
        if total == 11:
            return Action.DOUBLE if options.can_double else Action.HIT
        if total == 10:
            return Action.DOUBLE if options.can_double and up in {2, 3, 4, 5, 6, 7, 8, 9} else Action.HIT
        if total == 9:
            return Action.DOUBLE if options.can_double and up in {3, 4, 5, 6} else Action.HIT
        return Action.HIT
