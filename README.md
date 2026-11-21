# ♥ Love Letter — The Palace of Hearts

A desktop adaptation of the Love Letter card game in Python/Tkinter: you against an AI, with the classic 16-card deck and the 2-player variant.

![Game window](docs/screenshot.png)

## Requirements

- Python 3 with Tkinter (included in the standard Windows and macOS installers; on Debian/Ubuntu: `sudo apt install python3-tk`).
- No third-party package. The interface uses the [Poppins](https://fonts.google.com/specimen/Poppins) font when it is installed, and Segoe UI otherwise. On Windows, the game plays system sounds (they can be turned off with the "Sounds" box).

## Play

```
python LoveLetter.py
```

| Action | Mouse | Keyboard |
| --- | --- | --- |
| Play your card / the drawn card | Click the card | `1` / `2` |
| Next round (once the round is over) | "New round" | `Enter` |
| Rules | "Rules" | `F1` |
| Start the game over | "Restart" | — |

The tokens of affection are shown as hearts at the top right. The side panel counts the copies of each card you have not seen yet (the AI's card is among them), and keeps the history of every move of the game.

## Rules

At the start of each round, one card is set aside face down and three are removed face up. Each player gets one card. On your turn, you draw a card, then play one of your two cards and apply its effect.

| Value | Card | Copies | Effect |
| --- | --- | --- | --- |
| 1 | Guard | 5 | Name a non-Guard card: if your opponent holds it, they are out. |
| 2 | Priest | 2 | Secretly look at your opponent's hand. |
| 3 | Baron | 2 | Compare hands with your opponent: the lower card is out. |
| 4 | Handmaid | 2 | You are protected until your next turn. |
| 5 | Prince | 2 | Choose a player (you included): they discard their hand and draw a new card (the set-aside card if the deck is empty). |
| 6 | King | 1 | Trade hands with your opponent. |
| 7 | Countess | 1 | Must be discarded if you also hold the King or the Prince. |
| 8 | Princess | 1 | If you discard her, you are out. |

- Guard, Priest, Baron and King have no effect on a protected player, and a Prince can then only target yourself.
- A round ends when a player is knocked out, or when the deck runs out: the higher card wins, then the higher total of discarded cards. If both are equal, nobody scores.
- The winner of a round starts the next one. The first player to **7 tokens of affection** wins the game.

## The AI

The AI keeps track of the cards it has seen (removed face-up cards, discards, its own hand) and of your card when it learns it (Priest, King, Baron tie). It uses that to name the most likely card with the Guard, to avoid losing Baron duels, to target you with the Prince when you hold the Princess, and to never discard the Princess itself.

## Tests

```
python -m unittest
```

The tests check every card's effect, the protection, the end of round, the end of the game and the AI's choices, then play random games to check that no card is ever lost or duplicated. They open a hidden Tk window, so they need a graphical session.

## Project structure

```
LoveLetter.py            The game: rules, AI and interface
tests/test_loveletter.py Rule tests
.claude/skills/          Driver that plays the real window and takes screenshots (for Claude Code)
docs/screenshot.png      Screenshot for this README
CLAUDE.md                Guidance for Claude Code
```
