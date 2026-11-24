---
name: run-loveletter
description: Run, play, drive and screenshot the Love Letter game (Tkinter, Windows). Use when asked to run, start, launch, play, screenshot or drive LoveLetter.py, or to check a change in the real game window rather than by reading code.
---

A Tkinter card game (you against 1 to 7 AIs). An agent drives it with
`.claude/skills/run-loveletter/driver.py`: the driver starts the real game
window in its own process, plays rounds by sending Tk events to the cards and
dialogs (hover, click, button invoke), and saves PNG screenshots of the window.
It never touches the real keyboard or mouse, and the window can stay behind
the terminal. All paths are relative to the repository root.

## Prerequisites

Windows with a desktop session and Python 3 with Tkinter (checked with Python
3.14.7, Tk 9.0). The driver uses `ctypes.windll` (`PrintWindow`) for
screenshots, so it is Windows only; the game itself is not.

## Setup

```bash
python -m venv .venv
.venv/Scripts/python -m pip install pillow
```

The game needs nothing; Pillow is for the driver's screenshots. `.venv/` is
ignored by git.

## Run (agent)

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/python .claude/skills/run-loveletter/driver.py --launch-only
PYTHONIOENCODING=utf-8 .venv/Scripts/python .claude/skills/run-loveletter/driver.py --rounds 3 --seed 7 --out "$TEMP/loveletter-seed7"
PYTHONIOENCODING=utf-8 .venv/Scripts/python .claude/skills/run-loveletter/driver.py --rounds 2 --pick random --target self --out "$TEMP/loveletter-random"
PYTHONIOENCODING=utf-8 .venv/Scripts/python .claude/skills/run-loveletter/driver.py --edition 2019 --players 4 --rounds 2 --seed 5 --pick random --target self --out "$TEMP/loveletter-2019"
PYTHONIOENCODING=utf-8 .venv/Scripts/python .claude/skills/run-loveletter/driver.py --edition premium --players 8 --rounds 2 --seed 3 --pick random --target random --out "$TEMP/loveletter-premium"
```

| option | effect |
| --- | --- |
| `--launch-only` | screenshot the first turn, then close |
| `--rounds N` | play N rounds (1 by default), clicking "New round" between them; stops at the end of the game |
| `--seed N` | seeds the shuffle, the AI and the driver: the same seed replays the same run, line for line |
| `--pick smart\|left\|right\|random` | card to click; `smart` (default) never plays the Princess and otherwise plays the lower card. The Countess is always played when forced |
| `--guess NAME` | card clicked among those the Guard / Bishop lay over the table (`baron`, `spy`...; random by default and when that card is not in the edition) |
| `--target ai\|self\|random` | player chosen when a card asks for one: the first AI's card clicked (default), your own card when you may choose yourself (Prince, Cardinal), or random (including "Nobody else" for the Baroness) |
| `--keep high\|first` | card kept in the Chancellor dialog: the highest value (default) or the card already in hand |
| `--edition classic\|2019\|premium` | edition, set like the footer's "Edition" list before a "Restart" |
| `--players N` | number of players, you included; kept in the edition's range (classic 2-4, 2019 2-6, premium 5-8) |
| `--out DIR` | screenshot folder, `%TEMP%\loveletter-run` by default. **Its `*.png` are deleted at start** |

- stdout tells the story: `Turn N: hand [...]`, `clicking <card>`, every
  dialog answer, every message box text (`[showinfo] Round lost: ...`), the
  score after each round, then the board's event log of the last round.
- Screenshots are numbered in order: `01_start.png`, `02_turn1.png` (the card
  about to be clicked is hovered, lapis border), `03_choice_value.png` (the Guard prompt over the table), `choice_target.png` (the AIs to click, framed in lapis),
  `05_box_Priest.png`, `07_round_end.png`... **Look at them**: the cards, the
  protection badges and the layout are only visible there.
- A round takes a few seconds (the AI waits `AI_DELAY_MS` = 0.9 s per turn).

For another scenario, subclass or copy `Driver`: `shot(name, widget)`,
`choose(cards)`, `answer_dialogs()` and `step()` are the pieces. The driver
relies on the UI's structure: `game.choice` (a choice in progress on the
board: `kind` "target" or "value", `targets`); targets chosen by
`event_generate("<Button-1>")` on the AI's card canvas
(`opponent_widgets[player][4]`) or on your own card; `game.prompt`, the frame
over the table, with `game.prompt_cards` (the `(card, frame)` pairs the Guard
and the Bishop show; the driver clicks the name label, matched with
`--guess`) or a `Nobody else` button, and a `✕` label in the top right
corner that cancels (`game.prompt_close`); the `Chancellor` dialog, the only
one left, with options ending with `(<value>)` and no Cancel button; `card_buttons` holders laid
out as `[caption, card frame]`, with the card name as the frame's second
child (with or without a picture from `portraits/`); `new_button`; `edition_var` / `players_var` /
`_update_players_box()` for the settings. Update the driver when you change those in `LoveLetter.py`.

## Run (human)

```bash
python LoveLetter.py
```

A 1180x800 window opens. Close it to quit.

## Test

```bash
python -m unittest
```

72 tests, 20 to 60 s depending on the machine load; they open a hidden Tk window.

## Gotchas

- **The cards are not Win32 controls.** They are `tk.Frame`s with `Label`s,
  so the BlackJackApp approach (posting `WM_NULL` to native buttons from
  another process) has nothing to click. The driver runs the game in-process
  and uses `event_generate("<Button-1>")` on the card's name label.
- **Native message boxes block everything.** `messagebox.showinfo` runs a
  modal Win32 loop that no Tk callback can close. The driver replaces
  `showinfo` / `showwarning` / `askyesno` with a logger that answers "yes".
  So the `box_*.png` screenshots show the game window at that moment, not
  the box; the box text is in stdout.
- **Re-entrancy.** Calling `root.update()` from inside a game call (a message
  box) runs pending `after` callbacks: the driver's `step()` re-entered and
  started the next round before the screenshot. `shot(..., events=False)`
  uses `update_idletasks()` there. Side effect: `box_*.png` can show a few
  stray pixels where widgets were just destroyed.
- **Choices wait in a nested event loop.** `ask_target` / `ask_guard_guess`
  block in `root.wait_variable` while the window keeps running, so
  `answer_dialogs()` answers them from an `after` callback (`answer_choice`,
  once per choice thanks to `self.answering`), and `step()` does nothing while
  `game.choice` is set.
- **`event_generate` ignores `grab_set()`.** While the Chancellor dialog
  is open (it blocks in `wait_window`), a click generated on a card would
  still go through and play again. `step()` does nothing while a `Toplevel`
  exists; `answer_dialogs()` polls every 200 ms and invokes the button.
- **Screenshots go through `PrintWindow` on `wm_frame()`, not a screen
  grab.** `PIL.ImageGrab` with the window's coordinates captured the terminal
  covering the window, half-faded dialogs (Windows' fade-in animation) and, on
  two monitors with 125 % scaling, the wrong area. `PrintWindow` with
  `PW_RENDERFULLCONTENT` renders the window itself, title bar included.
- **Screen size.** At 125 % scaling the screen is 1536x864 logical: the game
  window is 800 high so it fits, and its footer is packed first so the
  buttons never get cut. Check the bottom buttons in the screenshots after a
  layout change.
- **Draw animation.** At the start of each turn a card back flies from the
  deck (about 0.3 s, `DRAW_STEPS` x `DRAW_STEP_MS`); `game.busy` stays true
  until it lands, so `step()` waits for it and the `turnN.png` screenshots
  show the card already in hand. To see it mid-flight, capture the window
  every 40 ms right after a `restart()`.
- **With several AIs, a round can end without you.** Once you are knocked
  out, the AIs play on (0.9 s each) and the driver just waits; with eight
  players a round takes about 20 s.
- Keyboard shortcuts (`1`, `2`, `Enter`, `F1`) are not driven: generated key
  events need the window to have focus, which it doesn't get behind the
  terminal.

## Troubleshooting

- `ModuleNotFoundError: No module named 'PIL'`: you used the system Python;
  run the driver with `.venv/Scripts/python`.
- Screenshots showing other windows or a half-transparent dialog: `shot()`
  was changed back to a screen grab; use `capture(int(widget.wm_frame(), 16))`.
- A `box_Round_*.png` showing the next round already dealt: something called
  `root.update()` from inside a message box; keep `events=False` there.
