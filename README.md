# AURORA COUNT

Manual blackjack decision console for Hi-Lo card counting, true-count tracking,
basic strategy advice, deviations, and RUB bet sizing.

Repository description for GitHub:

```text
Manual Windows blackjack Hi-Lo counter with Flet UI, strategy advice, true count, card history, and RUB betting ramp.
```

## Overview

AURORA COUNT is a Windows desktop assistant for manual blackjack card counting.
It does not read the screen, click the casino UI, place bets, or automate play.
Cards are entered only through the app buttons.

The project is built around a "Noir & Gold" Flet interface: near-black surfaces
with classic gold accents, ivory playing-card faces, and monospace instrument
readouts. It tracks the shoe, shows the current table state, recommends the
next player action, and calculates a conservative bet ramp in rubles.

Default rules:

- 6 decks
- Dealer hits soft 17
- Double after split
- Late surrender
- 3:2 blackjack payout

## Features

- Manual card entry for `Dealer`, `My Hand`, and `Table Noise`.
- `Table Noise` cards affect the shoe count but are not used for player action advice.
- Hi-Lo running count, floored true count, decks remaining, seen-card count, and card history.
- Basic strategy engine for 6D H17 DAS late surrender.
- Illustrious 18 style deviation layer plus insurance threshold.
- RUB bet recommendation from true count, base bet, max bet, chip step, and deck count.
- Balance controls with `Win`, `Lose`, `Push`, and `Blackjack` outcome buttons.
- `END ROUND` clears only current table cards.
- `RESET DECK` clears table cards, history, running count, true count, and shoe state.
- Responsive Flet layout with wrapping panels and scroll support.
- Hi-Lo value tags (`+1 / 0 / -1`) directly on every rank button.
- Cards rendered as ivory mini playing-card faces; dealer upcard is highlighted.
- Gold chip-stack bet ramp and shoe depletion bar.
- "Golden Shoe" visual mode: gold glow on key panels when the true count
  reaches `+4` or higher.
- Previous CustomTkinter interface kept as a backup entry point.

## Betting Model

The active UI uses a practical base-unit ramp:

| True count | Recommended unit |
| --- | --- |
| `< +1` | Base bet or sit out if allowed |
| `+1` | 1 unit |
| `+2` | 2 units |
| `+3` | 3 units |
| `+4` | 4 units |
| `+5` and higher | Capped up to 8 units |

The amount is rounded down to the configured chip step and clamped by the table
minimum/base bet and maximum bet.

The core betting module also contains a conservative fractional Kelly advisor
for future use:

```text
edge = base_edge + true_count * edge_per_true_count
bet = bankroll * positive_edge / variance_denominator * kelly_fraction
```

## Install

Python is required. On Windows, create and activate a virtual environment:

```powershell
cd V:\CardCounting\BlackjackCardCounter
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If your system does not recognize `python`, install Python from python.org or
the Microsoft Store, then reopen PowerShell.

## Run

```powershell
cd V:\CardCounting\BlackjackCardCounter
.\.venv\Scripts\Activate.ps1
python run_app.py
```

Backup CustomTkinter UI:

```powershell
python run_app_customtk_backup.py
```

## Usage

1. Select the input target: `Dealer` or `My Hand`.
2. Press rank buttons as visible cards appear.
3. Add other players' visible cards through `Table Noise Input`.
4. Read the recommended action and recommended bet.
5. Press `Win`, `Lose`, `Push`, or `Blackjack` after the round to update balance.
6. Use `END ROUND` to clear the table while preserving the shoe count.
7. Use `RESET DECK` only when the shoe is actually reset.

## Project Structure

```text
blackjack_counter/
  app.py                  Flet desktop UI
  app_customtk_backup.py  Previous CustomTkinter UI
  betting.py              Fractional Kelly betting helper
  config.py               Rules and betting configuration
  counting.py             Hi-Lo count, true count, shoe state
  models.py               Cards, game state, advice models
  strategy.py             Basic strategy and deviations
tests/                    Unit tests
run_app.py                Main launcher
requirements.txt          Python dependencies
```

## Tests

```powershell
python -m unittest discover -s tests
```

Current coverage includes counting, true count, reset behavior, betting helpers,
strategy decisions, and configuration loading.

## Disclaimer

This project is an educational/manual decision aid. It does not guarantee profit,
does not bypass casino rules, and does not automate gameplay. Check the rules of
the table you are playing before relying on any strategy or bet recommendation.
