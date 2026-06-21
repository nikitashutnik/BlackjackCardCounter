from __future__ import annotations

import math
from dataclasses import dataclass

from .config import BettingConfig
from .models import BetAdvice


def floor_to_step(amount: float, step: int) -> int:
    if step <= 0:
        return int(amount)
    return int(math.floor(amount / step) * step)


@dataclass(slots=True)
class BetAdvisor:
    config: BettingConfig
    last_advice: BetAdvice | None = None

    def estimate_edge_pct(self, true_count: float) -> float:
        return self.config.base_edge_pct + true_count * self.config.edge_per_true_count_pct

    def recommend(
        self,
        bankroll_rub: int,
        true_count: float,
    ) -> BetAdvice:
        edge_pct = self.estimate_edge_pct(true_count)
        confidence = 1.0

        if bankroll_rub <= 0:
            advice = BetAdvice(
                amount_rub=0,
                true_count=true_count,
                edge_pct=edge_pct,
                bankroll_rub=bankroll_rub,
                reason="No bankroll value available.",
                confidence=confidence,
            )
            self.last_advice = advice
            return advice

        if true_count < 1:
            advice = BetAdvice(
                amount_rub=self.config.min_bet_rub,
                true_count=true_count,
                edge_pct=edge_pct,
                bankroll_rub=bankroll_rub,
                reason="True count below 1: sit out if allowed, otherwise bet table minimum.",
                confidence=confidence,
            )
            self.last_advice = advice
            return advice

        positive_edge = max(edge_pct, 0.0) / 100.0
        raw_bet = (
            bankroll_rub
            * positive_edge
            / self.config.variance_denominator
            * self.config.kelly_fraction
        )
        rounded = floor_to_step(raw_bet, self.config.chip_step_rub)
        clamped = max(self.config.min_bet_rub, min(rounded, self.config.max_bet_rub))
        advice = BetAdvice(
            amount_rub=clamped,
            true_count=true_count,
            edge_pct=edge_pct,
            bankroll_rub=bankroll_rub,
            reason="Conservative 25% Kelly ramp, rounded to chip step and clamped to table limits.",
            confidence=confidence,
        )
        self.last_advice = advice
        return advice
