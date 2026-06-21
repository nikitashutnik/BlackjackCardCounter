from __future__ import annotations

import math
from dataclasses import dataclass, field

from .models import Card, GameState


def hi_lo_value(card: Card) -> int:
    return card.hi_lo_value


def true_count(running_count: int, decks_remaining: float) -> float:
    if decks_remaining <= 0:
        return float(running_count)
    return float(math.floor(running_count / decks_remaining))


def decks_remaining(total_decks: int, seen_cards: int) -> float:
    total_cards = max(total_decks, 1) * 52
    remaining = max(total_cards - seen_cards, 13)
    return remaining / 52.0


@dataclass(frozen=True, slots=True)
class CardHistoryEvent:
    zone: str
    card: Card
    source: str = "manual"


@dataclass(slots=True)
class CardTracker:
    total_decks: int = 6
    running_count: int = 0
    seen_cards: int = 0
    current_zone_cards: dict[str, list[Card]] = field(
        default_factory=lambda: {"dealer": [], "player": [], "other": []}
    )
    history: list[CardHistoryEvent] = field(default_factory=list)

    def reset_shoe(self) -> None:
        self.running_count = 0
        self.seen_cards = 0
        self.current_zone_cards = {"dealer": [], "player": [], "other": []}
        self.history.clear()

    def clear_table(self) -> None:
        self.current_zone_cards = {"dealer": [], "player": [], "other": []}

    def add_manual_card(self, zone: str, card: Card) -> None:
        self.current_zone_cards.setdefault(zone, []).append(card)
        self._count_card(zone, card)

    def undo_last_card(self) -> CardHistoryEvent | None:
        if not self.history:
            return None
        event = self.history.pop()
        self.running_count -= event.card.hi_lo_value
        self.seen_cards = max(0, self.seen_cards - 1)
        zone_cards = self.current_zone_cards.get(event.zone, [])
        for index in range(len(zone_cards) - 1, -1, -1):
            if zone_cards[index].rank == event.card.rank:
                del zone_cards[index]
                break
        return event

    def game_state(self) -> GameState:
        remaining = decks_remaining(self.total_decks, self.seen_cards)
        return GameState(
            dealer_cards=list(self.current_zone_cards.get("dealer", [])),
            player_hands=[list(self.current_zone_cards.get("player", []))],
            running_count=self.running_count,
            true_count=true_count(self.running_count, remaining),
            decks_remaining=remaining,
            seen_cards=self.seen_cards,
        )

    def _count_card(self, zone: str, card: Card) -> None:
        self.running_count += card.hi_lo_value
        self.seen_cards += 1
        self.history.append(CardHistoryEvent(zone=zone, card=card))
