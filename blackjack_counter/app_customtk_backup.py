from __future__ import annotations

import ctypes
import tkinter as tk
from pathlib import Path
from typing import Callable

import customtkinter as ctk

from .config import AppConfig, DEFAULT_CONFIG_PATH
from .counting import CardHistoryEvent, CardTracker
from .logging_utils import configure_logging
from .models import Action, Card
from .strategy import StrategyEngine


RANKS = ("2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A")
ZONE_LABELS = {
    "dealer": "DEALER",
    "player": "MY HAND",
    "other": "TABLE NOISE",
}
HISTORY_ZONE_PREFIX = {"dealer": "D", "player": "ME", "other": "NOISE"}
END_ROUND_LABEL = "\u041a\u041e\u041d\u0415\u0426 \u0420\u0410\u0423\u041d\u0414\u0410"


def _enable_dpi_awareness() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


class BlackjackCounterApp:
    def __init__(self, root: ctk.CTk) -> None:
        self.root = root
        self.root.title("AURORA COUNT // Manual Blackjack Console")
        self.root.geometry("1420x860")
        self.root.minsize(1180, 740)

        self.logger = configure_logging()
        self.config_path = DEFAULT_CONFIG_PATH
        self.config = AppConfig.load(self.config_path)
        self.tracker = CardTracker(total_decks=self.config.rules.decks)
        self.strategy = StrategyEngine(self.config.rules)
        self.dealer_hidden_cards = 0
        self.target_var = tk.StringVar(value="player")
        self.target_buttons: dict[str, ctk.CTkButton] = {}
        self.metric_value_labels: dict[str, ctk.CTkLabel] = {}
        self.heat_frames: list[ctk.CTkFrame] = []
        self.animation_phase = 0
        self.animation_job: str | None = None

        self.font = "Courier New"
        self.colors = {
            "app_bg": "#07070d",
            "shell": "#0d0b14",
            "sidebar": "#130f1d",
            "panel": "#171321",
            "panel_2": "#211a31",
            "panel_3": "#2b2141",
            "panel_hot": "#241128",
            "line": "#3a2d52",
            "line_hot": "#a855f7",
            "text": "#f6f3ff",
            "muted": "#aaa2bd",
            "dim": "#6f6682",
            "purple": "#a855f7",
            "violet": "#7c3aed",
            "pink": "#f472b6",
            "cyan": "#22d3ee",
            "green": "#4ade80",
            "yellow": "#facc15",
            "danger": "#fb3f68",
            "input": "#0b0912",
        }
        self.vars: dict[str, tk.StringVar] = {
            "dealer": tk.StringVar(value="-"),
            "dealer_hand": tk.StringVar(value="CURRENT HAND: -"),
            "player": tk.StringVar(value="-"),
            "other": tk.StringVar(value="-"),
            "history": tk.StringVar(value="-"),
            "running_count": tk.StringVar(value="0"),
            "true_count": tk.StringVar(value="+0"),
            "decks_remaining": tk.StringVar(value=f"{self.config.rules.decks:.2f}"),
            "seen_cards": tk.StringVar(value="0"),
            "advice": tk.StringVar(value="ADD CARDS"),
            "deviation": tk.StringVar(value=""),
            "recommended_bet": tk.StringVar(value="100 RUB"),
            "bet_reason": tk.StringVar(value="TC < +1 // BASE BET OR SIT OUT"),
            "edge": tk.StringVar(value="-0.45%"),
            "balance": tk.StringVar(value="10000"),
            "base_bet": tk.StringVar(value=str(self.config.betting.min_bet_rub)),
            "current_bet": tk.StringVar(value=str(self.config.betting.min_bet_rub)),
            "max_bet": tk.StringVar(value=str(self.config.betting.max_bet_rub)),
            "chip_step": tk.StringVar(value=str(self.config.betting.chip_step_rub)),
            "decks": tk.StringVar(value=str(self.config.rules.decks)),
            "status": tk.StringVar(value="TARGET LOCKED // MY HAND"),
            "heat": tk.StringVar(value="STEALTH MODE"),
        }

        self.root.configure(fg_color=self.colors["app_bg"])
        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.bind("<Control-z>", lambda _event: self.undo_last_card())
        self.root.bind("<Return>", lambda _event: self.end_round())
        self._refresh()
        self._animate()
        self.logger.info("Aurora customtkinter manual blackjack console started")

    def _build_ui(self) -> None:
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        shell = ctk.CTkFrame(
            self.root,
            fg_color=self.colors["shell"],
            corner_radius=24,
            border_width=1,
            border_color="#2e2641",
        )
        shell.grid(row=0, column=0, sticky="nsew", padx=16, pady=16)
        shell.columnconfigure(0, weight=0, minsize=190)
        shell.columnconfigure(1, weight=1)
        shell.rowconfigure(0, weight=1)

        self._build_sidebar(shell)

        main = ctk.CTkFrame(shell, fg_color="transparent", corner_radius=0)
        main.grid(row=0, column=1, sticky="nsew", padx=(12, 12), pady=12)
        main.columnconfigure(0, weight=1)
        main.rowconfigure(3, weight=1)

        self._build_topbar(main)
        self._build_metrics(main)
        self._build_rank_matrix(main)
        self._build_dashboard(main)
        self._build_command_bar(main)

    def _build_sidebar(self, parent: ctk.CTkFrame) -> None:
        side = ctk.CTkFrame(parent, fg_color=self.colors["sidebar"], corner_radius=20)
        side.grid(row=0, column=0, sticky="nsew", padx=(12, 0), pady=12)
        side.columnconfigure(0, weight=1)
        side.rowconfigure(8, weight=1)

        ctk.CTkLabel(side, text="AURORA", text_color=self.colors["text"], font=self._font(23)).grid(
            row=0, column=0, sticky="w", padx=18, pady=(18, 0)
        )
        ctk.CTkLabel(side, text="COUNT // 2026", text_color=self.colors["muted"], font=self._font(11)).grid(
            row=1, column=0, sticky="w", padx=18, pady=(0, 18)
        )

        for row, text in enumerate(("DASHBOARD", "COUNT", "BET RAMP", "STRATEGY", "MANUAL"), start=2):
            ctk.CTkButton(
                side,
                text=text,
                command=lambda: None,
                anchor="w",
                fg_color="#1d172b",
                hover_color="#2a2040",
                text_color=self.colors["muted"],
                corner_radius=12,
                height=36,
                font=self._font(12),
            ).grid(row=row, column=0, sticky="ew", padx=14, pady=4)

        self._side_stat(side, "MODE", "MANUAL ONLY").grid(row=9, column=0, sticky="ew", padx=16, pady=(14, 4))
        self._side_stat(side, "RULES", "6D H17 DAS LS").grid(row=10, column=0, sticky="ew", padx=16, pady=4)
        self._button(side, "RESET DECK", self.reset_deck, tone="danger").grid(
            row=11, column=0, sticky="ew", padx=14, pady=(14, 18)
        )

    def _build_topbar(self, parent: ctk.CTkFrame) -> None:
        top = self._panel(parent, "CONTROL ROOM", hot=True)
        top.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        top.columnconfigure(0, weight=1)
        top.columnconfigure(1, weight=0)

        ctk.CTkLabel(
            top,
            text="BLACKJACK DECISION TERMINAL",
            text_color=self.colors["text"],
            font=self._font(25),
        ).grid(row=1, column=0, sticky="w", padx=16, pady=(0, 0))
        ctk.CTkLabel(
            top,
            textvariable=self.vars["heat"],
            text_color=self.colors["cyan"],
            font=self._font(12),
        ).grid(row=1, column=1, sticky="e", padx=16)
        ctk.CTkLabel(
            top,
            textvariable=self.vars["status"],
            text_color=self.colors["muted"],
            font=self._font(11),
        ).grid(row=2, column=0, columnspan=2, sticky="ew", padx=16, pady=(6, 4))

    def _build_metrics(self, parent: ctk.CTkFrame) -> None:
        metrics = ctk.CTkFrame(parent, fg_color="transparent", corner_radius=0)
        metrics.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        for index in range(6):
            metrics.columnconfigure(index, weight=1)
        self._metric_card(metrics, "TRUE COUNT", "true_count", 0, hot=True)
        self._metric_card(metrics, "RUNNING", "running_count", 1)
        self._metric_card(metrics, "EDGE", "edge", 2, hot=True)
        self._metric_card(metrics, "REC BET", "recommended_bet", 3, hot=True)
        self._metric_card(metrics, "DECKS", "decks_remaining", 4)
        self._metric_card(metrics, "SEEN", "seen_cards", 5)

    def _build_rank_matrix(self, parent: ctk.CTkFrame) -> None:
        rank_card = self._panel(parent, "CARD RANK MATRIX")
        rank_card.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        rank_card.columnconfigure(0, weight=1)

        targets = ctk.CTkFrame(rank_card, fg_color="transparent", corner_radius=0)
        targets.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 10))
        for column in range(3):
            targets.columnconfigure(column, weight=1)
        self._target_button(targets, "dealer", 0)
        self._target_button(targets, "player", 1)
        self._button(targets, "DEALER HIDDEN +1", self.add_hidden_dealer_card, tone="ghost").grid(
            row=0, column=2, sticky="ew", padx=4
        )

        ranks = ctk.CTkFrame(rank_card, fg_color="transparent", corner_radius=0)
        ranks.grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 4))
        for index, rank in enumerate(RANKS):
            ranks.columnconfigure(index, weight=1)
            self._button(ranks, rank, lambda value=rank: self.add_card(value), tone="purple", big=True).grid(
                row=0,
                column=index,
                sticky="ew",
                padx=3,
            )

    def _build_dashboard(self, parent: ctk.CTkFrame) -> None:
        board = ctk.CTkFrame(parent, fg_color="transparent", corner_radius=0)
        board.grid(row=3, column=0, sticky="nsew")
        board.columnconfigure(0, weight=5)
        board.columnconfigure(1, weight=4)
        board.columnconfigure(2, weight=3)
        board.rowconfigure(0, weight=1)
        board.rowconfigure(1, weight=1)

        dealer = self._panel(board, "DEALER BOARD", hot=True)
        dealer.grid(row=0, column=0, sticky="nsew", padx=(0, 10), pady=(0, 10))
        dealer.columnconfigure(0, weight=1)
        ctk.CTkLabel(dealer, textvariable=self.vars["dealer_hand"], text_color=self.colors["cyan"], font=self._font(12)).grid(
            row=1, column=0, sticky="w", padx=16
        )
        ctk.CTkLabel(dealer, textvariable=self.vars["dealer"], text_color=self.colors["text"], font=self._font(30)).grid(
            row=2, column=0, sticky="w", padx=16, pady=(8, 0)
        )
        self.dealer_canvas = tk.Canvas(dealer, height=60, bg=self.colors["panel"], highlightthickness=0)
        self.dealer_canvas.grid(row=3, column=0, sticky="ew", padx=16, pady=(12, 14))

        mine = self._panel(board, "MY HAND / ACTION SURFACE", hot=True)
        mine.grid(row=0, column=1, sticky="nsew", padx=(0, 10), pady=(0, 10))
        mine.columnconfigure(0, weight=1)
        ctk.CTkLabel(
            mine,
            textvariable=self.vars["player"],
            text_color=self.colors["text"],
            font=self._font(28),
            wraplength=390,
            justify="left",
        ).grid(row=1, column=0, sticky="w", padx=16)
        ctk.CTkLabel(
            mine,
            textvariable=self.vars["advice"],
            text_color=self.colors["cyan"],
            font=self._font(27),
            wraplength=390,
            justify="left",
        ).grid(row=2, column=0, sticky="w", padx=16, pady=(12, 0))
        ctk.CTkLabel(
            mine,
            textvariable=self.vars["deviation"],
            text_color=self.colors["yellow"],
            font=self._font(11),
            wraplength=390,
            justify="left",
        ).grid(row=3, column=0, sticky="w", padx=16, pady=(8, 14))

        bet = self._panel(board, "BETTING ENGINE", hot=True)
        bet.grid(row=0, column=2, sticky="nsew", pady=(0, 10))
        bet.columnconfigure(0, weight=1)
        ctk.CTkLabel(bet, textvariable=self.vars["recommended_bet"], text_color=self.colors["pink"], font=self._font(30)).grid(
            row=1, column=0, sticky="w", padx=16
        )
        ctk.CTkLabel(
            bet,
            textvariable=self.vars["bet_reason"],
            text_color=self.colors["muted"],
            font=self._font(11),
            wraplength=300,
            justify="left",
        ).grid(row=2, column=0, sticky="w", padx=16, pady=(8, 0))
        self.ramp_canvas = tk.Canvas(bet, height=104, bg=self.colors["panel"], highlightthickness=0)
        self.ramp_canvas.grid(row=3, column=0, sticky="ew", padx=16, pady=(12, 14))

        noise = self._panel(board, "TABLE NOISE INPUT")
        noise.grid(row=1, column=0, sticky="nsew", padx=(0, 10))
        noise.columnconfigure(0, weight=1)
        ctk.CTkLabel(
            noise,
            text="TABLE NOISE: COUNTED, NOT USED FOR YOUR ACTION",
            text_color=self.colors["muted"],
            font=self._font(11),
        ).grid(row=1, column=0, sticky="w", padx=16)
        ctk.CTkLabel(
            noise,
            textvariable=self.vars["other"],
            text_color=self.colors["text"],
            font=self._font(18),
            wraplength=470,
            justify="left",
        ).grid(row=2, column=0, sticky="nw", padx=16, pady=(8, 8))
        self._mini_rank_grid(noise, "other").grid(row=3, column=0, sticky="sew", padx=16, pady=(4, 14))

        history = self._panel(board, "CARD HISTORY SINCE RESET")
        history.grid(row=1, column=1, sticky="nsew", padx=(0, 10))
        history.columnconfigure(0, weight=1)
        ctk.CTkLabel(
            history,
            text="This stream is the shoe memory. END ROUND clears the board; RESET DECK clears this.",
            text_color=self.colors["muted"],
            font=self._font(11),
            wraplength=420,
            justify="left",
        ).grid(row=1, column=0, sticky="w", padx=16)
        ctk.CTkLabel(
            history,
            textvariable=self.vars["history"],
            text_color=self.colors["text"],
            font=self._font(12),
            wraplength=420,
            justify="left",
        ).grid(row=2, column=0, sticky="nw", padx=16, pady=(8, 0))
        self.history_canvas = tk.Canvas(history, height=58, bg=self.colors["panel"], highlightthickness=0)
        self.history_canvas.grid(row=3, column=0, sticky="ew", padx=16, pady=(12, 14))

        controls = self._panel(board, "ROUND COMMANDS")
        controls.grid(row=1, column=2, sticky="nsew")
        controls.columnconfigure((0, 1), weight=1)
        self._button(controls, "USE REC BET", self.use_recommended_bet, tone="cyan").grid(
            row=1, column=0, columnspan=2, sticky="ew", padx=16, pady=(0, 6)
        )
        self._button(controls, "WIN", lambda: self.apply_outcome("win"), tone="green").grid(
            row=2, column=0, sticky="ew", padx=(16, 4), pady=4
        )
        self._button(controls, "LOSE", lambda: self.apply_outcome("lose"), tone="danger").grid(
            row=2, column=1, sticky="ew", padx=(4, 16), pady=4
        )
        self._button(controls, "PUSH", lambda: self.apply_outcome("push"), tone="ghost").grid(
            row=3, column=0, sticky="ew", padx=(16, 4), pady=4
        )
        self._button(controls, "BLACKJACK", lambda: self.apply_outcome("blackjack"), tone="hot").grid(
            row=3, column=1, sticky="ew", padx=(4, 16), pady=4
        )
        self._button(controls, END_ROUND_LABEL, self.end_round, tone="cyan").grid(
            row=4, column=0, columnspan=2, sticky="ew", padx=16, pady=(10, 4)
        )
        self._button(controls, "UNDO LAST", self.undo_last_card, tone="ghost").grid(
            row=5, column=0, sticky="ew", padx=(16, 4), pady=(4, 16)
        )
        self._button(controls, "RESET DECK", self.reset_deck, tone="danger").grid(
            row=5, column=1, sticky="ew", padx=(4, 16), pady=(4, 16)
        )

    def _build_command_bar(self, parent: ctk.CTkFrame) -> None:
        bar = self._panel(parent, "BANKROLL CONTROL")
        bar.grid(row=4, column=0, sticky="ew", pady=(10, 0))
        for column in range(7):
            bar.columnconfigure(column, weight=1)
        self._entry(bar, "BALANCE", "balance", 0)
        self._entry(bar, "BASE BET", "base_bet", 1)
        self._entry(bar, "CURRENT", "current_bet", 2)
        self._entry(bar, "MAX", "max_bet", 3)
        self._entry(bar, "STEP", "chip_step", 4)
        self._entry(bar, "DECKS", "decks", 5)
        self._button(bar, "APPLY", self.apply_settings, tone="purple").grid(
            row=2, column=6, sticky="ew", padx=(6, 16), pady=(0, 16)
        )

    def _panel(self, parent: ctk.CTkFrame, title: str, *, hot: bool = False) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(
            parent,
            fg_color=self.colors["panel"],
            corner_radius=18,
            border_width=1,
            border_color=self.colors["line"],
        )
        ctk.CTkLabel(
            frame,
            text=title,
            text_color=self.colors["muted"],
            font=self._font(11),
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(12, 10))
        if hot:
            self.heat_frames.append(frame)
        return frame

    def _metric_card(self, parent: ctk.CTkFrame, label: str, key: str, column: int, *, hot: bool = False) -> None:
        frame = self._panel(parent, label, hot=hot)
        frame.grid(row=0, column=column, sticky="ew", padx=(0 if column == 0 else 8, 0))
        value = ctk.CTkLabel(frame, textvariable=self.vars[key], text_color=self.colors["text"], font=self._font(25))
        value.grid(row=1, column=0, sticky="w", padx=16, pady=(0, 16))
        self.metric_value_labels[key] = value

    def _button(
        self,
        parent: ctk.CTkFrame,
        text: str,
        command: Callable[[], None],
        *,
        tone: str = "purple",
        big: bool = False,
    ) -> ctk.CTkButton:
        palette = {
            "purple": ("#241832", "#35204f", self.colors["purple"]),
            "cyan": ("#0c2530", "#123846", self.colors["cyan"]),
            "green": ("#0f2a1b", "#17402a", self.colors["green"]),
            "danger": ("#30101b", "#461827", self.colors["danger"]),
            "hot": ("#321238", "#4a1b55", self.colors["pink"]),
            "ghost": ("#181420", "#282039", self.colors["muted"]),
        }
        bg, hover, fg = palette.get(tone, palette["purple"])
        return ctk.CTkButton(
            parent,
            text=text,
            command=command,
            fg_color=bg,
            hover_color=hover,
            text_color=fg,
            border_width=1,
            border_color=self.colors["line"],
            corner_radius=13,
            height=44 if big else 38,
            font=self._font(15 if big else 12),
        )

    def _side_stat(self, parent: ctk.CTkFrame, label: str, value: str) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(parent, fg_color="transparent", corner_radius=0)
        ctk.CTkLabel(frame, text=label, text_color=self.colors["dim"], font=self._font(10)).pack(anchor="w")
        ctk.CTkLabel(frame, text=value, text_color=self.colors["text"], font=self._font(12)).pack(anchor="w")
        return frame

    def _target_button(self, parent: ctk.CTkFrame, zone: str, column: int) -> None:
        button = self._button(parent, ZONE_LABELS[zone], lambda value=zone: self.set_target(value), tone="ghost")
        button.grid(row=0, column=column, sticky="ew", padx=4)
        self.target_buttons[zone] = button

    def _mini_rank_grid(self, parent: ctk.CTkFrame, zone: str) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(parent, fg_color="transparent", corner_radius=0)
        for index, rank in enumerate(RANKS):
            frame.columnconfigure(index % 7, weight=1)
            self._button(frame, rank, lambda value=rank, target=zone: self.add_card(value, target), tone="ghost").grid(
                row=index // 7,
                column=index % 7,
                sticky="ew",
                padx=3,
                pady=3,
            )
        return frame

    def _entry(self, parent: ctk.CTkFrame, label: str, key: str, column: int) -> None:
        ctk.CTkLabel(parent, text=label, text_color=self.colors["muted"], font=self._font(10)).grid(
            row=1, column=column, sticky="w", padx=(16 if column == 0 else 6, 6), pady=(0, 4)
        )
        ctk.CTkEntry(
            parent,
            textvariable=self.vars[key],
            fg_color=self.colors["input"],
            text_color=self.colors["text"],
            border_color=self.colors["line"],
            corner_radius=10,
            height=34,
            font=self._font(12),
        ).grid(row=2, column=column, sticky="ew", padx=(16 if column == 0 else 6, 6), pady=(0, 16))

    def _font(self, size: int) -> tuple[str, int, str]:
        return (self.font, size, "bold")

    def set_target(self, zone: str) -> None:
        self.target_var.set(zone)
        self._update_target_buttons()
        self._set_status(f"TARGET LOCKED // {ZONE_LABELS[zone]}")

    def _update_target_buttons(self) -> None:
        target = self.target_var.get()
        for zone, button in self.target_buttons.items():
            if zone == target:
                button.configure(fg_color="#2d1d46", text_color=self.colors["cyan"], border_color=self.colors["cyan"])
            else:
                button.configure(fg_color="#181420", text_color=self.colors["muted"], border_color=self.colors["line"])

    def add_card(self, rank: str, zone: str | None = None) -> None:
        target = zone or self.target_var.get()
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
            return
        self._set_status(f"ROLLBACK // {event.card.rank} FROM {ZONE_LABELS.get(event.zone, event.zone)}")
        self._refresh()

    def end_round(self) -> None:
        self.tracker.clear_table()
        self.dealer_hidden_cards = 0
        self._set_status("ROUND PURGED // COUNT + HISTORY PRESERVED")
        self._refresh()

    def reset_deck(self) -> None:
        self.tracker.total_decks = max(1, self._int_from_var("decks", self.config.rules.decks))
        self.tracker.reset_shoe()
        self.dealer_hidden_cards = 0
        self._set_status("DECK RESET // MEMORY CLEARED")
        self._refresh()

    def apply_settings(self) -> None:
        base_bet = max(1, self._int_from_var("base_bet", self.config.betting.min_bet_rub))
        max_bet = max(base_bet, self._int_from_var("max_bet", self.config.betting.max_bet_rub))
        chip_step = max(1, self._int_from_var("chip_step", self.config.betting.chip_step_rub))
        decks = max(1, self._int_from_var("decks", self.config.rules.decks))
        self.config.betting.min_bet_rub = base_bet
        self.config.betting.max_bet_rub = max_bet
        self.config.betting.chip_step_rub = chip_step
        self.config.rules.decks = decks
        self.tracker.total_decks = decks
        self.strategy.rules = self.config.rules
        self.config.save(self.config_path)
        self.vars["base_bet"].set(str(base_bet))
        self.vars["max_bet"].set(str(max_bet))
        self.vars["chip_step"].set(str(chip_step))
        self.vars["decks"].set(str(decks))
        self._set_status("CONFIG APPLIED")
        self._refresh()

    def use_recommended_bet(self) -> None:
        amount = self._recommended_bet_amount()
        self.vars["current_bet"].set(str(amount))
        self._set_status(f"BET SYNCED // {amount} RUB")

    def apply_outcome(self, outcome: str) -> None:
        balance = self._int_from_var("balance", 0)
        bet = self._int_from_var("current_bet", self._recommended_bet_amount())
        delta = 0
        if outcome == "win":
            delta = bet
        elif outcome == "lose":
            delta = -bet
        elif outcome == "blackjack":
            delta = int(round(bet * self.config.rules.blackjack_payout))
        self.vars["balance"].set(str(max(0, balance + delta)))
        self.end_round()
        self._set_status(f"{outcome.upper()} // BALANCE {'+' if delta >= 0 else ''}{delta} RUB // ROUND PURGED")

    def _refresh(self) -> None:
        state = self.tracker.game_state()
        self.vars["dealer"].set(self._format_cards(state.dealer_cards))
        self.vars["player"].set(self._format_cards(state.active_player_hand))
        self.vars["other"].set(self._format_cards(self.tracker.current_zone_cards.get("other", [])))
        self.vars["dealer_hand"].set(self._dealer_hand_text(state.dealer_cards))
        self.vars["history"].set(self._format_history(self.tracker.history))
        self.vars["running_count"].set(str(state.running_count))
        self.vars["true_count"].set(f"{int(state.true_count):+d}")
        self.vars["decks_remaining"].set(f"{state.decks_remaining:.2f}")
        self.vars["seen_cards"].set(str(state.seen_cards))
        self._refresh_advice()
        self._refresh_bet()
        self._refresh_signal_colors()
        self._draw_visuals()

    def _refresh_advice(self) -> None:
        state = self.tracker.game_state()
        dealer_upcard = state.dealer_cards[0] if state.dealer_cards else None
        if not state.active_player_hand:
            self.vars["advice"].set("ENTER MY CARDS")
            self.vars["deviation"].set("")
            return
        if dealer_upcard is None:
            self.vars["advice"].set("ENTER DEALER UPCARD")
            self.vars["deviation"].set("")
            return
        advice = self.strategy.advise(state.active_player_hand, dealer_upcard, state.true_count)
        self.vars["advice"].set(advice.action.value.upper())
        deviation = advice.reason if advice.is_deviation else ""
        insurance = self.strategy.insurance_advice(dealer_upcard, state.true_count)
        if insurance and insurance.action == Action.INSURANCE:
            deviation = insurance.reason
        self.vars["deviation"].set(deviation.upper() if deviation else "")

    def _refresh_bet(self) -> None:
        state = self.tracker.game_state()
        amount = self._recommended_bet_amount()
        edge = self.config.betting.base_edge_pct + int(state.true_count) * self.config.betting.edge_per_true_count_pct
        self.vars["recommended_bet"].set(f"{amount} RUB")
        self.vars["edge"].set(f"{edge:+.2f}%")
        tc = int(state.true_count)
        if tc < 1:
            reason = "TC < +1 // BASE BET OR SIT OUT"
        else:
            reason = f"TC {tc:+d} // {self._bet_units()} UNIT(S) X BASE BET"
        self.vars["bet_reason"].set(reason)

    def _refresh_signal_colors(self) -> None:
        tc = int(self.tracker.game_state().true_count)
        if tc >= 4:
            self.vars["heat"].set("ADVANTAGE MODE // HIGH COUNT")
        elif tc >= 1:
            self.vars["heat"].set("POSITIVE SHOE")
        elif tc < 0:
            self.vars["heat"].set("COLD SHOE")
        else:
            self.vars["heat"].set("STEALTH MODE")

        color = self.colors["cyan"] if tc >= 1 else self.colors["muted"]
        if tc < 0:
            color = self.colors["danger"]
        if tc >= 4:
            color = self.colors["pink"]
        for key in ("true_count", "recommended_bet", "edge"):
            label = self.metric_value_labels.get(key)
            if label is not None:
                label.configure(text_color=color)

    def _draw_visuals(self) -> None:
        self._draw_card_strip(self.dealer_canvas, self.tracker.current_zone_cards.get("dealer", []), self.colors["cyan"])
        self._draw_history_strip()
        self._draw_ramp()

    def _draw_card_strip(self, canvas: tk.Canvas, cards: list[Card], color: str) -> None:
        canvas.delete("all")
        panel_bg = self._active_panel_color()
        canvas.configure(bg=panel_bg)
        width = max(canvas.winfo_width(), 260)
        canvas.create_line(4, 9, width - 4, 9, fill=self.colors["line"], width=1)
        x = 8
        for card in cards[:12]:
            canvas.create_rectangle(x, 20, x + 36, 52, outline=color, fill="#11101a", width=1)
            canvas.create_text(x + 18, 36, text=card.rank, fill=self.colors["text"], font=(self.font, 11, "bold"))
            x += 42
        if self.dealer_hidden_cards:
            canvas.create_rectangle(x, 20, x + 36, 52, outline=self.colors["muted"], fill="#181522", width=1)
            canvas.create_text(x + 18, 36, text=f"H{self.dealer_hidden_cards}", fill=self.colors["muted"], font=(self.font, 10, "bold"))

    def _draw_history_strip(self) -> None:
        canvas = self.history_canvas
        canvas.delete("all")
        canvas.configure(bg=self.colors["panel"])
        width = max(canvas.winfo_width(), 260)
        events = self.tracker.history[-30:]
        if not events:
            canvas.create_text(8, 28, text="NO CARDS IN STREAM", anchor="w", fill=self.colors["dim"], font=(self.font, 10, "bold"))
            return
        step = max(10, min(20, (width - 12) // max(len(events), 1)))
        x = 6
        for event in events:
            value = event.card.hi_lo_value
            color = self.colors["green"] if value > 0 else self.colors["danger"] if value < 0 else self.colors["muted"]
            canvas.create_rectangle(x, 13, x + step - 3, 48, outline="", fill=color)
            x += step

    def _draw_ramp(self) -> None:
        canvas = self.ramp_canvas
        canvas.delete("all")
        canvas.configure(bg=self._active_panel_color())
        width = max(canvas.winfo_width(), 240)
        bar_width = max(18, (width - 28) // 8)
        units = self._bet_units()
        hot = int(self.tracker.game_state().true_count) >= 4
        for index in range(1, 9):
            x1 = 10 + (index - 1) * bar_width
            h = 14 + index * 7
            y1 = 88 - h
            color = self.colors["pink"] if index <= units and hot else self.colors["cyan"] if index <= units else "#302846"
            canvas.create_rectangle(x1, y1, x1 + bar_width - 6, 88, outline="", fill=color)
            canvas.create_text(x1 + (bar_width - 6) / 2, 98, text=str(index), fill=self.colors["muted"], font=(self.font, 8, "bold"))

    def _animate(self) -> None:
        self.animation_phase = (self.animation_phase + 1) % 18
        tc = int(self.tracker.game_state().true_count)
        if tc >= 4:
            pulse = self.colors["pink"] if self.animation_phase < 9 else self.colors["cyan"]
            bg = self.colors["panel_hot"] if self.animation_phase < 9 else self.colors["panel"]
            for frame in self.heat_frames:
                frame.configure(border_color=pulse, fg_color=bg)
            label = self.metric_value_labels.get("true_count")
            if label is not None:
                label.configure(text_color=pulse)
        else:
            for frame in self.heat_frames:
                frame.configure(border_color=self.colors["line"], fg_color=self.colors["panel"])
        self._draw_visuals()
        self.animation_job = self.root.after(120, self._animate)

    def _active_panel_color(self) -> str:
        return self.colors["panel_hot"] if int(self.tracker.game_state().true_count) >= 4 and self.animation_phase < 9 else self.colors["panel"]

    def _recommended_bet_amount(self) -> int:
        base = max(1, self._int_from_var("base_bet", self.config.betting.min_bet_rub))
        max_bet = max(base, self._int_from_var("max_bet", self.config.betting.max_bet_rub))
        step = max(1, self._int_from_var("chip_step", self.config.betting.chip_step_rub))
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

    def _int_from_var(self, key: str, fallback: int) -> int:
        try:
            return int(float(self.vars[key].get().replace(" ", "").replace(",", ".")))
        except (ValueError, KeyError):
            return fallback

    def _set_status(self, text: str) -> None:
        self.vars["status"].set(text)
        self.logger.info(text)

    def close(self) -> None:
        if self.animation_job is not None:
            self.root.after_cancel(self.animation_job)
            self.animation_job = None
        self.root.destroy()


def main() -> None:
    _enable_dpi_awareness()
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("dark-blue")
    ctk.set_widget_scaling(1.05)
    ctk.set_window_scaling(1.0)
    Path("config").mkdir(exist_ok=True)
    root = ctk.CTk()
    BlackjackCounterApp(root)
    root.mainloop()
