# ♥ Love Letter — The Palace of Hearts

A desktop adaptation of the Love Letter card game in Python/Tkinter: you against 1 to 7 AIs, with the classic 16-card deck (2 to 4 players), the 2019 edition (21 cards with the Spy and the Chancellor, 2 to 6 players) or the Premium edition (32 cards with nine more roles, 5 to 8 players).

![Game window](docs/screenshot.png)

## Requirements

- Python 3 with Tkinter (included in the standard Windows and macOS installers; on Debian/Ubuntu: `sudo apt install python3-tk`).
- No third-party package. The interface uses Palatino Linotype (installed with Windows) for titles, names and messages, and the [Poppins](https://fonts.google.com/specimen/Poppins) font for the small text when it is installed (Georgia and Segoe UI otherwise). On Windows, the game plays system sounds (they can be turned off with the "Sounds" box).

## Play

```
python LoveLetter.py
```

| Action | Mouse | Keyboard |
| --- | --- | --- |
| Play your card / the drawn card | Click the card | `1` / `2` |
| Choose a player for your card | Click the AI's card (or one of your cards to choose yourself) | `1` / `2` for yourself |
| Name a card (Guard, Bishop) | Click it among the cards laid over the table | — |
| Cancel the card being played | The ✕ in the corner of the prompt, or right click | `Esc` |
| Next round (once the round is over) | "New round" | `Enter` |
| Rules of the current edition | "Rules" | `F1` |
| Start the game over | "Restart" | — |
| Change the edition or the number of players | "Edition" and "Players" lists, then "Restart" | — |

Every card has the same size, whether it is in the deck, on the table, in your hand or in an AI's panel (smaller from five players, when the AI panels take two rows), and the AI's card, the deck and your cards are centered on the same vertical axis. Each card shows its value, its name and its character, a detail of a public-domain Renaissance or Baroque painting (Holbein, Titian, Velázquez, Vermeer, Raphael...; sources in [portraits/CREDITS.md](portraits/CREDITS.md)), with its emblem in the corner; point at a card to read its effect above your hand. You can replace any picture with your own in the `portraits/` folder, as explained in [portraits/README.md](portraits/README.md).

The table is a writing desk: walnut wood, cards on vellum with a lapis back, and one colour per meaning. Lapis blue marks what you can act on: the panel of the player whose turn it is, and the cards and AIs you can click. Your tokens of affection are wax seals in your panel, and each AI's are in its own panel. Each card drawn flies from the deck to the hand of its player.

Each AI panel shows the AI's card in the middle: face down during the round (with a verdigris frame while it is protected), face up with a gold-leaf frame while you know it (Priest, Baroness, King, Cardinal, tied Baron), and face up once the AI is knocked out or the round is over. Cards that choose a player do not open a window: the AIs you can choose are framed in lapis and you click their card. The panels also say in words when an AI is protected, holds the Jester token or is out. The side panel counts the copies of each card you have not seen yet (the AIs' cards are among them), and keeps the history of every move of the game.

## Modes

| Edition | Cards | Players | Tokens to win |
| --- | --- | --- | --- |
| Classic | 16, values 1 to 8 | 2 to 4 | 7 (2 players), 5 (3), 4 (4) |
| 2019 edition | 21, values 0 to 9: adds the Spy and the Chancellor | 2 to 6 | 6 (2 players), 5 (3), 4 (4), 3 (5 or 6) |
| Premium | 32, values 0 to 9: adds three Guards and nine roles | 5 to 8 | 3 |

You always play against AIs (1 to 7). The edition and the number of players apply from the next game ("Restart"), never in the middle of one. With four players or fewer, the Premium edition plays exactly like the classic deck, so it is only offered from five players.

## Rules

At the start of each round, one card is set aside face down; with two players, three more are removed face up. Each player gets one card. On your turn, you draw a card, then play one of your two cards and apply its effect. Protected players cannot be chosen; when every other player is protected, a card that chooses a player does nothing (the Prince then targets yourself).

A knocked-out player sits out the rest of the round. The round ends when only one player is left, or when the deck runs out: the higher card wins, then the higher total of discarded cards. If they are still tied, nobody scores with the classic deck, and all the tied players score with the 2019 and Premium editions. The winner of a round starts the next one.

