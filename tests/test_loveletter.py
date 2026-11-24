"""Rule tests for LoveLetter.py.

The game runs in a hidden Tk window: dialogs, sounds and the AI's delay
are replaced so the rounds play synchronously.
"""

import random
import sys
import tempfile
import tkinter as tk
import unittest
from tkinter import ttk
from pathlib import Path
from collections import Counter
from unittest import mock

import LoveLetter as ll
from LoveLetter import AI, HUMAN


class GameTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def setUp(self):
        for widget in self.root.winfo_children():  # The previous test's game: one game in the window at a time
            widget.destroy()
        patches = [
            mock.patch.object(ll.messagebox, "showinfo"),
            mock.patch.object(ll.messagebox, "showwarning"),
            mock.patch.object(ll.messagebox, "askyesno", return_value=True),
            mock.patch.object(ll, "winsound", None),
            mock.patch.object(ll, "DRAW_STEPS", 0),  # No draw animation (see DrawAnimationTests)
            mock.patch.object(ll, "PORTRAIT_DIR", Path(tempfile.gettempdir()) / "no-loveletter-portraits"),
            # The AI plays as soon as its turn is scheduled.
            mock.patch.object(self.root, "after", side_effect=lambda _ms, fn: fn() or "id"),
            mock.patch.object(self.root, "after_cancel"),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        with mock.patch.object(ll.LoveLetterGame, "new_round"):
            self.game = ll.LoveLetterGame(self.root)

    def setup_round(self, human, drawn, ai, deck, face_up=(1, 1, 1), reserve=2):
        """Human turn with a chosen deal (deck: the last card is drawn first)."""
        g = self.game
        g._reset_round_state()
        g.round_finished = False
        g.round_number = 1
        g.deck = list(deck)
        g.reserve = reserve
        g.face_up = list(face_up)
        g.hands = {HUMAN: [human], AI: [ai]}
        g.log = []
        g.human_drawn = drawn
        g.current = HUMAN
        g.busy = False


class HumanCardTests(GameTestCase):
    def test_guard_correct_guess_knocks_out_the_ai(self):
        self.setup_round(human=4, drawn=1, ai=6, deck=[2, 3])
        with mock.patch.object(self.game, "ask_guard_guess", return_value=6):
            self.game.play_human(1)
        self.assertTrue(self.game.round_finished)
        self.assertEqual(self.game.scores, {HUMAN: 1, AI: 0})
        self.assertEqual(self.game.next_starter, HUMAN)

    def test_guard_wrong_guess_passes_the_turn(self):
        self.setup_round(human=4, drawn=1, ai=6, deck=[2, 3, 3])
        with mock.patch.object(self.game, "ask_guard_guess", return_value=5),                 mock.patch.object(self.game, "_start_ai_turn") as ai_turn:
            self.game.play_human(1)
        ai_turn.assert_called_once()
        self.assertEqual(self.game.scores, {HUMAN: 0, AI: 0})
        self.assertEqual(self.game.discards[HUMAN], [1])

    def test_guard_cancelled_plays_nothing(self):
        self.setup_round(human=4, drawn=1, ai=6, deck=[2, 3])
        with mock.patch.object(self.game, "ask_guard_guess", return_value=None):
            self.game.play_human(1)
        self.assertEqual(self.game.discards[HUMAN], [])
        self.assertEqual(self.game.human_drawn, 1)

    def test_guard_against_protected_ai_asks_nothing(self):
        self.setup_round(human=4, drawn=1, ai=6, deck=[2, 3, 3])
        self.game.protected[AI] = True
        with mock.patch.object(self.game, "ask_guard_guess") as ask,                 mock.patch.object(self.game, "_start_ai_turn"):
            self.game.play_human(1)
        ask.assert_not_called()
        self.assertFalse(self.game.round_finished)

    def test_prince_on_yourself_draws_a_new_card(self):
        self.setup_round(human=3, drawn=5, ai=2, deck=[1, 1, 4])
        self.game.current = HUMAN
        with mock.patch.object(self.game, "ask_target", return_value=HUMAN), \
                mock.patch.object(self.game, "_start_ai_turn"):
            self.game.play_human(1)
        self.assertEqual(self.game.discards[HUMAN], [5, 3])
        self.assertEqual(self.game.hands[HUMAN], [4])

    def test_prince_with_empty_deck_takes_the_set_aside_card(self):
        self.setup_round(human=3, drawn=5, ai=2, deck=[], reserve=7)
        with mock.patch.object(self.game, "ask_target", return_value=AI):
            self.game.play_human(1)
        self.assertEqual(self.game.discards[AI], [2])
        self.assertIsNone(self.game.reserve)
        # The deck is empty: hands are compared, 7 beats 3.
        self.assertEqual(self.game.scores, {HUMAN: 0, AI: 1})

    def test_prince_cannot_target_protected_ai(self):
        self.setup_round(human=3, drawn=5, ai=2, deck=[1, 1, 4])
        self.game.protected[AI] = True
        with mock.patch.object(self.game, "ask_target") as ask, \
                mock.patch.object(self.game, "_start_ai_turn"):
            self.game.play_human(1)
        ask.assert_not_called()
        self.assertEqual(self.game.hands[AI], [2])
        self.assertEqual(self.game.discards[HUMAN], [5, 3])

    def test_prince_making_ai_discard_the_princess_wins(self):
        self.setup_round(human=3, drawn=5, ai=8, deck=[1, 1])
        with mock.patch.object(self.game, "ask_target", return_value=AI):
            self.game.play_human(1)
        self.assertEqual(self.game.scores, {HUMAN: 1, AI: 0})

    def test_countess_is_forced(self):
        self.setup_round(human=7, drawn=6, ai=2, deck=[1, 1])
        self.game.play_human(1)
        ll.messagebox.showwarning.assert_called_once()
        self.assertEqual(self.game.discards[HUMAN], [])

    def test_princess_needs_confirmation(self):
        self.setup_round(human=8, drawn=4, ai=2, deck=[1, 1])
        ll.messagebox.askyesno.return_value = False
        self.game.play_human(0)
        self.assertEqual(self.game.discards[HUMAN], [])
        ll.messagebox.askyesno.return_value = True
        self.game.play_human(0)
        self.assertEqual(self.game.scores, {HUMAN: 0, AI: 1})

    def test_baron(self):
        self.setup_round(human=6, drawn=3, ai=2, deck=[1, 1])
        self.game.play_human(1)
        self.assertEqual(self.game.scores, {HUMAN: 1, AI: 0})

    def test_baron_tie_tells_the_ai_your_card(self):
        self.setup_round(human=4, drawn=3, ai=4, deck=[1, 1, 1])
        with mock.patch.object(self.game, "_start_ai_turn"):
            self.game.play_human(1)
        self.assertFalse(self.game.round_finished)
        self.assertEqual(self.game.known[AI][HUMAN], 4)

    def test_king_swaps_and_the_ai_remembers(self):
        self.setup_round(human=2, drawn=6, ai=5, deck=[1, 1])
        with mock.patch.object(self.game, "_start_ai_turn"):
            self.game.play_human(1)
        self.assertEqual(self.game.hands, {HUMAN: [5], AI: [2]})
        self.assertEqual(self.game.known[AI][HUMAN], 5)


class AiTests(GameTestCase):
    def test_ai_prince_does_not_target_protected_human(self):
        self.setup_round(human=8, drawn=None, ai=5, deck=[1, 1, 4])
        self.game.protected[HUMAN] = True
        _score, _guess, target = self.game._score_move(AI, 5, 4, {}, 1)
        self.assertEqual(target, AI)
        self.game._apply_effect(AI, 5, target=HUMAN)  # Even if asked, protection redirects it
        self.assertEqual(self.game.hands[HUMAN], [8])

    def test_ai_guard_uses_known_card(self):
        self.setup_round(human=6, drawn=None, ai=1, deck=[2, 2])
        self.game.known[AI][HUMAN] = 6
        index, guess, _target = self.game._choose_ai_move([1, 4])
        self.assertEqual((index, guess), (0, 6))

    def test_ai_avoids_losing_baron(self):
        self.setup_round(human=6, drawn=None, ai=3, deck=[2, 2])
        self.game.known[AI][HUMAN] = 7
        index, _guess, _target = self.game._choose_ai_move([3, 2])
        self.assertEqual(index, 1)

    def test_ai_never_plays_the_princess(self):
        self.setup_round(human=6, drawn=None, ai=8, deck=[2, 2])
        for other_card in range(1, 8):
            index, _g, _t = self.game._choose_ai_move([8, other_card])
            self.assertEqual(index, 1, other_card)

    def test_ai_plays_forced_countess(self):
        index, _g, _t = self.game._choose_ai_move([5, 7])
        self.assertEqual(index, 1)


class RoundTests(GameTestCase):
    def test_compare_hands_tiebreak_on_discards(self):
        self.setup_round(human=5, drawn=None, ai=5, deck=[])
        self.game.discards = {HUMAN: [1, 2], AI: [4]}
        self.game._compare_hands()
        self.assertEqual(self.game.scores, {HUMAN: 0, AI: 1})
        self.assertEqual(self.game.next_starter, AI)

    def test_full_draw_alternates_the_starter(self):
        self.setup_round(human=5, drawn=None, ai=5, deck=[])
        self.game.next_starter = HUMAN
        self.game._compare_hands()
        self.assertEqual(self.game.scores, {HUMAN: 0, AI: 0})
        self.assertEqual(self.game.next_starter, AI)

    def test_new_round_is_locked_during_a_round(self):
        self.setup_round(human=5, drawn=1, ai=2, deck=[1, 1])
        self.game.new_round()
        self.assertEqual(self.game.round_number, 1)

    def test_game_ends_at_target_score(self):
        self.game.scores = {HUMAN: ll.TARGET_SCORE - 1, AI: 0}
        self.setup_round(human=6, drawn=3, ai=2, deck=[1, 1])
        self.game.play_human(1)
        self.assertEqual(self.game.scores[HUMAN], ll.TARGET_SCORE)
        self.game.new_round()  # "New game"
        self.assertEqual(self.game.scores, {HUMAN: 0, AI: 0})
        self.assertEqual(self.game.round_number, 1)


class Edition2019Tests(GameTestCase):
    """2019 edition: Spy (0) and Chancellor (6), King 7, Countess 8, Princess 9."""

    def setUp(self):
        super().setUp()
        self.game._set_edition("2019")

    def test_values_start_at_zero_with_the_spy(self):
        ranks = self.game.ranks
        self.assertEqual(self.game._by_rank(self.game.card_counts)[0], ll.SPY)
        self.assertEqual([ranks[c] for c in (ll.CHANCELLOR, ll.KING, ll.COUNTESS, ll.PRINCESS)], [6, 7, 8, 9])
        self.assertEqual(sum(self.game.card_counts.values()), 21)
        self.assertEqual(ll.card_text(ll.KING, ranks), "King (7)")

    def test_baron_compares_2019_values(self):
        # Classic values would make the Chancellor (9) beat the King (6).
        self.setup_round(human=ll.CHANCELLOR, drawn=3, ai=ll.KING, deck=[1, 1])
        self.game.play_human(1)
        self.assertEqual(self.game.scores, {HUMAN: 0, AI: 1})

    def test_empty_deck_compares_2019_values(self):
        self.setup_round(human=ll.CHANCELLOR, drawn=None, ai=ll.KING, deck=[])
        self.game.discards = {HUMAN: [ll.SPY], AI: [ll.SPY]}
        self.game._compare_hands()
        self.assertEqual(self.game.scores, {HUMAN: 0, AI: 1})

    def test_chancellor_keeps_one_card_and_puts_two_at_the_bottom(self):
        self.setup_round(human=2, drawn=ll.CHANCELLOR, ai=3, deck=[1, 4, 5])
        self.game.known[AI][HUMAN] = 2
        with mock.patch.object(self.game, "ask_chancellor_keep", return_value=1) as ask,                 mock.patch.object(self.game, "_start_ai_turn"):
            self.game.play_human(1)
        ask.assert_called_once_with([2, 5, 4])
        self.assertEqual(self.game.hands[HUMAN], [5])
        self.assertEqual(self.game.deck, [2, 4, 1])  # Drawn from the end: 2 and 4 are at the bottom
        self.assertNotIn(HUMAN, self.game.known[AI])

    def test_chancellor_with_one_card_left(self):
        self.setup_round(human=2, drawn=ll.CHANCELLOR, ai=3, deck=[4])
        with mock.patch.object(self.game, "ask_chancellor_keep", return_value=None),                 mock.patch.object(self.game, "_start_ai_turn"):
            self.game.play_human(1)
        self.assertEqual(self.game.hands[HUMAN], [2])  # Closing the dialog keeps the card in hand
        self.assertEqual(self.game.deck, [4])

    def test_ai_chancellor_keeps_the_highest_value(self):
        self.assertEqual(self.game._choose_ai_chancellor_keep([ll.CHANCELLOR, ll.KING, 2]), 1)

    def test_guard_can_name_the_spy(self):
        self.setup_round(human=4, drawn=1, ai=ll.SPY, deck=[2, 3])
        with mock.patch.object(self.game, "ask_guard_guess", return_value=ll.SPY):
            self.game.play_human(1)
        self.assertEqual(self.game.scores, {HUMAN: 1, AI: 0})
        self.assertIn(self.game.ranks[ll.SPY], self.game._guessable())

    def test_only_spy_still_in_gains_a_token(self):
        self.setup_round(human=2, drawn=None, ai=ll.KING, deck=[])
        self.game.discards = {HUMAN: [ll.SPY], AI: [3]}
        self.game._compare_hands()
        self.assertEqual(self.game.scores, {HUMAN: 1, AI: 1})

    def test_no_spy_token_when_knocked_out_or_both_played_one(self):
        self.setup_round(human=2, drawn=None, ai=3, deck=[])
        self.game.discards = {HUMAN: [ll.SPY], AI: []}
        self.game._eliminate(HUMAN, "out")
        self.assertEqual(self.game.scores, {HUMAN: 0, AI: 1})
        self.setup_round(human=2, drawn=None, ai=3, deck=[])
        self.game.discards = {HUMAN: [ll.SPY], AI: [ll.SPY]}
        self.game._compare_hands()
        self.assertEqual(self.game.scores, {HUMAN: 0, AI: 2})

    def test_game_ends_at_six_tokens(self):
        self.game.scores = {HUMAN: 5, AI: 0}
        self.assertFalse(self.game._match_over())
        self.game.scores = {HUMAN: 6, AI: 0}
        self.assertTrue(self.game._match_over())


class PortraitTests(GameTestCase):
    """Pictures of the characters, read from PORTRAIT_DIR when the player supplies them."""

    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        patch = mock.patch.object(ll, "PORTRAIT_DIR", self.dir)
        patch.start()
        self.addCleanup(patch.stop)
        self.game._set_edition("premium", 5)

    def write_png(self, name, width=300, height=200):
        image = tk.PhotoImage(master=self.root, width=width, height=height)
        image.put("#3366aa", to=(0, 0, width, height))
        image.write(str(self.dir / name), format="png")

    def images(self, frame):
        widgets, found = [frame], []
        for widget in widgets:
            widgets.extend(widget.winfo_children())
            if isinstance(widget, tk.Label) and widget.cget("image"):
                found.append(widget)
        return found

    def test_card_shows_the_picture_cropped_and_keeps_its_emblem(self):
        self.write_png("dowager_queen.png")
        with mock.patch.dict(sys.modules, {"PIL": None}):  # Tk alone reads the PNG
            frame = self.game._make_card(self.root, ll.DOWAGER, command=lambda: None)
        [picture] = self.images(frame)
        size = self.game._portrait_size()
        photo = self.game._portraits[(ll.DOWAGER, size)]
        self.assertEqual((photo.width(), photo.height()), size)
        self.assertEqual(frame.winfo_children()[1].cget("text"), "Dowager Queen")  # The driver clicks it
        texts = [w.cget("text") for w in frame.winfo_children()[0].winfo_children()]
        self.assertEqual(texts, ["7", ll.CARD_EMBLEMS[ll.DOWAGER]])
        self.assertEqual(picture.bind("<Button-1>") != "", True)  # The picture is clickable too

    def test_small_picture_is_enlarged_to_fill_the_card(self):
        self.write_png("guard.png", width=30, height=20)
        size = self.game._portrait_size()
        with mock.patch.dict(sys.modules, {"PIL": None}):
            photo = self.game._portrait(ll.GUARD, size)
        self.assertEqual((photo.width(), photo.height()), size)

    def test_cards_without_a_readable_picture_keep_the_plain_layout(self):
        (self.dir / "priest.jpg").write_bytes(b"not an image")
        with mock.patch.dict(sys.modules, {"PIL": None}):
            frame = self.game._make_card(self.root, ll.PRIEST)
            self.assertEqual(self.images(frame), [])
            self.assertEqual(self.images(self.game._make_card(self.root, ll.BARON)), [])


class OpponentCardTests(GameTestCase):
    """The AI's card is always drawn in its panel: face down, then face up once revealed."""

    def ai_card(self, player=AI):
        """The widget drawn in the AI's card holder: a Canvas for its back, a card Frame for its face."""
        [widget] = self.game.opponent_widgets[player][4].winfo_children()
        return widget

    def card_texts(self):
        canvas = self.ai_card()
        self.assertIsInstance(canvas, tk.Canvas)
        return [canvas.itemcget(i, "text") for i in canvas.find_all() if canvas.type(i) == "text"], canvas

    def face_texts(self):
        face = self.ai_card()
        self.assertIsInstance(face, tk.Frame)
        widgets, texts = [face], []
        for widget in widgets:
            widgets.extend(widget.winfo_children())
            if isinstance(widget, tk.Label):
                texts.append(widget.cget("text"))
        return texts, face

    def test_every_card_has_the_same_size(self):
        g = self.game
        self.setup_round(human=4, drawn=1, ai=2, deck=[2, 3], face_up=(1, 5, 6))
        g.discards[HUMAN] = [3]
        g.refresh()
        self.root.update_idletasks()
        sizes = {(w.winfo_reqwidth(), w.winfo_reqheight()) for w in
                 [g.deck_canvas, self.ai_card()]
                 + [holder.winfo_children()[1] for holder in g.card_buttons.winfo_children()]
                 + [c for row in g.faceup_frame.winfo_children()[1:] for c in row.winfo_children()]}
        self.assertEqual(sizes, {ll.LARGE_CARDS})
        g._set_edition("2019", 5)
        self.assertEqual(g.card_size, ll.SMALL_CARDS)  # Two rows of AI panels: smaller cards

    def test_the_ai_card_the_deck_and_your_cards_share_one_vertical_axis(self):
        g = self.game
        self.setup_round(human=4, drawn=1, ai=2, deck=[2, 3])
        g.refresh()
        # A withdrawn window is not laid out: show it out of the screen for the measure.
        self.root.geometry("1180x800+-4000+-4000")
        self.root.deiconify()
        self.addCleanup(self.root.withdraw)
        self.root.update()

        def center(widget):
            return widget.winfo_rootx() + widget.winfo_width() / 2

        hand = g.card_buttons.winfo_children()
        middle_of_hand = (hand[0].winfo_rootx() + hand[-1].winfo_rootx() + hand[-1].winfo_width()) / 2
        axis = center(g.deck_canvas)
        self.assertAlmostEqual(center(self.ai_card()), axis, delta=2)
        self.assertAlmostEqual(middle_of_hand, axis, delta=2)

    def test_face_down_during_the_round_with_the_protection(self):
        self.setup_round(human=4, drawn=1, ai=ll.PRINCESS, deck=[2, 3])
        self.game.protected[AI] = True
        self.game.refresh()
        texts, canvas = self.card_texts()
        self.assertIn("♥", texts)  # The back of the card
        self.assertNotIn("8", texts)  # Its value stays hidden
        outlines = [canvas.itemcget(i, "outline") for i in canvas.find_all() if canvas.type(i) == "rectangle"]
        self.assertIn(ll.PROTECTED_COLOR, outlines)

    def test_face_up_at_the_end_of_the_round(self):
        self.setup_round(human=6, drawn=3, ai=2, deck=[1, 1])
        self.game.play_human(1)  # Baron: your King beats the Priest
        texts, _face = self.face_texts()
        self.assertIn("Priest", texts)
        self.assertIn(ll.CARD_EMBLEMS[2], texts)


class BoardChoiceTests(GameTestCase):
    """Targets are chosen by clicking the AI's card, values on a prompt over the table: no dialog."""

    def answer(self, *actions):
        """Run `actions` in turn, one each time the game waits for a choice."""
        steps = iter(actions)
        return mock.patch.object(self.root, "wait_variable", side_effect=lambda _var: next(steps)())

    def toplevels(self):
        return [w for w in self.root.winfo_children() if isinstance(w, tk.Toplevel)]

    def test_click_the_ai_then_name_a_value(self):
        g = self.game
        g._set_edition("2019", 4)
        g._build_opponents()
        g._reset_round_state()
        ai2 = ll.AI_PLAYERS[1]
        g.round_finished, g.round_number = False, 1
        g.deck, g.reserve = [2, 2, 3, 3], 2
        g.hands = {HUMAN: [4], AI: [3], ai2: [ll.KING], ll.AI_PLAYERS[2]: [2]}
        g.human_drawn, g.current, g.busy = ll.GUARD, HUMAN, False
        prompts = []

        def pick_target():
            self.assertEqual(g.choice["targets"], [AI, ai2, ll.AI_PLAYERS[2]])
            self.assertEqual(g.opponent_widgets[ai2][0].cget("highlightbackground"), ll.CARD_BORDER_HOVER)
            g._player_clicked(HUMAN)  # Not a target of the Guard: ignored
            self.assertIsNone(g.choice["result"])
            g._player_clicked(ai2)

        def pick_value():
            prompts.append(g.prompt)
            shown = [card for card, _widget in g.prompt_cards]
            self.assertEqual(shown, [ll.SPY, ll.PRIEST, ll.BARON, ll.HANDMAID, ll.PRINCE, ll.CHANCELLOR,
                                     ll.KING, ll.COUNTESS, ll.PRINCESS])  # Every card of the deck but the Guard
            king = dict(g.prompt_cards)[ll.KING]
            self.assertEqual(king.cget("cursor"), "hand2")  # Clickable (the hidden test window gets no clicks)
            g._resolve_choice(g.ranks[ll.KING])  # What the click on the King does

        with self.answer(pick_target, pick_value), mock.patch.object(g, "_start_ai_turn"):
            g.play_human(1)
        self.assertEqual(g.out, {ai2})
        self.assertEqual(self.toplevels(), [])
        self.assertIsNone(g.choice)
        self.assertIsNone(g.prompt)  # The prompt over the table is gone

    def test_your_own_card_chooses_yourself_for_the_prince(self):
        self.setup_round(human=3, drawn=5, ai=2, deck=[1, 1, 4])
        with self.answer(lambda: self.game.play_human(0)), mock.patch.object(self.game, "_start_ai_turn"):
            self.game.play_human(1)
        self.assertEqual(self.game.discards[HUMAN], [5, 3])
        self.assertEqual(self.game.hands[HUMAN], [4])

    def test_the_cross_cancels_and_there_is_no_cancel_button(self):
        self.setup_round(human=4, drawn=ll.GUARD, ai=2, deck=[1, 1, 4])

        def close():
            widgets = [self.game.prompt]
            for widget in widgets:
                widgets.extend(widget.winfo_children())
            self.assertFalse([w for w in widgets if isinstance(w, ttk.Button)])
            self.assertEqual(self.game.prompt_close.cget("text"), "✕")
            self.game._cancel_choice()  # What a click on the cross does

        with self.answer(close):
            self.game.play_human(1)
        self.assertEqual(self.game.discards[HUMAN], [])
        self.assertIsNone(self.game.choice)

    def test_escape_cancels_and_nothing_is_played(self):
        self.setup_round(human=3, drawn=5, ai=2, deck=[1, 1, 4])
        with self.answer(self.game._cancel_choice):
            self.game.play_human(1)
        self.assertEqual(self.game.discards[HUMAN], [])
        self.assertEqual(self.game.human_drawn, 5)
        self.assertIsNone(self.game.choice)

    def test_priest_turns_the_ai_card_face_up_without_a_message_box(self):
        self.setup_round(human=4, drawn=2, ai=ll.KING, deck=[1, 1, 3])
        with mock.patch.object(self.game, "_start_ai_turn"):
            self.game.play_human(1)
        ll.messagebox.showinfo.assert_not_called()
        self.game.refresh()  # Done by the AI's turn, patched out here
        [face] = self.game.opponent_widgets[AI][4].winfo_children()
        self.assertIsInstance(face, tk.Frame)  # Face up, not the back's canvas
        self.assertEqual(face.winfo_children()[1].cget("text"), "King")
        self.assertEqual(face.cget("highlightbackground"), ll.KNOWN_COLOR)


class DrawAnimationTests(GameTestCase):
    def test_drawn_card_lands_in_your_hand_before_you_can_play(self):
        g = self.game
        self.setup_round(human=4, drawn=None, ai=2, deck=[1, 3])
        g.round_finished = False
        steps = []
        with mock.patch.object(ll, "DRAW_STEPS", 3),                 mock.patch.object(g, "_human_card_drawn", wraps=g._human_card_drawn) as landed:
            g.root.after.side_effect = lambda _ms, fn: steps.append(fn) or "id"  # Run the steps by hand
            g._start_human_turn()
            self.assertTrue(g.busy)  # The card is flying: no card can be played yet
            self.assertIsNotNone(g.draw_slot)
            g.play_human(1)
            self.assertEqual(g.discards[HUMAN], [])
            while steps:
                steps.pop(0)()
            landed.assert_called_once()
        self.assertFalse(g.busy)
        self.assertIsNone(g._flyer)
        self.assertEqual(g.human_drawn, 3)

    def test_ai_draw_flies_to_its_panel_then_the_ai_plays(self):
        g = self.game
        self.setup_round(human=4, drawn=None, ai=2, deck=[1, 3, 1])
        steps = []
        with mock.patch.object(ll, "DRAW_STEPS", 3), mock.patch.object(g, "ai_turn") as ai_turn:
            g.root.after.side_effect = lambda _ms, fn: steps.append(fn) or "id"
            g._start_ai_turn(AI)
            self.assertIsNotNone(g._flyer)
            while steps:
                steps.pop(0)()
        ai_turn.assert_called_once()
        self.assertIsNone(g._flyer)

    def test_restart_cancels_the_animation(self):
        g = self.game
        self.setup_round(human=4, drawn=None, ai=2, deck=[1, 3])
        with mock.patch.object(ll, "DRAW_STEPS", 3):
            g.root.after.side_effect = lambda _ms, fn: "id"  # The steps never run
            g._start_human_turn()
            self.assertIsNotNone(g._flyer)
            g._cancel_ai_turn()
        self.assertIsNone(g._flyer)


class MultiplayerTests(GameTestCase):
    """More than two players: seats, targets, knock-outs and shared rounds."""

    def setUp(self):
        super().setUp()
        self.game._set_edition("2019", 4)
        self.game._reset_round_state()
        self.ai2, self.ai3 = ll.AI_PLAYERS[1], ll.AI_PLAYERS[2]

    def deal(self, human, drawn, ais, deck):
        g = self.game
        g.round_finished = False
        g.round_number = 1
        g.deck, g.reserve = list(deck), 2
        g.hands = {HUMAN: [human], **{p: [c] for p, c in zip(g.players[1:], ais)}}
        g.human_drawn, g.current, g.busy = drawn, HUMAN, False

    def test_players_and_target_score(self):
        g = self.game
        self.assertEqual(g.players, [HUMAN, AI, self.ai2, self.ai3])
        self.assertEqual(g.target_score, 4)
        g._set_edition("classic", 6)  # Out of range: kept to the classic maximum
        self.assertEqual(len(g.players), 4)
        g._set_edition("premium", 2)
        self.assertEqual((len(g.players), g.target_score), (5, 3))

    def test_no_face_up_cards_with_more_than_two_players(self):
        g = self.game
        g.round_finished = True
        with mock.patch.object(g, "_start_turn"):
            g.new_round()
        self.assertEqual(g.face_up, [])
        self.assertEqual(len(g.deck), 21 - 1 - 4)

    def test_guard_asks_the_target_then_knocks_out_without_ending_the_round(self):
        self.deal(human=4, drawn=1, ais=[3, 6, 2], deck=[2, 2, 3, 3, 4])
        with mock.patch.object(self.game, "ask_target", return_value=self.ai2) as ask, \
                mock.patch.object(self.game, "ask_guard_guess", return_value=7), \
                mock.patch.object(self.game, "_start_ai_turn") as ai_turn:
            self.game.play_human(1)
        self.assertEqual(ask.call_args.args[1], [AI, self.ai2, self.ai3])
        self.assertEqual(self.game.out, {self.ai2})
        self.assertFalse(self.game.round_finished)
        ai_turn.assert_called_once_with(AI)

    def test_knocked_out_players_are_skipped(self):
        g = self.game
        g.out = {AI}
        self.assertEqual(g._next_active(HUMAN), self.ai2)
        self.assertEqual(g._next_active(self.ai3), HUMAN)
        self.assertNotIn(AI, g._targets(HUMAN, ll.GUARD))

    def test_last_player_standing_wins_the_round(self):
        self.deal(human=4, drawn=1, ais=[3, 6, 2], deck=[2, 2])
        g = self.game
        g.out = {AI, self.ai3}
        g._eliminate(HUMAN, "out")
        self.assertTrue(g.round_finished)
        self.assertEqual(g.scores[self.ai2], 1)
        self.assertEqual(g.next_starter, self.ai2)

    def test_tied_players_all_score_in_the_2019_edition(self):
        self.deal(human=5, drawn=None, ais=[5, 2, 5], deck=[])
        g = self.game
        g.discards[HUMAN], g.discards[self.ai3] = [3], [1, 2]
        g._compare_hands()
        self.assertEqual([g.scores[p] for p in g.players], [1, 0, 0, 1])
        self.assertEqual(g.next_starter, HUMAN)

    def test_king_between_two_ais_moves_what_the_others_knew(self):
        self.deal(human=4, drawn=None, ais=[6, 3, 2], deck=[1])
        g = self.game
        g.known[HUMAN][self.ai2] = 3
        g._king(AI, self.ai2)
        self.assertEqual((g.hands[AI], g.hands[self.ai2]), ([3], [6]))
        self.assertEqual(g.known[HUMAN], {AI: 3})
        self.assertEqual(g.known[AI][self.ai2], 6)

    def test_ai_targets_the_player_it_knows(self):
        self.deal(human=4, drawn=None, ais=[1, 3, 2], deck=[1, 1])
        self.game.known[AI][self.ai3] = ll.PRINCESS
        index, guess, target = self.game._choose_ai_move([ll.GUARD, 3], AI)
        self.assertEqual((index, guess, target), (0, 9, self.ai3))

    def test_ais_finish_the_round_when_you_are_out(self):
        self.deal(human=ll.PRINCESS, drawn=4, ais=[3, 6, 2], deck=[1, 2, 3, 4, 5, 1, 2])
        self.game.play_human(0)  # The Princess: you are out, the AIs play on (synchronously here)
        self.assertIn(HUMAN, self.game.out)
        self.assertTrue(self.game.round_finished)


class PremiumTests(GameTestCase):
    """Premium edition, five players."""

    def setUp(self):
        super().setUp()
        self.game._set_edition("premium", 5)
        self.game._reset_round_state()
        self.ais = ll.AI_PLAYERS[:4]

    def deal(self, human, drawn, ais, deck=(1, 1, 1, 1)):
        g = self.game
        g.round_finished = False
        g.round_number = 1
        g.deck, g.reserve = list(deck), 2
        g.hands = {HUMAN: [human], **{p: [c] for p, c in zip(self.ais, ais)}}
        g.human_drawn, g.current, g.busy = drawn, HUMAN, False

    def play(self, index=1, targets=(AI,), guess=None):
        answers = iter(targets)
        with mock.patch.object(self.game, "ask_target", side_effect=lambda *_a, **_k: next(answers)), \
                mock.patch.object(self.game, "ask_guard_guess", return_value=guess), \
                mock.patch.object(self.game, "_start_ai_turn"):
            self.game.play_human(index)

    def test_deck_and_values(self):
        g = self.game
        self.assertEqual(sum(g.card_counts.values()), 32)
        self.assertEqual(g.card_counts[ll.GUARD], 8)
        self.assertEqual(g.ranks[ll.BISHOP], 9)
        self.assertIn(0, g._guessable())  # The Guard can name the Assassin and the Jester

    def test_guard_names_a_value_shared_by_two_cards(self):
        self.deal(human=4, drawn=ll.GUARD, ais=[ll.CARDINAL, 3, 3, 3])
        self.play(guess=2)
        self.assertIn(AI, self.game.out)

    def test_guard_on_the_assassin_knocks_out_its_player(self):
        self.deal(human=4, drawn=ll.GUARD, ais=[ll.ASSASSIN, 3, 3, 3], deck=[1, 1, 5])
        self.play(guess=7)
        self.assertIn(HUMAN, self.game.out)
        self.assertEqual(self.game.discards[AI], [ll.ASSASSIN])
        self.assertEqual(self.game.hands[AI], [5])

    def test_dowager_queen_knocks_out_the_higher_card(self):
        self.deal(human=2, drawn=ll.DOWAGER, ais=[ll.KING, 3, 3, 3])
        self.play()
        self.assertEqual(self.game.out, {AI})  # Your Priest (2) against the King (6): the King is out

    def test_bishop_gains_a_token_and_the_round_goes_on(self):
        self.deal(human=4, drawn=ll.BISHOP, ais=[ll.KING, 3, 3, 3], deck=[1, 1, 5])
        self.play(guess=6)
        self.assertEqual(self.game.scores[HUMAN], 1)
        self.assertFalse(self.game.round_finished)
        self.assertEqual(self.game.hands[AI], [ll.KING])  # The AI keeps a high card

    def test_bishop_loses_to_the_princess_and_counts_add_one(self):
        g = self.game
        self.deal(human=ll.BISHOP, drawn=None, ais=[ll.PRINCESS, 1, 1, 1], deck=[])
        g.out = set(self.ais[1:])
        g._compare_hands()
        self.assertEqual(g.scores[AI], 1)
        g._reset_round_state()
        self.deal(human=ll.COUNTESS, drawn=None, ais=[ll.PRINCESS, 1, 1, 1], deck=[])
        g.out = set(self.ais[1:])
        g.discards[HUMAN] = [ll.COUNT, ll.COUNT]
        g._compare_hands()
        self.assertEqual(g.scores[HUMAN], 1)  # 7 + 2 Counts beats the Princess (8)

    def test_constable_gives_a_token_when_knocked_out(self):
        self.deal(human=4, drawn=None, ais=[3, 3, 3, 3])
        g = self.game
        g.discards[AI] = [ll.CONSTABLE]
        g._eliminate(AI, "out")
        self.assertEqual(g.scores[AI], 1)

    def test_jester_token_pays_when_its_holder_wins(self):
        self.deal(human=4, drawn=None, ais=[3, 3, 3, 3])
        g = self.game
        g._apply_effect(HUMAN, ll.JESTER, target=AI)
        self.assertEqual(g.jester, (HUMAN, AI))
        g.out = set(self.ais[1:])
        g._eliminate(HUMAN, "out")
        self.assertEqual((g.scores[AI], g.scores[HUMAN]), (1, 1))

    def test_sycophant_forces_the_next_target(self):
        self.deal(human=4, drawn=None, ais=[3, 3, 3, 3])
        g = self.game
        g._apply_effect(AI, ll.SYCOPHANT, target=self.ais[2])
        self.assertEqual(g._targets(HUMAN, ll.PRIEST), [self.ais[2]])
        g._apply_effect(HUMAN, ll.PRIEST, target=AI)  # Redirected to the Sycophant's choice
        self.assertEqual(g.known[HUMAN], {self.ais[2]: 3})
        self.assertIsNone(g.forced)

    def test_cardinal_swaps_two_other_players_and_looks(self):
        self.deal(human=4, drawn=ll.CARDINAL, ais=[ll.KING, 3, 3, 1])
        self.play(targets=[AI, self.ais[3]])
        self.assertEqual((self.game.hands[AI], self.game.hands[self.ais[3]]), ([1], [ll.KING]))
        self.assertEqual(self.game.known[HUMAN], {AI: 1})

    def test_baroness_looks_at_two_hands(self):
        self.deal(human=4, drawn=ll.BARONESS, ais=[ll.KING, 3, 5, 1])
        self.play(targets=[AI, self.ais[2]])
        self.assertEqual(self.game.known[HUMAN], {AI: ll.KING, self.ais[2]: 5})


class SimulationTests(GameTestCase):
    """Random games: no crash, and every card of the deck stays accounted for."""

    def cards_in_play(self):
        g = self.game
        cards = g.deck + g.face_up
        for p in g.players:
            cards += g.hands[p] + g.discards[p]
        if g.reserve is not None:
            cards.append(g.reserve)
        if g.human_drawn is not None:
            cards.append(g.human_drawn)
        return Counter(cards)

    def test_random_games(self):
        # Rendering is skipped to keep the test fast: test_random_game_with_rendering covers it.
        with mock.patch.object(self.game, "refresh"):
            self.play_random_games(games=30, seed=1234)

    def test_random_games_2019_edition(self):
        self.game.edition_var.set(ll.EDITIONS["2019"]["name"])  # Applied by restart()
        with mock.patch.object(self.game, "refresh"):
            self.play_random_games(games=20, seed=2019)

    def test_random_games_with_more_players(self):
        with mock.patch.object(self.game, "refresh"):
            for edition, players in (("classic", 4), ("2019", 6)):
                self.game.edition_var.set(ll.EDITIONS[edition]["name"])
                self.game.players_var.set(players)
                self.play_random_games(games=8, seed=players)

    def test_random_games_premium_edition(self):
        self.game.edition_var.set(ll.EDITIONS["premium"]["name"])
        with mock.patch.object(self.game, "refresh"):
            for players in (5, 8):
                self.game.players_var.set(players)
                self.play_random_games(games=8, seed=players)

    def test_random_game_with_rendering(self):
        self.play_random_games(games=1, seed=99)
        # Several AI panels, knocked-out players and the Premium cards on screen
        self.game.edition_var.set(ll.EDITIONS["premium"]["name"])
        self.game.players_var.set(5)
        self.play_random_games(games=1, seed=5)

    def play_random_games(self, games, seed):
        rng = random.Random(seed)
        random.seed(seed)
        g = self.game
        g.ask_guard_guess = lambda _cards, _card, _target: rng.choice(g._guessable())
        g.ask_target = lambda _card, targets, *_a, optional=False, **_k: rng.choice(
            targets + (["none"] if optional else []))
        g.ask_chancellor_keep = lambda cards: rng.randrange(len(cards))
        for _game in range(games):
            g.restart()
            while True:
                for _turn in range(40):
                    self.assertEqual(self.cards_in_play(), Counter(g.card_counts))
                    if g.round_finished:
                        break
                    self.assertEqual(g.current, HUMAN)
                    g.play_human(rng.randrange(2))
                else:
                    self.fail("the round never ended")
                if g._match_over():
                    break  # new_round() would start another game
                g.new_round()


if __name__ == "__main__":
    unittest.main()
