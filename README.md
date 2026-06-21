# AURORA COUNT // Manual Blackjack Console

Windows desktop assistant for manual blackjack card counting with a compact
black/purple dashboard interface powered by Flet.

The app does not read the screen, click the casino UI, place bets, or automate
gameplay. Cards are entered only by pressing card buttons.

## Features

- Manual Dealer / My Hand entry, plus separate `Table Noise` buttons for other table cards.
- Rounded Flet dark dashboard with Courier New bold terminal typography.
- Responsive layout: panels resize, wrap, and scroll with the window.
- Animated `ADVANTAGE MODE` glow when true count reaches `+4` or higher.
- Hi-Lo running count, floored true count, decks remaining, and card history.
- `END ROUND` clears only the current table cards and dealer hidden markers.
- `RESET DECK` clears the shoe count, true count, card history, and table.
- Dealer hidden-card marker that is not counted until its rank is entered.
- 6D H17 DAS late-surrender strategy by default.
- Illustrious 18 + insurance deviation layer.
- Manual balance, base bet, current bet, max bet, chip step, and deck count.
- Base-bet ramp:
  - TC below +1: base bet / sit out if allowed
  - TC +1: 1 unit
  - TC +2: 2 units
  - TC +3: 3 units
  - TC +4: 4 units
  - TC +5 and higher: capped ramp up to 8 units
- Win/Lose/Push/Blackjack buttons update balance and clear the round.

## Quick Start

```powershell
cd V:\CardCounting
.\.venv\Scripts\Activate.ps1
python run_app.py
```

The previous `customtkinter` UI is kept as a backup:

```powershell
python run_app_customtk_backup.py
```

If the virtualenv does not exist:

```powershell
cd V:\CardCounting
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run_app.py
```

## Workflow

1. Choose input target: `Dealer` or `My Hand`.
2. Press rank buttons as cards appear on the table.
3. Add other visible table cards through `Table Noise Input`; they affect count, not your action advice.
4. Use `Dealer Hidden +1` for the face-down dealer card. It does not affect the count.
5. Read the recommended action and recommended bet.
6. At round end, press `WIN`, `LOSE`, `PUSH`, `BLACKJACK`, or the end-round button.
7. Press `RESET DECK` only when the shoe/deck is reset.

The end-round button clears only the table. Running count, true count, decks
remaining, and card history stay alive until `RESET DECK`.

## Tests

```powershell
python -m unittest discover -s tests
```
