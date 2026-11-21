# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

A Tkinter adaptation of the Love Letter card game: one human against one AI, classic 16-card deck, 2-player variant (one card set aside face down, three removed face up), first to 7 tokens wins. All the game code lives in `LoveLetter.py`; rule tests live in `tests/`. Code, comments and UI text are in English.

## Commands

```
python LoveLetter.py                     # play
python -m unittest                       # all tests (~20 s, opens a hidden Tk window)
python -m unittest tests.test_loveletter.HumanCardTests.test_baron   # one test
```

- Standard library only (Python 3 + Tkinter). Sounds go through `winsound.MessageBeep` and are silently skipped where `winsound` doesn't exist (non-Windows).
- No build, linter or `requirements.txt`.
- The tests need a display (they create a real, withdrawn `tk.Tk`). They patch `messagebox`, `winsound`, `root.after` (so the AI plays synchronously) and the two human dialogs `ask_guard_guess` / `ask_prince_target`. Keep player input behind those methods so the rules stay testable.
- To launch and drive the real window (screenshots, scripted rounds), use the `run-loveletter` skill (`.claude/skills/run-loveletter/`, needs `.venv` with Pillow). Its driver relies on dialog titles, option order and the `card_buttons` widget layout (listed in its `SKILL.md`): keep them in sync when changing the UI.
- `SimulationTests` plays random games and checks that the 16 cards are always accounted for (deck + reserve + face-up + hands + discards + `human_drawn`): run it after any change to the round flow.

## Architecture

- **Players** are the strings `HUMAN` / `AI`; `other()` flips them. Per-player state is in dicts keyed by player: `hands`, `discards`, `protected`, `scores`. A card is its integer value; `CARD_INFO` / `CARD_COUNTS` describe them.
- **Turn flow** (`self.current` is `HUMAN`, `AI` or `"done"`; `self.busy` blocks input):
  - `new_round()` deals, then starts `next_starter` (winner of the last round; after a draw, the other player).
  - `_start_human_turn()` draws the human's card *ahead of time* into `self.human_drawn` (`hands[HUMAN]` holds only the card already in hand) and renders the two clickable cards.
  - `play_human(index)` validates (Countess rule, Princess confirmation, Guard guess / Prince target dialogs; cancelling plays nothing), then `_apply_effect()` and `_end_turn()`.
  - `_start_ai_turn()` schedules `ai_turn()` with `root.after(AI_DELAY_MS)`; the id is kept in `_after_id` and cancelled by `_cancel_ai_turn()` on restart / end of round.
  - `_end_turn()` compares hands when the deck is empty, otherwise hands over to the other player.
- **Effects**: `_apply_effect(player, card, guess, target)` resolves any card from either side: it handles protection, then dispatches to one method per card (`_guard`, `_priest`, `_baron`, `_handmaid`, `_prince`, `_king`, `_princess`); `_says(player, human_text, ai_text)` picks the log text. Guard/Priest/Baron/King have no effect on a protected opponent; a Prince aimed at a protected opponent is redirected to its player. `_force_discard()` draws the set-aside `reserve` when the deck is empty. Elimination goes through `_eliminate()` → `_award_round()`, which is idempotent thanks to `round_finished`; callers must check `round_finished` after applying an effect.
- **AI**: `_choose_ai_move()` scores both cards with `_score_ai_card()` (which dispatches to `_score_guard`, `_score_baron`, `_score_prince`, `_score_other`) from the cards it hasn't seen (`unseen_counts()`), protection, and `ai_known`: the human's card when the AI learned it (Priest, King, Baron tie), cleared when the human plays that value or is hit by a Prince. It returns the Guard guess and Prince target with the card.
- **Rendering**: `refresh()` is the single place that syncs widgets with the state (split into `_refresh_labels`, `_draw_deck`, `_draw_face_up`, `_draw_discards`, `_draw_hand`); it destroys and rebuilds the face-up cards, discard piles and hand cards each call. `log_event()` appends to `self.log` and to the History text of the side panel (`_build_side_panel`, which also holds the "cards not seen" counts updated by `_draw_reference`); `refresh()` scrolls the history, not `log_event()`, because `Text.see` is slow over hundreds of events in the simulation tests. The layout must fit a 1536x864 logical screen (Windows at 125 %): the footer is packed first with `side="bottom"` so it never gets cut off. Fonts go through the `FONT` (Poppins, replaced by `FALLBACK_FONT` Segoe UI by `use_installed_font()` when it is not installed) and `TITLE_FONT` (Georgia) constants; Poppins is taller than Segoe UI, so check the hand cards are not cut after a layout change.

## Commits

Start every commit message with the emoji from [gitmoji.dev](https://gitmoji.dev) that matches the change, as the character itself (not the `:code:`), followed by a space and the subject line. For example:

- `🐛 Fix ...` for a bug fix
- `✨ Add ...` for a new feature
- `💄 Update ...` for UI and style changes
- `♻️ Refactor ...` for a refactor
- `✅ Add tests ...` for tests
- `📝 Document ...` for documentation

One emoji per commit: pick the one for the main intent of the change. Commit only when asked, and never push until asked.
