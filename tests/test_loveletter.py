"""Rule tests for LoveLetter.py.

The game runs in a hidden Tk window: dialogs, sounds and the AI's delay
are replaced so the rounds play synchronously.
"""

import random
import tkinter as tk
import unittest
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
        patches = [
            mock.patch.object(ll.messagebox, "showinfo"),
            mock.patch.object(ll.messagebox, "showwarning"),
            mock.patch.object(ll.messagebox, "askyesno", return_value=True),
            mock.patch.object(ll, "winsound", None),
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
        g.round_finished = False
        g.round_number = 1
        g.deck = list(deck)
        g.reserve = reserve
        g.face_up = list(face_up)
        g.hands = {HUMAN: [human], AI: [ai]}
        g.discards = {HUMAN: [], AI: []}
        g.protected = {HUMAN: False, AI: False}
        g.ai_known = None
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
        with mock.patch.object(self.game, "ask_prince_target", return_value=HUMAN), \
                mock.patch.object(self.game, "_start_ai_turn"):
            self.game.play_human(1)
        self.assertEqual(self.game.discards[HUMAN], [5, 3])
        self.assertEqual(self.game.hands[HUMAN], [4])

    def test_prince_with_empty_deck_takes_the_set_aside_card(self):
        self.setup_round(human=3, drawn=5, ai=2, deck=[], reserve=7)
        with mock.patch.object(self.game, "ask_prince_target", return_value=AI):
            self.game.play_human(1)
        self.assertEqual(self.game.discards[AI], [2])
        self.assertIsNone(self.game.reserve)
        # The deck is empty: hands are compared, 7 beats 3.
        self.assertEqual(self.game.scores, {HUMAN: 0, AI: 1})

    def test_prince_cannot_target_protected_ai(self):
        self.setup_round(human=3, drawn=5, ai=2, deck=[1, 1, 4])
        self.game.protected[AI] = True
        with mock.patch.object(self.game, "ask_prince_target") as ask, \
                mock.patch.object(self.game, "_start_ai_turn"):
            self.game.play_human(1)
        ask.assert_not_called()
        self.assertEqual(self.game.hands[AI], [2])
        self.assertEqual(self.game.discards[HUMAN], [5, 3])

    def test_prince_making_ai_discard_the_princess_wins(self):
        self.setup_round(human=3, drawn=5, ai=8, deck=[1, 1])
        with mock.patch.object(self.game, "ask_prince_target", return_value=AI):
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
        self.assertEqual(self.game.ai_known, 4)

    def test_king_swaps_and_the_ai_remembers(self):
        self.setup_round(human=2, drawn=6, ai=5, deck=[1, 1])
        with mock.patch.object(self.game, "_start_ai_turn"):
            self.game.play_human(1)
        self.assertEqual(self.game.hands, {HUMAN: [5], AI: [2]})
        self.assertEqual(self.game.ai_known, 5)


class AiTests(GameTestCase):
    def test_ai_prince_does_not_target_protected_human(self):
        self.setup_round(human=8, drawn=None, ai=5, deck=[1, 1, 4])
        self.game.protected[HUMAN] = True
        _score, _guess, target = self.game._score_ai_card(5, 4, None, True, {}, 1)
        self.assertEqual(target, AI)
        self.game._apply_effect(AI, 5, target=HUMAN)  # Even if asked, protection redirects it
        self.assertEqual(self.game.hands[HUMAN], [8])

    def test_ai_guard_uses_known_card(self):
        self.setup_round(human=6, drawn=None, ai=1, deck=[2, 2])
        self.game.ai_known = 6
        index, guess, _target = self.game._choose_ai_move([1, 4])
        self.assertEqual((index, guess), (0, 6))

    def test_ai_avoids_losing_baron(self):
        self.setup_round(human=6, drawn=None, ai=3, deck=[2, 2])
        self.game.ai_known = 7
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


class SimulationTests(GameTestCase):
    """Random games: no crash, and all 16 cards stay accounted for."""

    def cards_in_play(self):
        g = self.game
        cards = g.deck + g.face_up + g.hands[HUMAN] + g.hands[AI] + g.discards[HUMAN] + g.discards[AI]
        if g.reserve is not None:
            cards.append(g.reserve)
        if g.human_drawn is not None:
            cards.append(g.human_drawn)
        return Counter(cards)

    def test_random_games(self):
        # Rendering is skipped to keep the test fast: test_random_game_with_rendering covers it.
        with mock.patch.object(self.game, "refresh"):
            self.play_random_games(games=30, seed=1234)

    def test_random_game_with_rendering(self):
        self.play_random_games(games=1, seed=99)

    def play_random_games(self, games, seed):
        rng = random.Random(seed)
        random.seed(seed)
        g = self.game
        g.ask_guard_guess = lambda _cards: rng.choice(ll.GUESSABLE)
        g.ask_prince_target = lambda _kept: rng.choice([HUMAN, AI])
        for _game in range(games):
            g.restart()
            while not g._match_over():
                for _turn in range(40):
                    self.assertEqual(self.cards_in_play(), Counter(ll.CARD_COUNTS))
                    if g.round_finished:
                        break
                    self.assertEqual(g.current, HUMAN)
                    g.play_human(rng.randrange(2))
                else:
                    self.fail("the round never ended")
                g.new_round()


if __name__ == "__main__":
    unittest.main()
