from __future__ import annotations

import ctypes
from pathlib import Path
from typing import Callable

import flet as ft

from .config import AppConfig, DEFAULT_CONFIG_PATH
from .counting import CardHistoryEvent, CardTracker
from .logging_utils import configure_logging
from .models import Action, Card
from .strategy import StrategyEngine


RANKS = ("2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A")
ZONE_LABELS = {"dealer": "DEALER", "player": "MY HAND", "other": "TABLE NOISE"}
HISTORY_ZONE_PREFIX = {"dealer": "D", "player": "ME", "other": "NOISE"}
END_ROUND_LABEL = "\u041a\u041e\u041d\u0415\u0426 \u0420\u0410\u0423\u041d\u0414\u0410"
FONT = "Courier New"


def _border(width: int | float, color: str) -> ft.Border:
    side = ft.BorderSide(width, color)
    return ft.Border(side, side, side, side)


def _padding(horizontal: int | float = 0, vertical: int | float = 0) -> ft.Padding:
    return ft.Padding(horizontal, vertical, horizontal, vertical)


def _align_center() -> ft.Alignment:
    return ft.Alignment(0, 0)


def _enable_dpi_awareness() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


class FletBlackjackApp:
    def __init__(self, page: ft.Page) -> None:
        self.page = page
        self.logger = configure_logging()
        self.config_path = DEFAULT_CONFIG_PATH
        self.config = AppConfig.load(self.config_path)
        self.tracker = CardTracker(total_decks=self.config.rules.decks)
        self.strategy = StrategyEngine(self.config.rules)
        self.dealer_hidden_cards = 0
        self.target_zone = "player"
        self.animation_phase = False
        self.closed = False

        self.colors = {
            "app_bg": "#06060A",
            "shell": "#0D0A14",
            "panel": "#171321",
            "panel_hot": "#25112A",
            "panel_2": "#211A31",
            "line": "#3C3156",
            "text": "#F7F3FF",
            "muted": "#AFA5C5",
            "dim": "#716985",
            "purple": "#A855F7",
            "violet": "#7C3AED",
            "pink": "#F472B6",
            "cyan": "#22D3EE",
            "green": "#4ADE80",
            "yellow": "#FACC15",
            "danger": "#FB3F68",
            "input": "#0B0912",
        }

        self.texts: dict[str, ft.Text] = {}
        self.fields: dict[str, ft.TextField] = {}
        self.target_buttons: dict[str, ft.Container] = {}
        self.heat_panels: list[ft.Container] = []
        self.metric_values: dict[str, ft.Text] = {}
        self.dealer_strip = ft.Row(spacing=8, scroll=ft.ScrollMode.AUTO)
        self.history_bars = ft.Row(spacing=4, scroll=ft.ScrollMode.AUTO)
        self.ramp_row = ft.Row(spacing=8, vertical_alignment=ft.CrossAxisAlignment.END)

        self._configure_page()
        self._build()
        self.logger.info("Aurora Flet manual blackjack console started")

    def _configure_page(self) -> None:
        self.page.title = "AURORA COUNT // Flet Manual Blackjack Console"
        self.page.theme_mode = ft.ThemeMode.DARK
        self.page.bgcolor = self.colors["app_bg"]
        self.page.padding = 0
        self.page.scroll = ft.ScrollMode.AUTO
        self.page.horizontal_alignment = ft.CrossAxisAlignment.STRETCH
        self.page.window.width = 1760
        self.page.window.height = 980
        self.page.window.min_width = 980
        self.page.window.min_height = 680

    def _build(self) -> None:
        main = ft.Column(
            controls=[
                self._topbar(),
                self._metrics(),
                self._rank_matrix(),
                self._dashboard(),
                self._bankroll_bar(),
            ],
            spacing=10,
        )

        shell = ft.Container(
            width=float("inf"),
            padding=10,
            bgcolor=self.colors["app_bg"],
            content=ft.Container(
                width=float("inf"),
                padding=12,
                bgcolor=self.colors["shell"],
                border=_border(1, "#2F2841"),
                border_radius=24,
                content=main,
            ),
        )
        self._refresh(update=False)
        self.page.add(shell)

    def _topbar(self) -> ft.Container:
        self.texts["heat"] = self._text("STEALTH MODE", size=12, color=self.colors["cyan"])
        self.texts["status"] = self._text("TARGET LOCKED // MY HAND", size=11, color=self.colors["muted"])
        return self._panel(
            "CONTROL ROOM",
            ft.Column(
                controls=[
                    ft.Row(
                        controls=[
                            self._text("BLACKJACK DECISION TERMINAL", size=23, color=self.colors["text"]),
                            self.texts["heat"],
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    self.texts["status"],
                ],
                spacing=8,
            ),
            hot=True,
        )

    def _metrics(self) -> ft.Row:
        metrics = [
            ("TRUE COUNT", "true_count", True),
            ("RUNNING", "running_count", False),
            ("EDGE", "edge", True),
            ("REC BET", "recommended_bet", True),
            ("DECKS", "decks_remaining", False),
            ("SEEN", "seen_cards", False),
        ]
        cards = [self._metric_card(label, key, hot) for label, key, hot in metrics]
        return ft.Row(
            controls=cards,
            spacing=10,
            run_spacing=10,
            wrap=True,
        )

    def _rank_matrix(self) -> ft.Container:
        dealer_target = self._target_button("dealer")
        player_target = self._target_button("player")
        hidden_button = self._button("DEALER HIDDEN +1", self.add_hidden_dealer_card, tone="ghost", width=360)
        dealer_target.width = 360
        player_target.width = 360
        target_row = ft.Row(
            controls=[dealer_target, player_target, hidden_button],
            spacing=8,
            run_spacing=8,
            wrap=True,
        )
        rank_buttons = []
        for rank in RANKS:
            button = self._button(rank, lambda rank=rank: self.add_card(rank), tone="purple", big=True, width=86)
            rank_buttons.append(button)
        rank_row = ft.Row(
            controls=rank_buttons,
            spacing=6,
            run_spacing=6,
            wrap=True,
        )
        return self._panel("CARD RANK MATRIX", ft.Column([target_row, rank_row], spacing=12))

    def _dashboard(self) -> ft.Column:
        self.texts["dealer_hand"] = self._text("CURRENT HAND: -", size=12, color=self.colors["cyan"])
        self.texts["dealer"] = self._text("-", size=26, color=self.colors["text"])
        dealer = self._panel(
            "DEALER BOARD",
            ft.Column([self.texts["dealer_hand"], self.texts["dealer"], self.dealer_strip], spacing=12),
            hot=True,
            width=410,
        )

        self.texts["player"] = self._text("-", size=24, color=self.colors["text"], max_lines=3)
        self.texts["advice"] = self._text("ENTER MY CARDS", size=24, color=self.colors["cyan"], max_lines=3)
        self.texts["deviation"] = self._text("", size=11, color=self.colors["yellow"], max_lines=3)
        mine = self._panel(
            "MY HAND / ACTION SURFACE",
            ft.Column([self.texts["player"], self.texts["advice"], self.texts["deviation"]], spacing=12),
            hot=True,
            width=410,
        )

        self.texts["recommended_bet"] = self._text("100 RUB", size=26, color=self.colors["pink"])
        self.texts["bet_reason"] = self._text("TC < +1 // BASE BET OR SIT OUT", size=11, color=self.colors["muted"], max_lines=3)
        bet = self._panel(
            "BETTING ENGINE",
            ft.Column([self.texts["recommended_bet"], self.texts["bet_reason"], self.ramp_row], spacing=12),
            hot=True,
            width=360,
        )

        self.texts["other"] = self._text("-", size=18, color=self.colors["text"], max_lines=3)
        noise = self._panel(
            "TABLE NOISE INPUT",
            ft.Column(
                controls=[
                    self._text("COUNTED INTO SHOE MEMORY. NOT USED FOR YOUR ACTION ADVICE.", size=11, color=self.colors["muted"], max_lines=2),
                    self.texts["other"],
                    self._mini_rank_grid("other"),
                ],
                spacing=10,
            ),
            width=410,
        )

        self.texts["history"] = self._text("-", size=12, color=self.colors["text"], max_lines=5)
        history = self._panel(
            "CARD HISTORY SINCE RESET",
            ft.Column(
                controls=[
                    self._text(
                        "Shoe memory. END ROUND clears only table cards; RESET DECK clears this history and the count.",
                        size=11,
                        color=self.colors["muted"],
                        max_lines=3,
                    ),
                    self.texts["history"],
                    self.history_bars,
                ],
                spacing=10,
            ),
            width=450,
        )

        controls = self._panel(
            "ROUND COMMANDS",
            ft.Column(
                controls=[
                    self._button("USE REC BET", self.use_recommended_bet, tone="cyan"),
                    ft.Row(
                        [self._button("WIN", lambda: self.apply_outcome("win"), tone="green", width=135), self._button("LOSE", lambda: self.apply_outcome("lose"), tone="danger", width=135)],
                        spacing=8,
                    ),
                    ft.Row(
                        [self._button("PUSH", lambda: self.apply_outcome("push"), tone="ghost", width=135), self._button("BLACKJACK", lambda: self.apply_outcome("blackjack"), tone="hot", width=135)],
                        spacing=8,
                    ),
                    self._button(END_ROUND_LABEL, self.end_round, tone="cyan"),
                    ft.Row(
                        [self._button("UNDO LAST", self.undo_last_card, tone="ghost", width=135), self._button("RESET DECK", self.reset_deck, tone="danger", width=135)],
                        spacing=8,
                    ),
                ],
                spacing=8,
            ),
            width=360,
        )

        return ft.Column(
            controls=[
                ft.Row(
                    [dealer, mine, bet],
                    spacing=12,
                    run_spacing=12,
                    wrap=True,
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                ),
                ft.Row(
                    [noise, history, controls],
                    spacing=12,
                    run_spacing=12,
                    wrap=True,
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                ),
            ],
            spacing=12,
        )

    def _bankroll_bar(self) -> ft.Container:
        controls = [
            self._entry("BALANCE", "balance", "10000", width=180),
            self._entry("BASE BET", "base_bet", str(self.config.betting.min_bet_rub), width=160),
            self._entry("CURRENT", "current_bet", str(self.config.betting.min_bet_rub), width=160),
            self._entry("MAX", "max_bet", str(self.config.betting.max_bet_rub), width=160),
            self._entry("STEP", "chip_step", str(self.config.betting.chip_step_rub), width=110),
            self._entry("DECKS", "decks", str(self.config.rules.decks), width=110),
            self._button("APPLY", self.apply_settings, tone="purple", width=160),
        ]
        return self._panel(
            "BANKROLL CONTROL",
            ft.Row(controls=controls, spacing=10, run_spacing=10, wrap=True, vertical_alignment=ft.CrossAxisAlignment.END),
        )

    def _panel(self, title: str, body: ft.Control, *, hot: bool = False, width: int | None = None) -> ft.Container:
        panel = ft.Container(
            width=width,
            bgcolor=self.colors["panel"],
            border=_border(1, self.colors["line"]),
            border_radius=18,
            padding=14,
            animate=ft.Animation(360, ft.AnimationCurve.EASE_IN_OUT),
            content=ft.Column(
                controls=[self._text(title, size=11, color=self.colors["muted"]), body],
                spacing=10,
            ),
        )
        if hot:
            self.heat_panels.append(panel)
        return panel

    def _metric_card(self, label: str, key: str, hot: bool) -> ft.Container:
        value = self._text("0", size=23, color=self.colors["text"])
        self.metric_values[key] = value
        return self._panel(label, value, hot=hot, width=210)

    def _button(
        self,
        text: str,
        command: Callable[[], None],
        *,
        tone: str = "purple",
        big: bool = False,
        width: int | None = None,
    ) -> ft.Container:
        palette = {
            "purple": ("#241832", self.colors["purple"]),
            "cyan": ("#0C2530", self.colors["cyan"]),
            "green": ("#0F2A1B", self.colors["green"]),
            "danger": ("#30101B", self.colors["danger"]),
            "hot": ("#321238", self.colors["pink"]),
            "ghost": ("#181420", self.colors["muted"]),
        }
        bg, fg = palette.get(tone, palette["purple"])
        return ft.Container(
            width=width,
            height=40 if big else 36,
            bgcolor=bg,
            border=_border(1, self.colors["line"]),
            border_radius=13,
            alignment=_align_center(),
            ink=True,
            on_click=lambda _event: command(),
            content=self._text(text, size=14 if big else 11, color=fg, text_align=ft.TextAlign.CENTER, max_lines=1),
        )

    def _target_button(self, zone: str) -> ft.Container:
        button = self._button(ZONE_LABELS[zone], lambda zone=zone: self.set_target(zone), tone="ghost")
        self.target_buttons[zone] = button
        return button

    def _mini_rank_grid(self, zone: str) -> ft.Row:
        buttons = []
        for rank in RANKS:
            button = self._button(rank, lambda rank=rank, zone=zone: self.add_card(rank, zone), tone="ghost")
            button.width = 58
            buttons.append(button)
        return ft.Row(
            controls=buttons,
            wrap=True,
            spacing=6,
            run_spacing=6,
        )

    def _entry(self, label: str, key: str, value: str, width: int | None = None) -> ft.Container:
        field = ft.TextField(
            value=value,
            height=42,
            text_size=13,
            text_style=ft.TextStyle(font_family=FONT, weight=ft.FontWeight.BOLD),
            color=self.colors["text"],
            bgcolor=self.colors["input"],
            border_color=self.colors["line"],
            focused_border_color=self.colors["cyan"],
            border_radius=10,
            content_padding=_padding(horizontal=10, vertical=8),
        )
        self.fields[key] = field
        return ft.Container(
            width=width,
            content=ft.Column([self._text(label, size=10, color=self.colors["muted"]), field], spacing=4),
        )

    def _text(
        self,
        value: str,
        *,
        size: int,
        color: str,
        max_lines: int | None = None,
        text_align: ft.TextAlign = ft.TextAlign.START,
    ) -> ft.Text:
        return ft.Text(
            value=value,
            size=size,
            color=color,
            font_family=FONT,
            weight=ft.FontWeight.BOLD,
            overflow=ft.TextOverflow.ELLIPSIS,
            max_lines=max_lines,
            text_align=text_align,
        )

    def set_target(self, zone: str) -> None:
        self.target_zone = zone
        self._update_target_buttons()
        self._set_status(f"TARGET LOCKED // {ZONE_LABELS[zone]}")
        self.page.update()

    def _update_target_buttons(self) -> None:
        for zone, button in self.target_buttons.items():
            selected = zone == self.target_zone
            button.bgcolor = "#2D1D46" if selected else "#181420"
            button.border = _border(1, self.colors["cyan"] if selected else self.colors["line"])
            if isinstance(button.content, ft.Text):
                button.content.color = self.colors["cyan"] if selected else self.colors["muted"]

    def add_card(self, rank: str, zone: str | None = None) -> None:
        target = zone or self.target_zone
        card = Card(rank, "S")
        self.tracker.add_manual_card(target, card)
        self.logger.info("Manual card added: zone=%s rank=%s", target, rank)
        self._set_status(f"CARD INJECTED // {rank} -> {ZONE_LABELS.get(target, target)}")
        self._refresh()

    def add_hidden_dealer_card(self) -> None:
        self.dealer_hidden_cards += 1
        self._set_status("DEALER HIDDEN CARD MARKED // NOT COUNTED")
        self._refresh()

    def undo_last_card(self) -> None:
        event = self.tracker.undo_last_card()
        if event is None:
            self._set_status("UNDO BUFFER EMPTY")
            self.page.update()
            return
        self._set_status(f"ROLLBACK // {event.card.rank} FROM {ZONE_LABELS.get(event.zone, event.zone)}")
        self._refresh()

    def end_round(self) -> None:
        self.tracker.clear_table()
        self.dealer_hidden_cards = 0
        self._set_status("ROUND PURGED // COUNT + HISTORY PRESERVED")
        self._refresh()

    def reset_deck(self) -> None:
        self.tracker.total_decks = max(1, self._int_from_field("decks", self.config.rules.decks))
        self.tracker.reset_shoe()
        self.dealer_hidden_cards = 0
        self._set_status("DECK RESET // MEMORY CLEARED")
        self._refresh()

    def apply_settings(self) -> None:
        base_bet = max(1, self._int_from_field("base_bet", self.config.betting.min_bet_rub))
        max_bet = max(base_bet, self._int_from_field("max_bet", self.config.betting.max_bet_rub))
        chip_step = max(1, self._int_from_field("chip_step", self.config.betting.chip_step_rub))
        decks = max(1, self._int_from_field("decks", self.config.rules.decks))
        self.config.betting.min_bet_rub = base_bet
        self.config.betting.max_bet_rub = max_bet
        self.config.betting.chip_step_rub = chip_step
        self.config.rules.decks = decks
        self.tracker.total_decks = decks
        self.strategy.rules = self.config.rules
        self.config.save(self.config_path)
        self.fields["base_bet"].value = str(base_bet)
        self.fields["max_bet"].value = str(max_bet)
        self.fields["chip_step"].value = str(chip_step)
        self.fields["decks"].value = str(decks)
        self._set_status("CONFIG APPLIED")
        self._refresh()

    def use_recommended_bet(self) -> None:
        amount = self._recommended_bet_amount()
        self.fields["current_bet"].value = str(amount)
        self._set_status(f"BET SYNCED // {amount} RUB")
        self.page.update()

    def apply_outcome(self, outcome: str) -> None:
        balance = self._int_from_field("balance", 0)
        bet = self._int_from_field("current_bet", self._recommended_bet_amount())
        delta = 0
        if outcome == "win":
            delta = bet
        elif outcome == "lose":
            delta = -bet
        elif outcome == "blackjack":
            delta = int(round(bet * self.config.rules.blackjack_payout))
        self.fields["balance"].value = str(max(0, balance + delta))
        self.end_round()
        self._set_status(f"{outcome.upper()} // BALANCE {'+' if delta >= 0 else ''}{delta} RUB // ROUND PURGED")
        self.page.update()

    def _refresh(self, *, update: bool = True) -> None:
        state = self.tracker.game_state()
        self.texts["dealer"].value = self._format_cards(state.dealer_cards)
        self.texts["player"].value = self._format_cards(state.active_player_hand)
        self.texts["other"].value = self._format_cards(self.tracker.current_zone_cards.get("other", []))
        self.texts["dealer_hand"].value = self._dealer_hand_text(state.dealer_cards)
        self.texts["history"].value = self._format_history(self.tracker.history)
        self.metric_values["running_count"].value = str(state.running_count)
        self.metric_values["true_count"].value = f"{int(state.true_count):+d}"
        self.metric_values["decks_remaining"].value = f"{state.decks_remaining:.2f}"
        self.metric_values["seen_cards"].value = str(state.seen_cards)
        self._refresh_advice()
        self._refresh_bet()
        self._refresh_signal_colors()
        self._draw_visuals()
        self._update_target_buttons()
        if update:
            self.page.update()

    def _refresh_advice(self) -> None:
        state = self.tracker.game_state()
        dealer_upcard = state.dealer_cards[0] if state.dealer_cards else None
        if not state.active_player_hand:
            self.texts["advice"].value = "ENTER MY CARDS"
            self.texts["deviation"].value = ""
            return
        if dealer_upcard is None:
            self.texts["advice"].value = "ENTER DEALER UPCARD"
            self.texts["deviation"].value = ""
            return
        advice = self.strategy.advise(state.active_player_hand, dealer_upcard, state.true_count)
        self.texts["advice"].value = advice.action.value.upper()
        deviation = advice.reason if advice.is_deviation else ""
        insurance = self.strategy.insurance_advice(dealer_upcard, state.true_count)
        if insurance and insurance.action == Action.INSURANCE:
            deviation = insurance.reason
        self.texts["deviation"].value = deviation.upper() if deviation else ""

    def _refresh_bet(self) -> None:
        state = self.tracker.game_state()
        amount = self._recommended_bet_amount()
        edge = self.config.betting.base_edge_pct + int(state.true_count) * self.config.betting.edge_per_true_count_pct
        self.metric_values["recommended_bet"].value = f"{amount} RUB"
        self.texts["recommended_bet"].value = f"{amount} RUB"
        self.metric_values["edge"].value = f"{edge:+.2f}%"
        tc = int(state.true_count)
        if tc < 1:
            reason = "TC < +1 // BASE BET OR SIT OUT"
        else:
            reason = f"TC {tc:+d} // {self._bet_units()} UNIT(S) X BASE BET"
        self.texts["bet_reason"].value = reason

    def _refresh_signal_colors(self) -> None:
        tc = int(self.tracker.game_state().true_count)
        if tc >= 4:
            self.texts["heat"].value = "ADVANTAGE MODE // HIGH COUNT"
        elif tc >= 1:
            self.texts["heat"].value = "POSITIVE SHOE"
        elif tc < 0:
            self.texts["heat"].value = "COLD SHOE"
        else:
            self.texts["heat"].value = "STEALTH MODE"

        color = self.colors["cyan"] if tc >= 1 else self.colors["muted"]
        if tc < 0:
            color = self.colors["danger"]
        if tc >= 4:
            color = self.colors["pink"]
        for key in ("true_count", "recommended_bet", "edge"):
            self.metric_values[key].color = color
        self._apply_heat()

    def _draw_visuals(self) -> None:
        dealer_cards = self.tracker.current_zone_cards.get("dealer", [])
        self.dealer_strip.controls = [self._card_chip(card.rank, self.colors["cyan"]) for card in dealer_cards[:12]]
        if self.dealer_hidden_cards:
            self.dealer_strip.controls.append(self._card_chip(f"H{self.dealer_hidden_cards}", self.colors["muted"]))

        events = self.tracker.history[-30:]
        if not events:
            self.history_bars.controls = [self._text("NO CARDS IN STREAM", size=10, color=self.colors["dim"])]
        else:
            bars = []
            for event in events:
                value = event.card.hi_lo_value
                color = self.colors["green"] if value > 0 else self.colors["danger"] if value < 0 else self.colors["muted"]
                bars.append(ft.Container(width=12, height=38, bgcolor=color, border_radius=5))
            self.history_bars.controls = bars

        units = self._bet_units()
        hot = int(self.tracker.game_state().true_count) >= 4
        self.ramp_row.controls = []
        for index in range(1, 9):
            color = self.colors["pink"] if index <= units and hot else self.colors["cyan"] if index <= units else "#302846"
            self.ramp_row.controls.append(
                ft.Column(
                    controls=[
                        ft.Container(width=28, height=12 + index * 5, bgcolor=color, border_radius=6),
                        self._text(str(index), size=8, color=self.colors["muted"], text_align=ft.TextAlign.CENTER),
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=4,
                )
            )

    def _card_chip(self, text: str, color: str) -> ft.Container:
        return ft.Container(
            width=42,
            height=38,
            alignment=_align_center(),
            bgcolor="#11101A",
            border=_border(1, color),
            border_radius=9,
            content=self._text(text, size=12, color=self.colors["text"], text_align=ft.TextAlign.CENTER),
        )

    def _apply_heat(self) -> None:
        tc = int(self.tracker.game_state().true_count)
        if tc >= 4:
            border = self.colors["pink"] if self.animation_phase else self.colors["cyan"]
            bg = self.colors["panel_hot"] if self.animation_phase else self.colors["panel"]
        else:
            border = self.colors["line"]
            bg = self.colors["panel"]
        for panel in self.heat_panels:
            panel.bgcolor = bg
            panel.border = _border(1, border)

    def _recommended_bet_amount(self) -> int:
        base = max(1, self._int_from_field("base_bet", self.config.betting.min_bet_rub))
        max_bet = max(base, self._int_from_field("max_bet", self.config.betting.max_bet_rub))
        step = max(1, self._int_from_field("chip_step", self.config.betting.chip_step_rub))
        raw = base * self._bet_units()
        rounded = (raw // step) * step
        return max(base, min(max_bet, rounded))

    def _bet_units(self) -> int:
        tc = int(self.tracker.game_state().true_count)
        if tc < 1:
            return 1
        return max(1, min(tc, 8))

    def _dealer_hand_text(self, cards: list[Card]) -> str:
        visible = self._format_cards(cards)
        hidden = f" + HIDDEN {self.dealer_hidden_cards}" if self.dealer_hidden_cards else ""
        if cards:
            return f"CURRENT HAND: {visible}{hidden}"
        return f"CURRENT HAND: -{hidden}"

    @staticmethod
    def _format_cards(cards: list[Card]) -> str:
        if not cards:
            return "-"
        return "  ".join(card.rank for card in cards)

    @staticmethod
    def _format_history(events: list[CardHistoryEvent]) -> str:
        if not events:
            return "-"
        parts = [f"{HISTORY_ZONE_PREFIX.get(event.zone, event.zone.upper())}:{event.card.rank}" for event in events[-72:]]
        return "  ".join(parts)

    def _int_from_field(self, key: str, fallback: int) -> int:
        try:
            return int(float(self.fields[key].value.replace(" ", "").replace(",", ".")))
        except (AttributeError, ValueError, KeyError):
            return fallback

    def _set_status(self, text: str) -> None:
        self.texts["status"].value = text
        self.logger.info(text)


def _main(page: ft.Page) -> None:
    Path("config").mkdir(exist_ok=True)
    FletBlackjackApp(page)


def main() -> None:
    _enable_dpi_awareness()
    ft.run(_main, view=ft.AppView.FLET_APP)