The Guard names a **value**, not a card: in the Premium edition, naming 2 hits the Priest and the Cardinal alike.

| Classic | 2019 | Premium | Card | Copies (classic / 2019 / Premium) | Effect |
| --- | --- | --- | --- | --- | --- |
| — | 0 | — | Spy | — / 2 / — | No effect. At the end of the round, if you are the only player still in who played or discarded a Spy, you gain a token. |
| — | — | 0 | Assassin | — / — / 1 | No effect when played. If a Guard chooses you while you hold it, the Guard's player is out; you discard the Assassin and draw a new card. |
| — | — | 0 | Jester | — / — / 1 | Choose another player: if they win the round, you gain a token too. |
| 1 | 1 | 1 | Guard | 5 / 6 / 8 | Choose another player and name a value other than 1: if their card has it, they are out. |
| 2 | 2 | 2 | Priest | 2 / 2 / 2 | Secretly look at another player's hand. |
| — | — | 2 | Cardinal | — / — / 2 | Choose two players (you included): they trade hands, then you look at one of the two hands. |
| 3 | 3 | 3 | Baron | 2 / 2 / 2 | Compare hands with another player: the lower card is out. |
| — | — | 3 | Baroness | — / — / 2 | Secretly look at the hands of one or two other players. |
| 4 | 4 | 4 | Handmaid | 2 / 2 / 2 | You are protected until your next turn. |
| — | — | 4 | Sycophant | — / — / 2 | Choose a player: the next card played that chooses a player must choose them. |
| 5 | 5 | 5 | Prince | 2 / 2 / 2 | Choose a player (you included): they discard their hand and draw a new card (the set-aside card if the deck is empty). |
| — | — | 5 | Count | — / — / 2 | At the end of the round, each Count in your discards adds 1 to the card in your hand. |
| — | 6 | — | Chancellor | — / 2 / — | Draw two cards, keep one of your three cards and put the other two at the bottom of the deck. |
| 6 | 7 | 6 | King | 1 / 1 / 1 | Trade hands with another player. |
| — | — | 6 | Constable | — / — / 1 | If it is in your discards when you are knocked out, you gain a token. |
| 7 | 8 | 7 | Countess | 1 / 1 / 1 | Must be discarded if you also hold the King or the Prince. |
| — | — | 7 | Dowager Queen | — / — / 1 | Compare hands with another player: the higher card is out. |
| 8 | 9 | 8 | Princess | 1 / 1 / 1 | If you discard her, you are out. |
| — | — | 9 | Bishop | — / — / 1 | Choose another player and name a value other than 1: if their card has it, you gain a token at once and the round goes on; they may discard their card and draw a new one. At the end of the round, the Bishop loses to the Princess. |

Simplifications:

- With the Chancellor, the cards you put back go to the bottom of the deck in the order shown; you do not choose it.
- The Sycophant can only choose another player.
- A Bishop or Constable token that reaches the target ends the game at the end of the round, not at once.

## The AI

Each AI keeps track of the cards it has seen (removed face-up cards, discards, the hands of knocked-out players, its own hand) and of the cards it knows other players hold: what it saw with the Priest, the Baroness or the Cardinal, what it gave or received with the King or the Cardinal, and a tied Baron or Dowager Queen. What it knows follows the cards when two players trade hands, and is forgotten when the player discards that card or draws a new hand. It uses that to choose its target and its card: it names a card it knows with the Guard or the Bishop (otherwise the most likely value), avoids duels it would lose, targets a player holding the Princess with the Prince, keeps the Assassin and never discards the Princess. With the Chancellor, it keeps the highest card.

## Tests

```
python -m unittest
```

The tests check every card's effect in the three editions, the protection, the turns and knock-outs with several players, the end of round, the end of the game and the AI's choices, then play random games in every edition, from 2 to 8 players, to check that no card is ever lost or duplicated. They open a hidden Tk window, so they need a graphical session.

## Project structure

```
LoveLetter.py            The game: rules, AI and interface
tests/test_loveletter.py Rule tests
.claude/skills/          Driver that plays the real window and takes screenshots (for Claude Code)
docs/screenshot.png      Screenshot for this README
portraits/               Character pictures (public-domain paintings, credits) and your own
CLAUDE.md                Guidance for Claude Code
```
