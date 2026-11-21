"""
LOVE LETTER — Tkinter adaptation

One human player against one AI.
Classic rules with the 16-card deck (2-player variant).

Run:
    python LoveLetter.py

No third-party dependency: Python 3 + Tkinter (system sounds on Windows).
"""

import random
import tkinter as tk
from collections import Counter
from tkinter import font as tkfont, messagebox, ttk

try:
    import winsound
except ImportError:  # winsound only exists on Windows: the game stays silent elsewhere
    winsound = None


# ---------------------------------------------------------------------------
# Cards and rules
# ---------------------------------------------------------------------------

CARD_INFO = {
    1: ("Guard", "Name a non-Guard card: if your opponent holds it, they are out."),
    2: ("Priest", "Secretly look at your opponent's hand."),
    3: ("Baron", "Compare hands with your opponent: the lower card is out."),
    4: ("Handmaid", "You are protected until your next turn."),
    5: ("Prince", "Choose a player (you included): they discard their hand and draw a new card."),
    6: ("King", "Trade hands with your opponent."),
    7: ("Countess", "Must be discarded if you also hold the King or the Prince."),
    8: ("Princess", "If you discard her, you are out."),
}

CARD_COUNTS = {1: 5, 2: 2, 3: 2, 4: 2, 5: 2, 6: 1, 7: 1, 8: 1}
GUESSABLE = list(range(2, 9))  # The Guard cannot name a Guard
FACE_UP_CARDS = 3  # 2-player variant: three cards removed face up at the start of each round

TARGET_SCORE = 7  # Tokens of affection needed to win the game
AI_DELAY_MS = 900  # Pause before the AI plays, so the player can follow
SIDE_WIDTH = 270  # Width of the side panel (cards left and history)

HUMAN, AI = "human", "ai"

CARD_COLORS = {1: "#e9e1d0", 2: "#dce8ef", 3: "#e9d9b9", 4: "#d8ead9",
               5: "#f0d7b9", 6: "#e5d5ec", 7: "#f0cbd8", 8: "#f3d5d2"}
# Emblem drawn on each card (symbols, no artwork needed)
CARD_EMBLEMS = {1: "⚔", 2: "☀", 3: "⚖", 4: "✿", 5: "♞", 6: "♚", 7: "❦", 8: "♛"}
CARD_BORDER = "#d7bd8b"
CARD_BORDER_HOVER = "#ffcf5a"

FELT, FELT_DARK, PANEL = "#145044", "#0d4238", "#1c5b4c"
HUMAN_PANEL, HEADER = "#4d3450", "#172d2a"
FONT = "Poppins"  # Falls back to FALLBACK_FONT where Poppins is not installed (see use_installed_font)
FALLBACK_FONT = "Segoe UI"
TITLE_FONT = "Georgia"
EMBLEM_FONT = "Segoe UI Symbol"  # Has every emblem glyph; Tk substitutes a font elsewhere


def use_installed_font(root):
    """Keep Poppins if it is installed, otherwise switch to the fallback font (needs a Tk root)."""
    global FONT
    if FONT not in tkfont.families(root):
        FONT = FALLBACK_FONT


def other(player):
    return AI if player == HUMAN else HUMAN


def card_name(card):
    return CARD_INFO[card][0]


def card_text(card):
    return f"{card_name(card)} ({card})"


def unseen_counts(visible):
    """Copies of each value that are not among the `visible` cards."""
    counts = Counter(CARD_COUNTS)
    counts.subtract(visible)
    return counts


# ---------------------------------------------------------------------------
# Game
# ---------------------------------------------------------------------------

