# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

A Tkinter adaptation of the Love Letter card game: one human against 1 to 7 AIs, with three editions: classic 16-card deck (2-4 players), 2019 edition (21 cards with the Spy and the Chancellor, 2-6 players) and Premium (32 cards with nine more roles, 5-8 players). One card is set aside face down each round; with two players, three more are removed face up. All the game code lives in `LoveLetter.py`; rule tests live in `tests/`. Code, comments and UI text are in English.

## Commands

```
python LoveLetter.py                     # play
python -m unittest                       # all tests (30 to 60 s, opens a hidden Tk window)
python -m unittest tests.test_loveletter.HumanCardTests.test_baron   # one test
```

- Standard library only (Python 3 + Tkinter). Sounds go through `winsound.MessageBeep` and are silently skipped where `winsound` doesn't exist (non-Windows).
- No build, linter or `requirements.txt`.
- The tests need a display (they create a real, withdrawn `tk.Tk`). They patch `messagebox`, `winsound`, `DRAW_STEPS` to 0 (no draw animation, except in `DrawAnimationTests`), `root.after` (so the AI plays synchronously) and the human dialogs `ask_target` / `ask_guard_guess` / `ask_chancellor_keep` (and `messagebox.askyesno` for the Bishop's redraw). Keep player input behind those methods so the rules stay testable.
- To launch and drive the real window (screenshots, scripted rounds), use the `run-loveletter` skill (`.claude/skills/run-loveletter/`, needs `.venv` with Pillow). Its driver relies on dialog titles, option order and the `card_buttons` widget layout (listed in its `SKILL.md`): keep them in sync when changing the UI.
- `SimulationTests` plays random games in every edition, from 2 to 8 players, and checks that every card of the deck is always accounted for (deck + reserve + face-up + hands + discards + `human_drawn`): run it after any change to the round flow. When the human is knocked out, the AIs finish the round synchronously in the tests.

## Architecture

- **Players** are the strings `HUMAN` and `AI_PLAYERS` (`AI` = `"ai"`, then `"ai2"`...`"ai7"`); `self.players` is the seat order, human first. Per-player state is in dicts keyed by player: `hands`, `discards`, `protected`, `scores`, `known`. `self.out` holds the players knocked out of the round; `_active()`, `_after(player)` (the others in seat order) and `_next_active()` walk the seats. Text goes through `_label` ("AI 2"), `_name` / `_cap` ("the AI" with a single opponent), `_poss`, `_verb(player, verb)` (conjugates for "you" or a third person) and `_act`.
- **Cards** are integer ids: the classic value for the eight classic cards, 0 for the Spy, 9 for the Chancellor, 10-18 for the Premium roles (constants `SPY`...`CHANCELLOR`, `ASSASSIN`...`BISHOP`); `CARD_INFO` describes them, `TARGETED` lists the cards that choose a player and `SELF_TARGET` those that may choose their own player.
- **Editions**: `EDITIONS` gives each edition's `counts`, `ranks`, `targets` (tokens to win per number of players) and `shared_draw` (tied players all score); `_set_edition(edition, players)` sets `self.card_counts`, `self.ranks`, `self.target_score`, `self.players`, `self.scores`, keeping the number of players in the edition's range (`player_range()`). `restart()` applies the footer's "Edition" / "Players" lists, so neither changes mid-game. The value of a card (shown, compared, summed, named by the Guard and the Bishop) is always `self.ranks[card]`, never the id: the Guard and the Bishop name a **value**, which in Premium matches two cards. Show cards with `self._text(card)`, sort them with `self._by_rank()`, list the values to name with `self._guessable()`.
- **Turn flow** (`self.current` is a player or `"done"`; `self.busy` blocks input):
  - `new_round()` resets the round (`_reset_round_state()`, which the tests also call), deals, then `_start_turn(next_starter)`.
  - `_start_human_turn()` draws the human's card *ahead of time* into `self.human_drawn` (`hands[HUMAN]` holds only the card already in hand), keeps `busy` while `_animate_draw()` flies a card back from the deck to the empty `draw_slot`, then `_human_card_drawn()` renders the two clickable cards.
  - `play_human(index)` validates (Countess rule, Princess confirmation), asks the effect's choices with `_ask_effect_choice()` (target dialog only when there is a real choice, then Guard/Bishop value, Baroness's optional second player, Cardinal's two players; cancelling plays nothing), then `_play()`.
  - `_start_ai_turn(player)` flies a card back to the AI's panel, then schedules `ai_turn()` so that the whole wait is about `AI_DELAY_MS`. Every pending step (animation frame or AI move) is a single `root.after` id in `_after_id`, cancelled by `_cancel_ai_turn()` on restart / end of round, which also destroys the flying card (`_flyer`). `ai_turn()` picks a move with `_choose_ai_move(cards, player)` and calls `_play()`.
  - `_play()` discards the card, applies it and calls `_end_turn()`, which compares hands when the deck is empty, otherwise starts the next active player.
- **Effects**: `_apply_effect(player, card, guess, target, extra)` resolves any card from any player. `_targets(player, card)` is the single source of legal targets (active, unprotected, plus the player itself for `SELF_TARGET`, reduced to the Sycophant's choice `self.forced` when it is legal); an illegal target falls back to the first legal one, and no legal target means no effect. Then one method per card (`_guard`, `_priest`, `_baroness`, `_duel` for the Baron and the Dowager Queen, `_handmaid`, `_prince`, `_chancellor`, `_king`, `_cardinal`, `_jester`, `_sycophant`, `_bishop`, `_princess`); the Spy, Countess, Assassin, Count and Constable do nothing when played and act elsewhere (`_guard` for the Assassin, `_eliminate` for the Constable, `_end_value` for the Count and the Bishop, `_award_round` for the Spy and the Jester). The Chancellor puts the cards it does not keep at index 0 of `deck`, which is the bottom since cards are drawn with `pop()`. `_redraw()` draws the set-aside `reserve` when the deck is empty. `_swap()` trades hands and moves what everyone knew with the cards. `_eliminate()` adds the player to `out` (their hand stays in `hands`, shown face up) and calls `_award_round(winners, reason)` only when one player is left; `_award_round` is idempotent thanks to `round_finished`, so callers must check `round_finished` after applying an effect.
- **AI**: `_choose_ai_move(cards, player)` scores both cards with `_score_move()` (one option per legal target, through `_score_guess`, `_score_duel`, `_score_swap`, `_score_other`) from the cards that player hasn't seen (`_seen_by()` + `unseen_counts()`) and `self.known[player]`: what it knows each other player holds (Priest, Baroness, Cardinal, King, tied duels), cleared when that player discards the card or draws a new hand (`_play`, `_redraw`, `_chancellor`). It returns the card index, the guess and the target.
- **Rendering**: `refresh()` is the single place that syncs widgets with the state (split into `_refresh_labels`, `_draw_deck`, `_draw_face_up`, `_draw_discards`, `_draw_hand`, `_draw_reference`); it destroys and rebuilds the face-up cards, discard piles and hand cards each call. The AI panels are built once per game by `_build_opponents()` (up to four per row, symbols-only status when there are several) and updated in `_refresh_labels`. `log_event()` appends to `self.log` and to the History text of the side panel (`_build_side_panel`, which also holds the "cards not seen" counts updated by `_draw_reference`); `refresh()` scrolls the history, not `log_event()`, because `Text.see` is slow over hundreds of events in the simulation tests. The layout must fit a 1536x864 logical screen (Windows at 125 %): the footer is packed first with `side="bottom"` so it never gets cut off, and the player's panel is packed before the board, so with eight players (two rows of AI panels) the board shrinks instead of the hand cards. Card sizes come from `CARD_SIZE` (hand) and `COMPACT_SIZE` (board, and the deck canvas, drawn by `_draw_card_back()` at the same size). Fonts go through the `FONT` (Poppins, replaced by `FALLBACK_FONT` Segoe UI by `use_installed_font()` when it is not installed) and `TITLE_FONT` (Georgia) constants; Poppins is taller than Segoe UI, so check the hand cards are not cut after a layout change.

## Commits

Start every commit message with the emoji from [gitmoji.dev](https://gitmoji.dev) that matches the change, as the character itself (not the `:code:`), followed by a space and the subject line. For example:

- `🐛 Fix ...` for a bug fix
- `✨ Add ...` for a new feature
- `💄 Update ...` for UI and style changes
- `♻️ Refactor ...` for a refactor
- `✅ Add tests ...` for tests
- `📝 Document ...` for documentation

One emoji per commit: pick the one for the main intent of the change. Commit only when asked, and never push until asked.
