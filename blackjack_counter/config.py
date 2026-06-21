from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any


DEFAULT_CONFIG_PATH = Path("config/settings.json")


@dataclass(slots=True)
class RulesConfig:
    decks: int = 6
    dealer_hits_soft_17: bool = True
    double_after_split: bool = True
    late_surrender: bool = True
    blackjack_payout: float = 1.5


@dataclass(slots=True)
class BettingConfig:
    min_bet_rub: int = 100
    max_bet_rub: int = 5000
    chip_step_rub: int = 50
    kelly_fraction: float = 0.25
    base_edge_pct: float = -0.45
    edge_per_true_count_pct: float = 0.50
    variance_denominator: float = 1.3


@dataclass(slots=True)
class AppConfig:
    rules: RulesConfig = field(default_factory=RulesConfig)
    betting: BettingConfig = field(default_factory=BettingConfig)

    @classmethod
    def load(cls, path: Path = DEFAULT_CONFIG_PATH) -> "AppConfig":
        if not path.exists():
            return cls()
        raw = json.loads(path.read_text(encoding="utf-8"))
        return cls.from_dict(raw)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "AppConfig":
        return cls(
            rules=RulesConfig(**_known_fields(RulesConfig, raw.get("rules", {}))),
            betting=BettingConfig(**_known_fields(BettingConfig, raw.get("betting", {}))),
        )

    def save(self, path: Path = DEFAULT_CONFIG_PATH) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        data = asdict(self)
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _known_fields(config_type: type, raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        return {}
    allowed = {item.name for item in fields(config_type)}
    return {key: value for key, value in raw.items() if key in allowed}