class LoveLetterGame:
    def __init__(self, root):
        self.root = root
        use_installed_font(root)
        self.scores = {HUMAN: 0, AI: 0}
        self.round_number = 0
        self.next_starter = HUMAN
        self.sound_enabled = tk.BooleanVar(value=True)
        self._after_id = None

        # Round state, set by new_round().
        self.deck, self.reserve, self.face_up = [], None, []
        self.hands = {HUMAN: [], AI: []}
        self.discards = {HUMAN: [], AI: []}
        self.protected = {HUMAN: False, AI: False}
        self.human_drawn = None
        self.ai_known = None  # Human card the AI knows (Priest, King, Baron tie)
        self.current = "done"
        self.busy = True
        self.round_finished = True
        self.log = []

        self._build_ui()
        self._bind_keys()
        self.new_round()

    # --- Interface ---------------------------------------------------------

    def _build_ui(self):
        # Layout inspired by digital game boards: felt, distinct play areas,
        # and cards drawn like real cards.
        self.root.title("Love Letter — The Palace of Hearts")
        self.root.geometry("1180x800")
        self.root.minsize(960, 720)
        self.root.configure(bg="#123d35")
        self._icon = self._heart_icon()
        self.root.iconphoto(True, self._icon)

        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TButton", font=(FONT, 10, "bold"), padding=8)
        style.configure("TCheckbutton", background=FELT, foreground="#f5e8cb",
                        font=(FONT, 10, "bold"))
        style.map("TCheckbutton", background=[("active", FELT)])

        header = tk.Frame(self.root, bg=HEADER, padx=24, pady=12)
        header.pack(fill="x")
        tk.Label(header, text="♥  LOVE LETTER", bg=HEADER, fg="#f5d9ad",
                 font=(TITLE_FONT, 26, "bold")).pack(side="left")
        tk.Label(header, text="THE PALACE OF HEARTS", bg=HEADER, fg="#b9d7ca",
                 font=(FONT, 10, "bold")).pack(side="left", padx=18, pady=(12, 0))
        # Segoe UI Symbol draws the hearts at full size (Poppins has no heart glyph)
        self.score_label = tk.Label(header, text="", bg=HEADER, fg="#fff5df",
                                    font=(EMBLEM_FONT, 15, "bold"))
        self.score_label.pack(side="right")

        body = tk.Frame(self.root, bg=FELT, padx=22, pady=6)
        body.pack(fill="both", expand=True)

        # Packed first, at the bottom, so it stays visible on small screens.
        footer = tk.Frame(body, bg=FELT)
        footer.pack(side="bottom", fill="x", pady=(6, 0))
        self.new_button = ttk.Button(footer, text="New round", command=self.new_round)
        self.new_button.pack(side="left")
        ttk.Button(footer, text="Rules (F1)", command=self.show_rules).pack(side="left", padx=8)
        ttk.Checkbutton(footer, text="Sounds", variable=self.sound_enabled).pack(side="left", padx=8)
        ttk.Button(footer, text="Restart", command=self.restart).pack(side="right")

        self.status = tk.Label(body, text="", bg=FELT, fg="#ffe6b8",
                               font=(FONT, 15, "bold"), wraplength=1100)
        self.status.pack(fill="x", pady=(0, 4))

        self._build_side_panel(body)
        main = tk.Frame(body, bg=FELT)
        main.pack(side="left", fill="both", expand=True)

        # Opponent area
        ai_panel = tk.Frame(main, bg=PANEL, padx=18, pady=6,
                            highlightthickness=2, highlightbackground="#4b8c75")
        ai_panel.pack(fill="x", pady=2)
        top_ai = tk.Frame(ai_panel, bg=PANEL)
        top_ai.pack(fill="x")
        tk.Label(top_ai, text="♛  OPPONENT / AI", bg=PANEL, fg="#f5d9ad",
                 font=(TITLE_FONT, 14, "bold")).pack(side="left")
        self.ai_protection_label = tk.Label(top_ai, text="", bg=PANEL, fg="#a9f0d0",
                                            font=(FONT, 10, "bold"))
        self.ai_protection_label.pack(side="right")
        self.ai_hand_label = tk.Label(top_ai, text="", bg=PANEL, fg="#f5f1df",
                                      font=(FONT, 11))
        self.ai_hand_label.pack(side="left", padx=24)
        self.ai_discards_label = tk.Label(top_ai, text="", bg=PANEL, fg="#c5e1d4",
                                          font=(FONT, 10))
        self.ai_discards_label.pack(side="right", padx=16)

        # Central board: face-up cards, deck and discard piles.
        table = tk.Frame(main, bg=FELT_DARK, padx=18, pady=6,
                         highlightthickness=2, highlightbackground="#347565")
        table.pack(fill="both", expand=True, pady=4)
        table_cards = tk.Frame(table, bg=FELT_DARK)
        table_cards.pack(fill="both", expand=True)
        self.faceup_frame = tk.Frame(table_cards, bg=FELT_DARK)
        self.faceup_frame.pack(side="left", expand=True, fill="both")
        middle = tk.Frame(table_cards, bg=FELT_DARK)
        middle.pack(side="left", padx=22)
        self.deck_canvas = tk.Canvas(middle, width=112, height=150, bg=FELT_DARK,
                                     highlightthickness=0)
        self.deck_canvas.pack()
        self.deck_label = tk.Label(middle, text="", bg=FELT_DARK, fg="#f5e8cb",
                                   font=(FONT, 10, "bold"))
        self.deck_label.pack(pady=2)
        self.reserve_label = tk.Label(middle, text="", bg=FELT_DARK, fg="#b7d9c9",
                                      font=(FONT, 9))
        self.reserve_label.pack()
        self.discard_area = tk.Frame(table_cards, bg=FELT_DARK)
        self.discard_area.pack(side="right", expand=True, fill="both")

        # Player area
        human_panel = tk.Frame(main, bg=HUMAN_PANEL, padx=18, pady=6,
                               highlightthickness=2, highlightbackground="#a67a91")
        human_panel.pack(fill="x", pady=2)
        player_top = tk.Frame(human_panel, bg=HUMAN_PANEL)
        player_top.pack(fill="x")
        tk.Label(player_top, text="♥  YOUR HAND", bg=HUMAN_PANEL, fg="#ffe0e8",
                 font=(TITLE_FONT, 14, "bold")).pack(side="left")
        self.human_protection_label = tk.Label(player_top, text="", bg=HUMAN_PANEL,
                                               fg="#a9f0d0", font=(FONT, 10, "bold"))
        self.human_protection_label.pack(side="right")
        self.human_discards_label = tk.Label(player_top, text="", bg=HUMAN_PANEL,
                                             fg="#e4cddd", font=(FONT, 10))
        self.human_discards_label.pack(side="right", padx=16)
        self.card_buttons = tk.Frame(human_panel, bg=HUMAN_PANEL)
        self.card_buttons.pack(fill="x", pady=(2, 0))

    def _build_side_panel(self, body):
        """Right column: copies of each card not seen yet, then the history of the game."""
        side = tk.Frame(body, bg=FELT_DARK, width=SIDE_WIDTH, padx=12, pady=8,
                        highlightthickness=2, highlightbackground="#347565")
        side.pack(side="right", fill="y", padx=(10, 0), pady=2)
        side.pack_propagate(False)
        tk.Label(side, text="CARDS NOT SEEN", bg=FELT_DARK, fg="#b7d9c9",
                 font=(FONT, 9, "bold")).pack(anchor="w")
        reference = tk.Frame(side, bg=FELT_DARK)
        reference.pack(fill="x", pady=(2, 8))
        self.reference_rows = {}  # value -> (emblem, name, count) labels, updated by _draw_reference
        for value, (name, _effect) in CARD_INFO.items():
            row = tk.Frame(reference, bg=FELT_DARK)
            row.pack(fill="x")
            labels = (tk.Label(row, text=CARD_EMBLEMS[value], width=2, font=(EMBLEM_FONT, 10)),
                      tk.Label(row, text=f"{value} · {name}", font=(FONT, 9)),
                      tk.Label(row, font=(FONT, 9, "bold")))
            for label, side_ in zip(labels, ("left", "left", "right")):
                label.config(bg=FELT_DARK, fg="#f5e8cb")
                label.pack(side=side_)
            self.reference_rows[value] = labels
        tk.Label(side, text="HISTORY", bg=FELT_DARK, fg="#b7d9c9",
                 font=(FONT, 9, "bold")).pack(anchor="w")
        box = tk.Frame(side, bg=FELT_DARK)
        box.pack(fill="both", expand=True, pady=(2, 0))
        scrollbar = ttk.Scrollbar(box, orient="vertical")
        scrollbar.pack(side="right", fill="y")
        self.history = tk.Text(box, bg="#0a352d", fg="#f5e8cb", font=(FONT, 9), wrap="word",
                               relief="flat", padx=6, pady=4, state="disabled", cursor="arrow",
                               yscrollcommand=scrollbar.set)
        self.history.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=self.history.yview)
        self.history.tag_configure("round", foreground="#ffcf5a", font=(FONT, 9, "bold"),
                                   spacing1=6)

    def _bind_keys(self):
        self.root.bind("1", lambda _e: self.play_human(0))
        self.root.bind("2", lambda _e: self.play_human(1))
        self.root.bind("<F1>", lambda _e: self.show_rules())
        self.root.bind("<Return>", lambda _e: self.new_round() if self.round_finished else None)

    def _heart_icon(self, size=32):
        """Window icon drawn pixel by pixel: no asset file needed."""
        img = tk.PhotoImage(width=size, height=size)
        for y in range(size):
            row = []
            for x in range(size):
                # Implicit heart curve (x² + y² - 1)³ - x²y³ <= 0, scaled to the icon.
                u = (x - size / 2 + 0.5) / (size * 0.4)
                v = (size / 2 - y - 0.5) / (size * 0.4) + 0.15
                inside = (u * u + v * v - 1) ** 3 - u * u * v ** 3 <= 0
                row.append("#c0394f" if inside else HEADER)
            img.put("{" + " ".join(row) + "}", to=(0, y))
        return img

    def _make_card(self, parent, card, compact=False, command=None):
        width = 92 if compact else 140
        height = 128 if compact else 168
        color = CARD_COLORS[card]
        frame = tk.Frame(parent, bg=color, width=width, height=height,
                         highlightthickness=3 if command else 2,
                         highlightbackground=CARD_BORDER)
        frame.pack_propagate(False)
        tk.Label(frame, text=str(card), bg=color, fg="#593d3a",
                 font=(TITLE_FONT, 17 if compact else 22, "bold")).pack(anchor="nw", padx=7, pady=(4, 0))
        tk.Label(frame, text=card_name(card), bg=color, fg="#352b2b",
                 font=(TITLE_FONT, 10 if compact else 12, "bold"), wraplength=width - 10).pack(expand=True)
        if not compact:
            tk.Label(frame, text=CARD_INFO[card][1], bg=color, fg="#5b4a46",
                     font=(FONT, 7), wraplength=width - 8, justify="center").pack(padx=2)
        tk.Label(frame, text=CARD_EMBLEMS[card], bg=color, fg="#a44e5a",
                 font=(EMBLEM_FONT, 16 if compact else 18)).pack(pady=(0, 4))
        if command:
            # Highlight on hover, like the buttons of the BlackJack table.
            widgets = [frame] + frame.winfo_children()
            for widget in widgets:
                widget.configure(cursor="hand2")
                widget.bind("<Button-1>", lambda _e: command())
                widget.bind("<Enter>", lambda _e: frame.configure(highlightbackground=CARD_BORDER_HOVER))
                widget.bind("<Leave>", lambda _e: frame.configure(highlightbackground=CARD_BORDER))
        return frame

    def _choose(self, title, prompt, options):
        """Modal dialog: returns the value of the chosen option, or None if cancelled.

        `options` is a list of (label, value) pairs.
        """
        dialog = tk.Toplevel(self.root)
        dialog.title(title)
        dialog.configure(bg=FELT, padx=20, pady=16)
        dialog.transient(self.root)
        dialog.resizable(False, False)
        tk.Label(dialog, text=prompt, bg=FELT, fg="#ffe6b8", font=(FONT, 11, "bold"),
                 wraplength=420, justify="left").pack(anchor="w", pady=(0, 10))
        choice = {"value": None}

        def pick(value):
            choice["value"] = value
            dialog.destroy()

        for label, value in options:
            ttk.Button(dialog, text=label, command=lambda v=value: pick(v)).pack(fill="x", pady=2)
        ttk.Button(dialog, text="Cancel", command=dialog.destroy).pack(fill="x", pady=(10, 0))
        dialog.bind("<Escape>", lambda _e: dialog.destroy())
        # Center the dialog over the game window.
        dialog.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - dialog.winfo_reqwidth()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - dialog.winfo_reqheight()) // 3
        dialog.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        dialog.grab_set()
        dialog.focus_set()
        self.root.wait_window(dialog)
        return choice["value"]

    def ask_guard_guess(self, own_cards):
        """Card named by the human with the Guard (None if cancelled)."""
        visible = self.face_up + self.discards[HUMAN] + self.discards[AI] + own_cards
        left = unseen_counts(visible)
        options = [(f"{v} · {card_name(v)}  —  {max(left[v], 0)} unseen", v)
                   for v in GUESSABLE]
        return self._choose("Guard", "Which card do you think the AI holds?", options)

    def ask_prince_target(self, kept):
        """Target of the human's Prince (None if cancelled)."""
        return self._choose("Prince", "Who must discard their hand and draw a new card?", [
            ("The AI", AI),
            (f"Yourself (you discard your {card_text(kept)})", HUMAN),
        ])

    def _sound(self, kind):
        if winsound is None or not self.sound_enabled.get():
            return
        beeps = {"win": winsound.MB_ICONASTERISK, "lose": winsound.MB_ICONHAND,
                 "tie": winsound.MB_ICONEXCLAMATION, "play": winsound.MB_OK}
        try:
            winsound.MessageBeep(beeps[kind])
        except RuntimeError:
            pass

    def show_rules(self):
        rules = "\n".join(f"{n} — {name}: {desc}" for n, (name, desc) in CARD_INFO.items())
        messagebox.showinfo(
            "Love Letter rules",
            "On your turn, draw a card, then play one of your two cards. "
            "Its effect applies immediately. If you are knocked out, "
            "your opponent wins the round.\n"
            "When the deck runs out, the higher card wins. "
            "On a tie, the higher total of discarded cards wins.\n"
            "The winner of a round starts the next one.\n\n"
            + rules + f"\n\nThe first player to {TARGET_SCORE} tokens of affection wins the game.\n\n"
            "Shortcuts: 1 / 2 play the left / right card, Enter starts the next round."
        )

    # --- Rendering ---------------------------------------------------------

    def log_event(self, text):
        self.log.append(text)
        self.history.config(state="normal")
        is_round = text.startswith("Round ")
        if is_round and self.history.index("end-1c") != "1.0":
            self.history.insert("end", "\n")
        self.history.insert("end", text + "\n", "round" if is_round else ())
        self.history.config(state="disabled")  # refresh() scrolls to the end

    def refresh(self):
        self._refresh_labels()
        self._draw_deck()
        self._draw_face_up()
        self._draw_discards()
        self._draw_hand()
        self._draw_reference()
        self.history.see("end")  # Here rather than in log_event: it lays the whole text out
        self.new_button.config(text="New game" if self._match_over() else "New round",
                               state="normal" if self.round_finished else "disabled")

    def _refresh_labels(self):
        self.score_label.config(text=f"You  {self._tokens(self.scores[HUMAN])}     "
                                     f"{self._tokens(self.scores[AI])}  AI")
        self.deck_label.config(text=f"Deck: {len(self.deck)} card(s)")
        if self.reserve is None:
            reserve = "drawn"
        elif self.round_finished:
            reserve = card_text(self.reserve)
        else:
            reserve = "face down"
        self.reserve_label.config(text=f"Set aside: {reserve}")
        ai_card = card_text(self.hands[AI][0]) if self.round_finished and self.hands[AI] else "unknown"
        self.ai_hand_label.config(text="Card in hand: " + ai_card)
        self.ai_protection_label.config(text="🛡 Protected" if self.protected[AI] else "")
        self.human_protection_label.config(text="🛡 Protected" if self.protected[HUMAN] else "")
        self.ai_discards_label.config(text="AI discards: " + self._discard_text(self.discards[AI]))
        self.human_discards_label.config(text="Your discards: " + self._discard_text(self.discards[HUMAN]))

    def _draw_deck(self):
        self.deck_canvas.delete("all")
        if self.deck:
            self.deck_canvas.create_rectangle(18, 8, 96, 138, fill="#d8c49d", outline="#f3e4c5", width=3)
            self.deck_canvas.create_rectangle(24, 14, 90, 132, fill="#6b304b", outline="#f3e4c5", width=2)
            self.deck_canvas.create_text(57, 72, text="♥", fill="#f5d9ad", font=(TITLE_FONT, 38, "bold"))
        else:
            self.deck_canvas.create_rectangle(18, 8, 96, 138, fill="#174b40", outline="#6d9b83", width=2)
            self.deck_canvas.create_text(57, 72, text="EMPTY", fill="#c5dfd0", font=(FONT, 12, "bold"))

    @staticmethod
    def _clear(frame):
        for child in frame.winfo_children():
            child.destroy()

    def _draw_face_up(self):
        self._clear(self.faceup_frame)
        tk.Label(self.faceup_frame, text="REMOVED FACE UP", bg=FELT_DARK, fg="#b7d9c9",
                 font=(FONT, 9, "bold")).pack(pady=(0, 6))
        row = tk.Frame(self.faceup_frame, bg=FELT_DARK)
        row.pack()
        for card in self.face_up:
            self._make_card(row, card, compact=True).pack(side="left", padx=5)

    def _draw_discards(self):
        self._clear(self.discard_area)
        tk.Label(self.discard_area, text="LAST DISCARDS", bg=FELT_DARK, fg="#b7d9c9",
                 font=(FONT, 9, "bold")).pack(pady=(0, 6))
        piles = tk.Frame(self.discard_area, bg=FELT_DARK)
        piles.pack()
        for title, player in (("YOU", HUMAN), ("AI", AI)):
            cards = self.discards[player]
            pile = tk.Frame(piles, bg=FELT_DARK)
            pile.pack(side="left", padx=12)
            tk.Label(pile, text=title, bg=FELT_DARK, fg="#e8d8bd", font=(FONT, 8, "bold")).pack()
            if cards:
                self._make_card(pile, cards[-1], compact=True).pack(pady=3)
            else:
                tk.Label(pile, text="—", bg=FELT_DARK, fg="#c5dfd0", font=(FONT, 18)).pack(pady=28)

    def _draw_hand(self):
        self._clear(self.card_buttons)
        if self.current == HUMAN and not self.busy and self.human_drawn is not None:
            cards = [self.hands[HUMAN][0], self.human_drawn]
            for i, (card, caption) in enumerate(zip(cards, ("YOUR CARD  [1]", "DRAWN CARD  [2]"))):
                self._hand_card(card, caption, command=lambda idx=i: self.play_human(idx)).pack(
                    side="left", expand=True)
        elif self.hands[HUMAN]:
            self._hand_card(self.hands[HUMAN][0], "YOUR CARD").pack(expand=True)

    def _hand_card(self, card, caption, command=None):
        """A caption above a card in the player's panel (the run-loveletter driver relies on this layout)."""
        holder = tk.Frame(self.card_buttons, bg=HUMAN_PANEL)
        tk.Label(holder, text=caption, bg=HUMAN_PANEL, fg="#e9dce9",
                 font=(FONT, 8, "bold")).pack(pady=(0, 4))
        self._make_card(holder, card, command=command).pack()
        return holder

    @staticmethod
    def _tokens(score):
        """Tokens of affection: one full heart per round won, out of TARGET_SCORE."""
        return "♥" * score + "♡" * max(TARGET_SCORE - score, 0)

    def _draw_reference(self):
        """Copies of each card the player has not seen (the AI's hand is among them)."""
        seen = self.face_up + self.discards[HUMAN] + self.discards[AI] + self.hands[HUMAN]
        if self.human_drawn is not None:
            seen = seen + [self.human_drawn]
        left = unseen_counts(seen)
        for value, labels in self.reference_rows.items():
            color = "#6d9b83" if left[value] == 0 else "#f5e8cb"
            for label in labels:
                label.config(fg=color)
            labels[-1].config(text=f"{left[value]} / {CARD_COUNTS[value]}")

    @staticmethod
    def _discard_text(cards):
        """Values only, so that a long round still fits on one line (names are in the side panel)."""
        return " · ".join(str(c) for c in cards) if cards else "none"

    # --- Round flow --------------------------------------------------------

    def _match_over(self):
        return max(self.scores.values()) >= TARGET_SCORE

    def _cancel_ai_turn(self):
        if self._after_id is not None:
            self.root.after_cancel(self._after_id)
            self._after_id = None

    def restart(self):
        self._cancel_ai_turn()
        self.history.config(state="normal")
        self.history.delete("1.0", "end")
        self.history.config(state="disabled")
        self.scores = {HUMAN: 0, AI: 0}
        self.round_number = 0
        self.next_starter = HUMAN
        self.round_finished = True
        self.new_round()

    def new_round(self):
        if not self.round_finished:
            return  # Use "Restart" to abandon a round in progress
        if self._match_over():
            self.restart()
            return
        self._cancel_ai_turn()
        self.round_number += 1
        self.round_finished = False
        self.deck = [n for n, count in CARD_COUNTS.items() for _ in range(count)]
        random.shuffle(self.deck)
        # 2-player variant: one card set aside face down, then three face-up cards.
        self.reserve = self.deck.pop()
        self.face_up = [self.deck.pop() for _ in range(FACE_UP_CARDS)]
        self.hands = {HUMAN: [self.deck.pop()], AI: [self.deck.pop()]}
        self.discards = {HUMAN: [], AI: []}
        self.protected = {HUMAN: False, AI: False}
        self.human_drawn = None
        self.ai_known = None
        self.log = []
        starter = self.next_starter
        self.log_event(f"Round {self.round_number}: "
                       + ("you start." if starter == HUMAN else "the AI starts."))
        if starter == HUMAN:
            self._start_human_turn()
        else:
            self._start_ai_turn()

    def _start_human_turn(self):
        if not self.deck:
            self._compare_hands()
            return
        self.protected[HUMAN] = False  # Protection ends at the start of your own turn
        self.human_drawn = self.deck.pop()
        self.current = HUMAN
        self.busy = False
        self.status.config(text="Your turn: click the card you want to play.")
        self.refresh()

    def _start_ai_turn(self):
        self.current = AI
        self.busy = True
        self.status.config(text="The AI is thinking…")
        self.refresh()
        self._after_id = self.root.after(AI_DELAY_MS, self.ai_turn)

    def _end_turn(self, player):
        if self.round_finished:
            return
        if not self.deck:
            self._compare_hands()
        elif player == HUMAN:
            self._start_ai_turn()
        else:
            self._start_human_turn()

    def play_human(self, index):
        if self.current != HUMAN or self.busy or self.human_drawn is None:
            return
        cards = [self.hands[HUMAN][0], self.human_drawn]
        played, kept = cards[index], cards[1 - index]
        if not self._human_may_play(cards, played):
            return
        choice = self._ask_effect_choice(cards, played, kept)
        if choice is None:
            return  # Dialog cancelled: nothing is played
        guess, target = choice

        self.hands[HUMAN] = [kept]
        self.human_drawn = None
        self.discards[HUMAN].append(played)
        if played == self.ai_known:
            self.ai_known = None  # The AI can no longer tell which copy you kept
        self.busy = True
        self.log_event(f"You play the {card_name(played)}.")
        self._sound("play")
        self._apply_effect(HUMAN, played, guess=guess, target=target)
        self._end_turn(HUMAN)

    def _human_may_play(self, cards, played):
        """Countess rule and Princess confirmation."""
        if self._must_play_countess(cards) and played != 7:
            messagebox.showwarning("Countess", "You must play the Countess when you also hold the King or the Prince.")
            return False
        return played != 8 or messagebox.askyesno(
            "Princess", "Discarding the Princess knocks you out of the round. Play her anyway?")

    def _ask_effect_choice(self, cards, played, kept):
        """Return (Guard guess, Prince target), or None when the player cancels."""
        if played == 1 and not self.protected[AI]:
            guess = self.ask_guard_guess(cards)
            return None if guess is None else (guess, None)
        if played != 5:
            return None, None
        if not self.protected[AI]:
            target = self.ask_prince_target(kept)
            return None if target is None else (None, target)
        if kept == 8 and not messagebox.askyesno(
                "Prince", "The AI is protected: the Prince targets you and makes you discard the Princess. Play it anyway?"):
            return None
        return None, HUMAN

    def ai_turn(self):
        self._after_id = None
        if self.current != AI or self.round_finished:
            return
        if not self.deck:
            self._compare_hands()
            return
        self.protected[AI] = False  # Protection ends at the start of the AI's turn
        cards = [self.hands[AI][0], self.deck.pop()]
        index, guess, target = self._choose_ai_move(cards)
        played = cards[index]
        self.hands[AI] = [cards[1 - index]]
        self.discards[AI].append(played)
        self.log_event(f"The AI plays the {card_name(played)}.")
        self._sound("play")
        self._apply_effect(AI, played, guess=guess, target=target)
        self._end_turn(AI)

    @staticmethod
    def _must_play_countess(cards):
        return 7 in cards and (5 in cards or 6 in cards)

    @staticmethod
    def _says(player, human_text, ai_text):
        """The text for an action of the human or of the AI."""
        return human_text if player == HUMAN else ai_text

    def _apply_effect(self, player, card, guess=None, target=None):
        opponent = other(player)
        if self.protected[opponent] and card in (1, 2, 3, 6):
            self.log_event(self._says(player, "The AI is protected: no effect.", "You are protected: no effect."))
        elif card == 1:
            self._guard(player, opponent, guess)
        elif card == 5:
            self._prince(player, opponent, target)
        else:
            effect = {2: self._priest, 3: self._baron, 4: self._handmaid, 6: self._king, 8: self._princess}.get(card)
            if effect:  # The Countess has no effect
                effect(player, opponent)

    def _guard(self, player, opponent, guess):
        name = card_name(guess)
        if guess == self.hands[opponent][0]:
            self._eliminate(opponent, self._says(player, f"You name the {name}: correct, the AI is out!",
                                                 f"The AI names the {name}: correct, you are out!"))
        else:
            self.log_event(self._says(player, f"You name the {name}: wrong.", f"The AI names the {name}: wrong."))

    def _priest(self, player, opponent):
        seen = self.hands[opponent][0]
        if player == HUMAN:
            self.log_event(f"You look at the AI's hand: {card_text(seen)}.")
            messagebox.showinfo("Priest", f"The AI holds: {card_text(seen)}")
        else:
            self.ai_known = seen
            self.log_event("The AI looks at your hand.")

    def _baron(self, player, opponent):
        mine, theirs = self.hands[player][0], self.hands[opponent][0]
        if mine == theirs:
            self.ai_known = self.hands[HUMAN][0]
            self.log_event(f"Baron: tie ({mine} against {theirs}), nobody is out.")
            return
        loser = player if mine < theirs else opponent
        human_card, ai_card = self.hands[HUMAN][0], self.hands[AI][0]
        self._eliminate(loser, f"Baron: your {card_text(human_card)} against the AI's {card_text(ai_card)}, "
                               + self._says(loser, "you are out.", "the AI is out."))

    def _handmaid(self, player, _opponent):
        self.protected[player] = True
        self.log_event(self._says(player, "You are protected until your next turn.",
                                  "The AI is protected until its next turn."))

    def _prince(self, player, opponent, target):
        shielded = self.protected[opponent]
        if target is None or (target == opponent and shielded):
            target = player if shielded else opponent
        if target == HUMAN:
            self.ai_known = None
        self._force_discard(target)

    def _king(self, player, opponent):
        own, opp = self.hands[player], self.hands[opponent]
        own[0], opp[0] = opp[0], own[0]
        self.ai_known = self.hands[HUMAN][0]  # The AI knows the card it gave or took
        self.log_event(self._says(player, f"You trade hands with the AI: you receive the {card_text(own[0])}.",
                                  f"The AI trades hands with you: you receive the {card_text(opp[0])}."))

    def _princess(self, player, _opponent):
        self._eliminate(player, self._says(player, "You discard the Princess: you are out.",
                                           "The AI discards the Princess: it is out."))

    def _force_discard(self, victim):
        hand = self.hands[victim]
        discarded = hand.pop()
        self.discards[victim].append(discarded)
        you = victim == HUMAN
        if discarded == 8:
            self._eliminate(victim, "Prince: you discard the Princess and are out." if you
                            else "Prince: the AI discards the Princess and is out.")
            return
        if self.deck:
            hand.append(self.deck.pop())
            source = "a new card"
        else:
            # Empty deck: the victim takes the card set aside at the start of the round.
            hand.append(self.reserve)
            self.reserve = None
            source = "the set-aside card"
        self.log_event(f"Prince: you discard the {card_text(discarded)} and take {source}." if you
                       else f"Prince: the AI discards the {card_text(discarded)} and takes {source}.")

    def _eliminate(self, player, reason):
        self._award_round(other(player), reason)

    def _compare_hands(self):
        hv, av = self.hands[HUMAN][0], self.hands[AI][0]
        hs, ais = sum(self.discards[HUMAN]), sum(self.discards[AI])
        cards = f"your {card_text(hv)} against the AI's {card_text(av)}"
        if hv != av:
            winner = HUMAN if hv > av else AI
            reason = f"The deck is empty: {cards}."
        elif hs != ais:
            winner = HUMAN if hs > ais else AI
            reason = f"The deck is empty: {cards}, discard totals {hs} against {ais}."
        else:
            winner = None
            reason = f"The deck is empty: {cards}, discard totals {hs} against {ais}: a draw."
        self._award_round(winner, reason)

    def _award_round(self, winner, reason):
        if self.round_finished:
            return
        self._cancel_ai_turn()
        self.round_finished = True
        self.current = "done"
        self.busy = True
        self.human_drawn = None
        if winner:
            self.scores[winner] += 1
        # The winner starts the next round; after a draw, the other player starts.
        self.next_starter = winner or other(self.next_starter)
        title = {HUMAN: "Round won!", AI: "Round lost", None: "Draw"}[winner]
        self.log_event(reason)
        self.status.config(text=f"{title.rstrip('!')}. Click “{'New game' if self._match_over() else 'New round'}” to continue.")
        self.refresh()
        self._sound({HUMAN: "win", AI: "lose", None: "tie"}[winner])
        score = f"Score: you {self.scores[HUMAN]} — {self.scores[AI]} AI."
        if self._match_over():
            champion = "You win the game!" if self.scores[HUMAN] >= TARGET_SCORE else "The AI wins the game."
            messagebox.showinfo("Game over", f"{reason}\n\n{score}\n{champion}")
        else:
            messagebox.showinfo(title, f"{reason}\n\n{score}")

    # --- AI ----------------------------------------------------------------

    def _choose_ai_move(self, cards):
        """Return (index of the card to play, Guard guess, Prince target)."""
        if self._must_play_countess(cards):
            return cards.index(7), None, None

        # Cards the AI has not seen: the human's card is one of them.
        left = unseen_counts(self.face_up + self.discards[HUMAN] + self.discards[AI] + cards)
        left = {v: n for v, n in left.items() if n > 0}
        total = sum(left.values()) or 1
        known = self.ai_known
        shielded = self.protected[HUMAN]

        best = None
        for index, card in enumerate(cards):
            kept = cards[1 - index]
            score, guess, target = self._score_ai_card(card, kept, known, shielded, left, total)
            score += 0.3 * kept + random.random() * 0.1  # Keep the higher card for the end of the deck
            if best is None or score > best[0]:
                best = (score, index, guess, target)
        return best[1], best[2], best[3]

    @staticmethod
    def _score_ai_card(card, kept, known, shielded, left, total):
        """Return (score, Guard guess, Prince target) for playing `card` and keeping `kept`."""
        if card == 1:
            return LoveLetterGame._score_guard(known, shielded, left, total)
        if card == 3:
            return LoveLetterGame._score_baron(kept, known, shielded, left, total), None, None
        if card == 5:
            return LoveLetterGame._score_prince(kept, known, shielded)
        return LoveLetterGame._score_other(card, kept, known, shielded), None, None

    @staticmethod
    def _score_guard(known, shielded, left, total):
        if shielded:
            return 1, None, None
        if known is not None and known != 1:
            return 100, known, None
        guesses = [v for v in GUESSABLE if left.get(v, 0) > 0] or GUESSABLE
        weight = max(left.get(v, 0) for v in guesses)
        guess = random.choice([v for v in guesses if left.get(v, 0) == weight])
        return 8 + 40 * weight / total, guess, None

    @staticmethod
    def _score_baron(kept, known, shielded, left, total):
        if shielded:
            return 1.5
        if known is None:
            wins = sum(n for v, n in left.items() if v < kept)
            losses = sum(n for v, n in left.items() if v > kept)
            return 5 + 40 * (wins - losses) / total
        if kept > known:
            return 90
        if kept < known:
            return -500
        return 1

    @staticmethod
    def _score_prince(kept, known, shielded):
        if not shielded:
            return (95 if known == 8 else 5), None, HUMAN
        if kept == 8:
            return -1000, None, AI  # The Prince would come back on the AI and its Princess
        return 3 - kept * 0.5, None, AI

    @staticmethod
    def _score_other(card, kept, known, shielded):
        if card == 8:
            return -1000
        if card == 4:
            return 7
        if card == 2:
            if shielded:
                return 1
            return 2 if known is not None else 6
        if card == 6:
            return 1 if shielded else 6 - kept
        return 2  # Countess played freely: harmless


if __name__ == "__main__":
    root = tk.Tk()
    LoveLetterGame(root)
    root.mainloop()
