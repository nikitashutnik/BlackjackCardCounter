from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Iterable


RANKS = ("2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A")
SUITS = ("S", "H", "D", "C")


class Action(str, Enum):
    HIT = "Hit"
    STAND = "Stand"
    DOUBLE = "Double"
    SPLIT = "Split"
    SURRENDER = "Surrender"
    INSURANCE = "Insurance"


@dataclass(frozen=True, slots=True)
class Card:
    rank: str
    suit: str = "S"

    def __post_init__(self) -> None:
        rank = self.rank.upper()
        suit = self.suit.upper()
        if rank == "T":
            rank = "10"
        if rank not in RANKS:
            raise ValueError(f"Unsupported rank: {self.rank}")
        if suit not in SUITS:
            raise ValueError(f"Unsupported suit: {self.suit}")
        object.__setattr__(self, "rank", rank)
        object.__setattr__(self, "suit", suit)

    @property
    def code(self) -> str:
        return f"{self.rank}{self.suit}"

    @property
    def blackjack_value(self) -> int:
        if self.rank == "A":
            return 11
        if self.rank in {"10", "J", "Q", "K"}:
            return 10
        return int(self.rank)

    @property
    def hi_lo_value(self) -> int:
        if self.rank in {"2", "3", "4", "5", "6"}:
            return 1
        if self.rank in {"10", "J", "Q", "K", "A"}:
            return -1
        return 0

    @classmethod
    def parse(cls, code: str) -> "Card":
        code = code.strip().upper()
        if len(code) < 2:
            raise ValueError(f"Invalid card code: {code}")
        suit = code[-1]
        rank = code[:-1]
        return cls(rank=rank, suit=suit)

@dataclass(slots=True)
class HandValue:
    total: int
    soft: bool


@dataclass(slots=True)
class GameState:
    dealer_cards: list[Card] = field(default_factory=list)
    player_hands: list[list[Card]] = field(default_factory=lambda: [[]])
    running_count: int = 0
    true_count: float = 0.0
    decks_remaining: float = 6.0
    seen_cards: int = 0

    @property
    def active_player_hand(self) -> list[Card]:
        if not self.player_hands:
            self.player_hands.append([])
        return self.player_hands[0]


@dataclass(frozen=True, slots=True)
class Advice:
    action: Action
    reason: str
    is_deviation: bool = False
    basic_action: Action | None = None


@dataclass(frozen=True, slots=True)
class BetAdvice:
    amount_rub: int
    true_count: float
    edge_pct: float
    bankroll_rub: int
    reason: str
    confidence: float = 1.0


def best_hand_value(cards: Iterable[Card]) -> HandValue:
    values = [card.blackjack_value for card in cards]
    total = sum(values)
    aces = sum(1 for card in cards if card.rank == "A")
    soft = aces > 0
    while total > 21 and aces:
        total -= 10
        aces -= 1
    soft = aces > 0
    return HandValue(total=total, soft=soft)


def dealer_upcard_value(card: Card) -> int:
    if card.rank == "A":
        return 11
    return min(card.blackjack_value, 10)


def is_pair(cards: list[Card]) -> bool:
    if len(cards) != 2:
        return False
    return min(cards[0].blackjack_value, 10) == min(cards[1].blackjack_value, 10)
