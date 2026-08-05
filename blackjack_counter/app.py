from __future__ import annotations

import ctypes
from pathlib import Path
from typing import Callable

import flet as ft

from .config import AppConfig, DEFAULT_CONFIG_PATH
from .counting import CardHistoryEvent, CardTracker
from .logging_utils import configure_logging
from .models import Action, Card, best_hand_value
from .strategy import StrategyEngine


RANKS = ("2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A")
ZONE_LABELS = {"dealer": "DEALER", "player": "MY HAND", "other": "TABLE NOISE"}
HISTORY_ZONE_PREFIX = {"dealer": "D", "player": "ME", "other": "NOISE"}
END_ROUND_LABEL = "КОНЕЦ РАУНДА"
FONT_MONO = "Consolas"
FONT_SERIF = "Georgia"
SUIT_CYCLE = ("♠", "♥", "♦", "♣")  # spade heart diamond club
RED_SUITS = {"♥", "♦"}


def _hi_lo_tag(rank: str) -> str:
    value = Card(rank, "S").hi_lo_value
    if value > 0:
        return "+1"
    if value < 0:
        return "-1"
    return "0"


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
    """AURORA COUNT — noir & gold manual blackjack console."""

    def __init__(self, page: ft.Page) -> None:
        self.page = page
        self.logger = configure_logging()
        self.config_path = DEFAULT_CONFIG_PATH
        self.config = AppConfig.load(self.config_path)
        self.tracker = CardTracker(total_decks=self.config.rules.decks)
        self.strategy = StrategyEngine(self.config.rules)
        self.target_zone = "player"
        self.animation_phase = False
        self.closed = False

        # ------------------------------------------------------------------
        # Noir & Gold palette: near-black warm surfaces, classic gold accents,
        # champagne text, ivory card faces, emerald/crimson round signals.
        # ------------------------------------------------------------------
        self.colors = {
            "app_bg": "#040303",
            "shell": "#0B0906",
            "panel": "#13100A",
            "panel_2": "#1A150C",
            "panel_hot": "#221A08",
            "input": "#0D0B06",
            "line": "#372C15",
            "line_soft": "#261F10",
            "gold": "#D4AF37",
            "gold_hi": "#F6D97C",
            "gold_deep": "#9A7B24",
            "text": "#F4ECD4",
            "muted": "#B3A26B",
            "dim": "#756A48",
            "ivory": "#F1E8CE",
            "ink": "#161006",
            "green": "#46C97E",
            "danger": "#E2565E",
            "red_suit": "#B03A3A",
        }
        self.action_colors = {
            Action.HIT: self.colors["green"],
            Action.STAND: self.colors["gold"],
            Action.DOUBLE: self.colors["gold_hi"],
            Action.SPLIT: "#E8C864",
            Action.SURRENDER: self.colors["danger"],
            Action.INSURANCE: self.colors["gold_hi"],
        }

        self.texts: dict[str, ft.Text] = {}
        self.fields: dict[str, ft.TextField] = {}
        self.target_segments: dict[str, ft.Container] = {}
        self.target_texts: dict[str, ft.Text] = {}
        self.heat_panels: list[ft.Container] = []
        self.metric_values: dict[str, ft.Text] = {}
        self.heat_chip: ft.Container | None = None
        self.shoe_progress = ft.ProgressBar(
            value=0.0,
            color=self.colors["gold"],
            bgcolor=self.colors["line_soft"],
        )
        self.dealer_strip = ft.Row(spacing=6, wrap=True, run_spacing=6)
        self.player_strip = ft.Row(spacing=6, wrap=True, run_spacing=6)
        self.history_bars = ft.Row(spacing=3, scroll=ft.ScrollMode.AUTO)
        self.ramp_row = ft.Row(spacing=10, vertical_alignment=ft.CrossAxisAlignment.END)

        self._configure_page()
        self._build()
        self.logger.info("Aurora noir-gold blackjack console started")

    # ------------------------------------------------------------------
    # Page / layout
    # ------------------------------------------------------------------

    def _configure_page(self) -> None:
        self.page.title = "AURORA COUNT // Noir & Gold Blackjack Console"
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
            spacing=6,
        )

        felt = ft.Container(
            width=float("inf"),
            padding=12,
            border=_border(1, self.colors["line_soft"]),
            border_radius=20,
            gradient=ft.RadialGradient(
                center=ft.Alignment(0, -1.2),
                radius=1.6,
                colors=["#171208", self.colors["shell"], "#080604"],
            ),
            content=main,
        )
        # Art-deco double frame: thin outer gold hairline around the felt.
        shell = ft.Container(
            width=float("inf"),
            padding=10,
            bgcolor=self.colors["app_bg"],
            content=ft.Container(
                width=float("inf"),
                padding=4,
                border=_border(1, self.colors["gold_deep"]),
                border_radius=24,
                content=felt,
            ),
        )
        self._refresh(update=False)
        self.page.add(shell)

    def _topbar(self) -> ft.Container:
        self.texts["heat"] = self._text(
            "STEALTH MODE", size=12, color=self.colors["muted"], font=FONT_MONO
        )
        self.heat_chip = ft.Container(
            padding=_padding(horizontal=14, vertical=7),
            bgcolor="#171309",
            border=_border(1, self.colors["line"]),
            border_radius=999,
            animate=ft.Animation(360, ft.AnimationCurve.EASE_IN_OUT),
            content=self.texts["heat"],
        )
        self.texts["status"] = self._text(
            "TARGET LOCKED // MY HAND", size=10, color=self.colors["muted"]
        )

        wordmark = ft.Row(
            spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                self._text("♠", size=22, color=self.colors["gold_hi"], font=FONT_SERIF),
                ft.Text(
                    "AURORA COUNT",
                    size=24,
                    color=self.colors["gold_hi"],
                    font_family=FONT_SERIF,
                    weight=ft.FontWeight.BOLD,
                    style=ft.TextStyle(letter_spacing=6),
                ),
                self._text("♦", size=22, color=self.colors["red_suit"], font=FONT_SERIF),
            ],
        )
        subtitle = ft.Text(
            "NOIR & GOLD // MANUAL BLACKJACK CONSOLE",
            size=10,
            color=self.colors["dim"],
            font_family=FONT_MONO,
            weight=ft.FontWeight.BOLD,
            style=ft.TextStyle(letter_spacing=4),
        )
        rules_tag = self._text(
            "6D · H17 · DAS · LS · 3:2", size=10, color=self.colors["dim"]
        )

        body = ft.Column(
            spacing=6,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[wordmark, self.heat_chip],
                ),
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Row([subtitle, self.texts["status"]], spacing=18),
                        rules_tag,
                    ],
                ),
            ],
        )
        return self._panel("CONTROL ROOM", body, hot=True)

    def _metrics(self) -> ft.Row:
        metrics = [
            ("TRUE COUNT", "true_count", True, None),
            ("RUNNING", "running_count", False, None),
            ("EDGE", "edge", True, None),
            ("REC BET", "recommended_bet", True, None),
            ("DECKS LEFT", "decks_remaining", False, None),
            ("SHOE SEEN", "seen_cards", False, self.shoe_progress),
        ]
        cards = []
        for label, key, hot, extra in metrics:
            card = self._metric_card(label, key, hot, extra)
            card.expand = True
            cards.append(card)
        return ft.Row(controls=cards, spacing=10)

    def _rank_matrix(self) -> ft.Container:
        selector = self._target_selector()
        rank_buttons = [self._rank_button(rank) for rank in RANKS]
        rank_row = ft.Row(controls=rank_buttons, spacing=6, run_spacing=6, wrap=True)
        body = ft.Column(
            [selector, rank_row],
            spacing=10,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
        return self._panel("CARD RANK MATRIX", body)

    def _dashboard(self) -> ft.Column:
        self.texts["dealer_hand"] = self._text(
            "AWAITING UPCARD", size=12, color=self.colors["gold"]
        )
        dealer = self._panel(
            "DEALER BOARD",
            ft.Column([self.texts["dealer_hand"], self.dealer_strip], spacing=12),
            hot=True,
        )
        dealer.expand = 5

        self.texts["player"] = self._text("NO CARDS", size=12, color=self.colors["gold"])
        self.texts["advice"] = self._text(
            "ENTER MY CARDS", size=26, color=self.colors["muted"], max_lines=2
        )
        self.texts["deviation"] = self._text(
            "", size=11, color=self.colors["gold_hi"], max_lines=3
        )
        mine = self._panel(
            "MY HAND / ACTION SURFACE",
            ft.Column(
                [self.texts["player"], self.player_strip, self.texts["advice"], self.texts["deviation"]],
                spacing=10,
            ),
            hot=True,
        )
        mine.expand = 5

        self.texts["recommended_bet"] = self._text(
            "100 RUB", size=28, color=self.colors["gold_hi"]
        )
        self.texts["bet_reason"] = self._text(
            "TC < +1 // BASE BET OR SIT OUT", size=11, color=self.colors["muted"], max_lines=3
        )
        bet = self._panel(
            "BETTING ENGINE",
            ft.Column([self.texts["recommended_bet"], self.texts["bet_reason"], self.ramp_row], spacing=12),
            hot=True,
        )
        bet.expand = 4

        self.texts["other"] = self._text("-", size=16, color=self.colors["text"], max_lines=3)
        noise = self._panel(
            "TABLE NOISE INPUT",
            ft.Column(
                controls=[
                    self._text(
                        "COUNTED INTO SHOE MEMORY. NOT USED FOR YOUR ACTION ADVICE.",
                        size=10,
                        color=self.colors["dim"],
                        max_lines=2,
                    ),
                    self.texts["other"],
                    self._mini_rank_grid("other"),
                ],
                spacing=10,
            ),
        )
        noise.expand = 5

        self.texts["history"] = self._text("-", size=11, color=self.colors["muted"], max_lines=4)
        history = self._panel(
            "CARD HISTORY SINCE RESET",
            ft.Column(
                controls=[
                    ft.Row(
                        spacing=16,
                        controls=[
                            self._legend_dot(self.colors["green"], "LOW"),
                            self._legend_dot(self.colors["dim"], "NEUTRAL"),
                            self._legend_dot(self.colors["danger"], "HIGH"),
                        ],
                    ),
                    self.history_bars,
                    self.texts["history"],
                ],
                spacing=10,
            ),
        )
        history.expand = 5

        controls = self._panel(
            "ROUND COMMANDS",
            ft.Column(
                controls=[
                    self._button("USE REC BET", self.use_recommended_bet, tone="solid"),
                    ft.Row(
                        [
                            self._button("WIN", lambda: self.apply_outcome("win"), tone="green", expand=True),
                            self._button("LOSE", lambda: self.apply_outcome("lose"), tone="danger", expand=True),
                        ],
                        spacing=8,
                    ),
                    ft.Row(
                        [
                            self._button("PUSH", lambda: self.apply_outcome("push"), tone="ghost", expand=True),
                            self._button(
                                "BLACKJACK ♠",
                                lambda: self.apply_outcome("blackjack"),
                                tone="solid",
                                expand=True,
                            ),
                        ],
                        spacing=8,
                    ),
                    self._button(
                        END_ROUND_LABEL,
                        self.end_round,
                        tone="gold",
                        tooltip="Clears table cards only. Count and history stay.",
                    ),
                    ft.Row(
                        [
                            self._button("UNDO LAST", self.undo_last_card, tone="ghost", expand=True),
                            self._button(
                                "RESET DECK",
                                self.reset_deck,
                                tone="danger",
                                expand=True,
                                tooltip="New shoe: clears count, history and table.",
                            ),
                        ],
                        spacing=8,
                    ),
                ],
                spacing=8,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
        )
        controls.expand = 4

        return ft.Column(
            controls=[
                ft.Row(
                    [dealer, mine, bet],
                    spacing=10,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                ),
                ft.Row(
                    [noise, history, controls],
                    spacing=10,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                ),
            ],
            spacing=10,
        )

    def _bankroll_bar(self) -> ft.Container:
        controls = [
            self._entry("BALANCE", "balance", "10000", width=180),
            self._entry("BASE BET", "base_bet", str(self.config.betting.min_bet_rub), width=160),
            self._entry("CURRENT", "current_bet", str(self.config.betting.min_bet_rub), width=160),
            self._entry("MAX", "max_bet", str(self.config.betting.max_bet_rub), width=160),
            self._entry("STEP", "chip_step", str(self.config.betting.chip_step_rub), width=110),
            self._entry("DECKS", "decks", str(self.config.rules.decks), width=110),
            self._button("APPLY", self.apply_settings, tone="solid", width=160),
        ]
        return self._panel(
            "BANKROLL CONTROL",
            ft.Row(controls=controls, spacing=10, run_spacing=10, wrap=True, vertical_alignment=ft.CrossAxisAlignment.END),
        )

    # ------------------------------------------------------------------
    # Component factories
    # ------------------------------------------------------------------

    def _panel(self, title: str, body: ft.Control, *, hot: bool = False, width: int | None = None) -> ft.Container:
        header = ft.Row(
            spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                self._text("◆", size=9, color=self.colors["gold"]),
                ft.Text(
                    title,
                    size=10,
                    color=self.colors["muted"],
                    font_family=FONT_MONO,
                    weight=ft.FontWeight.BOLD,
                    style=ft.TextStyle(letter_spacing=3),
                ),
                ft.Container(height=1, bgcolor=self.colors["line_soft"], expand=True),
            ],
        )
        panel = ft.Container(
            width=width,
            bgcolor=self.colors["panel"],
            border=_border(1, self.colors["line"]),
            border_radius=16,
            padding=12,
            animate=ft.Animation(360, ft.AnimationCurve.EASE_IN_OUT),
            content=ft.Column(controls=[header, body], spacing=10),
        )
        if hot:
            self.heat_panels.append(panel)
        return panel

    def _metric_card(self, label: str, key: str, hot: bool, extra: ft.Control | None) -> ft.Container:
        value = self._text("0", size=22, color=self.colors["text"])
        self.metric_values[key] = value
        rows: list[ft.Control] = [
            ft.Container(
                height=2,
                border_radius=2,
                gradient=self._gold_gradient(),
            ),
            ft.Text(
                label,
                size=9,
                color=self.colors["dim"],
                font_family=FONT_MONO,
                weight=ft.FontWeight.BOLD,
                style=ft.TextStyle(letter_spacing=2),
            ),
            value,
        ]
        if extra is not None:
            rows.append(extra)
        panel = ft.Container(
            height=86,
            bgcolor=self.colors["panel"],
            border=_border(1, self.colors["line"]),
            border_radius=14,
            padding=_padding(horizontal=14, vertical=10),
            animate=ft.Animation(360, ft.AnimationCurve.EASE_IN_OUT),
            content=ft.Column(rows, spacing=5, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
        )
        if hot:
            self.heat_panels.append(panel)
        return panel

    def _gold_gradient(self, *, vertical: bool = False) -> ft.LinearGradient:
        begin = ft.Alignment(0, -1) if vertical else ft.Alignment(-1, 0)
        end = ft.Alignment(0, 1) if vertical else ft.Alignment(1, 0)
        return ft.LinearGradient(
            colors=[self.colors["gold_deep"], self.colors["gold"], self.colors["gold_hi"]],
            begin=begin,
            end=end,
        )

    def _button(
        self,
        text: str,
        command: Callable[[], None],
        *,
        tone: str = "gold",
        big: bool = False,
        width: int | None = None,
        expand: bool = False,
        tooltip: str | None = None,
    ) -> ft.Container:
        palette = {
            "gold": ("#1C1607", self.colors["gold_hi"], self.colors["line"]),
            "green": ("#0D2117", self.colors["green"], "#1E3A2B"),
            "danger": ("#2A0F12", "#F08A90", "#4A1B20"),
            "ghost": ("#151209", self.colors["muted"], self.colors["line_soft"]),
        }
        # NOTE: expand must stay None (not False) for buttons placed inside
        # wrap rows — Flutter forbids Flexible children inside Wrap.
        expand_value = True if expand else None
        if tone == "solid":
            button = ft.Container(
                width=width,
                height=40 if big else 36,
                gradient=self._gold_gradient(),
                border=_border(1, self.colors["gold_deep"]),
                border_radius=12,
                alignment=_align_center(),
                ink=True,
                expand=expand_value,
                tooltip=tooltip,
                on_click=lambda _event: command(),
                content=self._text(text, size=13 if big else 11, color=self.colors["ink"], text_align=ft.TextAlign.CENTER, max_lines=1),
            )
            return button
        bg, fg, line = palette.get(tone, palette["gold"])
        button = ft.Container(
            width=width,
            height=40 if big else 36,
            bgcolor=bg,
            border=_border(1, line),
            border_radius=12,
            alignment=_align_center(),
            ink=True,
            expand=expand_value,
            tooltip=tooltip,
            on_click=lambda _event: command(),
            content=self._text(text, size=13 if big else 11, color=fg, text_align=ft.TextAlign.CENTER, max_lines=1),
        )
        self._attach_hover(button, line, self.colors["gold"])
        return button

    def _rank_button(self, rank: str) -> ft.Container:
        tag = _hi_lo_tag(rank)
        tag_color = {
            "+1": self.colors["green"],
            "0": self.colors["dim"],
            "-1": self.colors["danger"],
        }[tag]
        button = ft.Container(
            width=116,
            height=52,
            bgcolor="#1C1607",
            border=_border(1, self.colors["line"]),
            border_radius=12,
            alignment=_align_center(),
            ink=True,
            on_click=lambda _event, rank=rank: self.add_card(rank),
            content=ft.Column(
                spacing=1,
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    self._text(rank, size=17, color=self.colors["gold_hi"], text_align=ft.TextAlign.CENTER),
                    self._text(tag, size=9, color=tag_color, text_align=ft.TextAlign.CENTER),
                ],
            ),
        )
        self._attach_hover(button, self.colors["line"], self.colors["gold"])
        return button

    def _attach_hover(self, button: ft.Container, idle_color: str, hover_color: str) -> None:
        def _on_hover(event: ft.Event) -> None:
            hovered = event.data in (True, "true")
            button.border = _border(1, hover_color if hovered else idle_color)
            try:
                button.update()
            except Exception:
                pass

        button.on_hover = _on_hover

    def _target_selector(self) -> ft.Container:
        segments = []
        for zone in ("dealer", "player"):
            text = self._text(
                ZONE_LABELS[zone], size=12, color=self.colors["muted"], text_align=ft.TextAlign.CENTER
            )
            self.target_texts[zone] = text
            segment = ft.Container(
                expand=True,
                height=40,
                border_radius=9,
                alignment=_align_center(),
                ink=True,
                animate=ft.Animation(200, ft.AnimationCurve.EASE_IN_OUT),
                on_click=lambda _event, zone=zone: self.set_target(zone),
                content=text,
            )
            self.target_segments[zone] = segment
            segments.append(segment)
        return ft.Container(
            padding=3,
            bgcolor=self.colors["input"],
            border=_border(1, self.colors["line"]),
            border_radius=12,
            content=ft.Row(segments, spacing=3),
        )

    def _mini_rank_grid(self, zone: str) -> ft.Row:
        buttons = []
        for rank in RANKS:
            button = self._button(rank, lambda rank=rank, zone=zone: self.add_card(rank, zone), tone="ghost")
            button.width = 52
            button.height = 32
            buttons.append(button)
        return ft.Row(controls=buttons, wrap=True, spacing=6, run_spacing=6)

    def _legend_dot(self, color: str, label: str) -> ft.Row:
        return ft.Row(
            spacing=6,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Container(width=8, height=8, bgcolor=color, border_radius=2),
                self._text(label, size=9, color=self.colors["dim"]),
            ],
        )

    def _entry(self, label: str, key: str, value: str, width: int | None = None) -> ft.Container:
        field = ft.TextField(
            value=value,
            height=42,
            text_size=13,
            text_style=ft.TextStyle(font_family=FONT_MONO, weight=ft.FontWeight.BOLD),
            color=self.colors["text"],
            bgcolor=self.colors["input"],
            border_color=self.colors["line"],
            focused_border_color=self.colors["gold"],
            cursor_color=self.colors["gold"],
            border_radius=10,
            content_padding=_padding(horizontal=10, vertical=8),
        )
        self.fields[key] = field
        return ft.Container(
            width=width,
            content=ft.Column(
                [
                    ft.Text(
                        label,
                        size=9,
                        color=self.colors["dim"],
                        font_family=FONT_MONO,
                        weight=ft.FontWeight.BOLD,
                        style=ft.TextStyle(letter_spacing=2),
                    ),
                    field,
                ],
                spacing=4,
            ),
        )

    def _text(
        self,
        value: str,
        *,
        size: int,
        color: str,
        max_lines: int | None = None,
        text_align: ft.TextAlign = ft.TextAlign.START,
        font: str = FONT_MONO,
    ) -> ft.Text:
        return ft.Text(
            value=value,
            size=size,
            color=color,
            font_family=font,
            weight=ft.FontWeight.BOLD,
            overflow=ft.TextOverflow.ELLIPSIS,
            max_lines=max_lines,
            text_align=text_align,
        )

    def _card_face(self, rank: str, index: int, *, upcard: bool = False) -> ft.Container:
        suit = SUIT_CYCLE[index % len(SUIT_CYCLE)]
        suit_color = self.colors["red_suit"] if suit in RED_SUITS else "#221A08"
        face = ft.Container(
            width=44,
            height=58,
            bgcolor=self.colors["ivory"],
            border=_border(2 if upcard else 1, self.colors["gold"] if upcard else "#C7B98F"),
            border_radius=8,
            alignment=_align_center(),
            content=ft.Column(
                spacing=0,
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Text(
                        rank,
                        size=16,
                        color="#221A08",
                        font_family=FONT_SERIF,
                        weight=ft.FontWeight.BOLD,
                        text_align=ft.TextAlign.CENTER,
                    ),
                    ft.Text(
                        suit,
                        size=13,
                        color=suit_color,
                        font_family=FONT_SERIF,
                        text_align=ft.TextAlign.CENTER,
                    ),
                ],
            ),
        )
        if upcard:
            face.shadow = ft.BoxShadow(
                blur_radius=14,
                spread_radius=0,
                color="#59D4AF37",
                offset=ft.Offset(0, 0),
            )
        return face

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------

    def set_target(self, zone: str) -> None:
        self.target_zone = zone
        self._update_target_buttons()
        self._set_status(f"TARGET LOCKED // {ZONE_LABELS[zone]}")
        self.page.update()

    def _update_target_buttons(self) -> None:
        for zone, segment in self.target_segments.items():
            selected = zone == self.target_zone
            segment.gradient = self._gold_gradient() if selected else None
            segment.bgcolor = None
            self.target_texts[zone].color = self.colors["ink"] if selected else self.colors["muted"]

    def add_card(self, rank: str, zone: str | None = None) -> None:
        target = zone or self.target_zone
        card = Card(rank, "S")
        self.tracker.add_manual_card(target, card)
        self.logger.info("Manual card added: zone=%s rank=%s", target, rank)
        self._set_status(f"CARD DEALT // {rank} -> {ZONE_LABELS.get(target, target)}")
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
        self._set_status("ROUND CLEARED // COUNT + HISTORY PRESERVED")
        self._refresh()

    def reset_deck(self) -> None:
        self.tracker.total_decks = max(1, self._int_from_field("decks", self.config.rules.decks))
        self.tracker.reset_shoe()
        self._set_status("FRESH SHOE // MEMORY CLEARED")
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
        self._set_status(f"{outcome.upper()} // BALANCE {'+' if delta >= 0 else ''}{delta} RUB // ROUND CLEARED")
        self.page.update()

    # ------------------------------------------------------------------
    # Refresh pipeline
    # ------------------------------------------------------------------

    def _refresh(self, *, update: bool = True) -> None:
        state = self.tracker.game_state()
        self.texts["other"].value = self._format_cards(self.tracker.current_zone_cards.get("other", []))
        self.texts["history"].value = self._format_history(self.tracker.history)
        self.metric_values["running_count"].value = f"{state.running_count:+d}" if state.running_count else "0"
        self.metric_values["true_count"].value = f"{int(state.true_count):+d}"
        self.metric_values["decks_remaining"].value = f"{state.decks_remaining:.2f}"
        self.metric_values["seen_cards"].value = str(state.seen_cards)
        total_cards = max(1, self.tracker.total_decks * 52)
        self.shoe_progress.value = min(1.0, state.seen_cards / total_cards)
        self._refresh_hands(state)
        self._refresh_advice()
        self._refresh_bet()
        self._refresh_signal_colors()
        self._draw_visuals()
        self._update_target_buttons()
        if update:
            self.page.update()

    def _refresh_hands(self, state) -> None:
        dealer_cards = state.dealer_cards
        self.dealer_strip.controls = [
            self._card_face(card.rank, index, upcard=index == 0)
            for index, card in enumerate(dealer_cards[:12])
        ]
        if dealer_cards:
            value = best_hand_value(dealer_cards)
            soft = "SOFT " if value.soft else ""
            self.texts["dealer_hand"].value = (
                f"UPCARD {dealer_cards[0].rank} // SHOWING {soft}{value.total}"
            )
        else:
            self.dealer_strip.controls = [self._empty_slot()]
            self.texts["dealer_hand"].value = "AWAITING UPCARD"

        player_cards = state.active_player_hand
        self.player_strip.controls = [
            self._card_face(card.rank, index + 1) for index, card in enumerate(player_cards[:12])
        ]
        if player_cards:
            value = best_hand_value(player_cards)
            label = f"{'SOFT' if value.soft else 'HARD'} {value.total}"
            if value.total > 21:
                label += " // BUST"
            elif value.total == 21 and len(player_cards) == 2:
                label += " // BLACKJACK ♠"
            self.texts["player"].value = label
        else:
            self.player_strip.controls = [self._empty_slot()]
            self.texts["player"].value = "NO CARDS"

    def _empty_slot(self) -> ft.Container:
        return ft.Container(
            width=44,
            height=58,
            border=_border(1, self.colors["line_soft"]),
            border_radius=8,
            alignment=_align_center(),
            content=self._text("?", size=14, color=self.colors["dim"], text_align=ft.TextAlign.CENTER),
        )

    def _refresh_advice(self) -> None:
        state = self.tracker.game_state()
        dealer_upcard = state.dealer_cards[0] if state.dealer_cards else None
        if not state.active_player_hand:
            self.texts["advice"].value = "ENTER MY CARDS"
            self.texts["advice"].color = self.colors["muted"]
            self.texts["deviation"].value = ""
            return
        if dealer_upcard is None:
            self.texts["advice"].value = "ENTER DEALER UPCARD"
            self.texts["advice"].color = self.colors["muted"]
            self.texts["deviation"].value = ""
            return
        advice = self.strategy.advise(state.active_player_hand, dealer_upcard, state.true_count)
        self.texts["advice"].value = advice.action.value.upper()
        self.texts["advice"].color = self.action_colors.get(advice.action, self.colors["gold"])
        deviation = advice.reason if advice.is_deviation else ""
        insurance = self.strategy.insurance_advice(dealer_upcard, state.true_count)
        if insurance and insurance.action == Action.INSURANCE:
            deviation = insurance.reason
        self.texts["deviation"].value = deviation.upper() if deviation else ""

    def _refresh_bet(self) -> None:
        state = self.tracker.game_state()
        amount = self._recommended_bet_amount()
        edge = self.config.betting.base_edge_pct + int(state.true_count) * self.config.betting.edge_per_true_count_pct
        self.metric_values["recommended_bet"].value = f"{amount}"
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
            heat_text, heat_color, chip_bg = "GOLDEN SHOE // MAX ADVANTAGE", self.colors["ink"], None
        elif tc >= 1:
            heat_text, heat_color, chip_bg = "POSITIVE SHOE", self.colors["gold_hi"], "#221A08"
        elif tc < 0:
            heat_text, heat_color, chip_bg = "COLD SHOE", self.colors["danger"], "#260D10"
        else:
            heat_text, heat_color, chip_bg = "STEALTH MODE", self.colors["muted"], "#171309"
        self.texts["heat"].value = heat_text
        self.texts["heat"].color = heat_color
        if self.heat_chip is not None:
            if tc >= 4:
                self.heat_chip.gradient = self._gold_gradient()
                self.heat_chip.bgcolor = None
                self.heat_chip.border = _border(1, self.colors["gold"])
            else:
                self.heat_chip.gradient = None
                self.heat_chip.bgcolor = chip_bg
                self.heat_chip.border = _border(1, self.colors["line"])

        value_color = self.colors["gold"] if tc >= 1 else self.colors["text"]
        if tc < 0:
            value_color = self.colors["danger"]
        if tc >= 4:
            value_color = self.colors["gold_hi"]
        for key in ("true_count", "recommended_bet", "edge"):
            self.metric_values[key].color = value_color
        self._apply_heat()

    def _draw_visuals(self) -> None:
        events = self.tracker.history[-40:]
        if not events:
            self.history_bars.controls = [self._text("NO CARDS IN STREAM", size=10, color=self.colors["dim"])]
        else:
            bars = []
            for event in events:
                value = event.card.hi_lo_value
                color = (
                    self.colors["green"]
                    if value > 0
                    else self.colors["danger"] if value < 0 else self.colors["dim"]
                )
                bars.append(ft.Container(width=10, height=34, bgcolor=color, border_radius=4))
            self.history_bars.controls = bars

        units = self._bet_units()
        hot = int(self.tracker.game_state().true_count) >= 4
        self.ramp_row.controls = []
        for index in range(1, 9):
            active = index <= units
            coins = []
            for _coin in range(index):
                coin = ft.Container(width=30, height=6, border_radius=3)
                if active:
                    coin.gradient = self._gold_gradient()
                    if hot:
                        coin.border = _border(1, self.colors["gold_hi"])
                else:
                    coin.bgcolor = "#241D0E"
                coins.append(coin)
            label_color = self.colors["gold_hi"] if index == units else self.colors["dim"]
            self.ramp_row.controls.append(
                ft.Column(
                    controls=[
                        ft.Column(coins, spacing=2, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                        self._text(str(index), size=9, color=label_color, text_align=ft.TextAlign.CENTER),
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=4,
                )
            )

    def _apply_heat(self) -> None:
        tc = int(self.tracker.game_state().true_count)
        if tc >= 4:
            border = self.colors["gold"]
            bg = self.colors["panel_hot"]
            shadow = ft.BoxShadow(
                blur_radius=22,
                spread_radius=0,
                color="#40D4AF37",
                offset=ft.Offset(0, 0),
            )
        else:
            border = self.colors["line"]
            bg = self.colors["panel"]
            shadow = None
        for panel in self.heat_panels:
            panel.bgcolor = bg
            panel.border = _border(1, border)
            panel.shadow = shadow

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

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
