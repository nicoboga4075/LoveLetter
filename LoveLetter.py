"""
LOVE LETTER — Tkinter adaptation

You against 1 to 7 AI players, with three editions:
- Classic: the 16-card deck, 2 to 4 players;
- 2019 edition: 21 cards with the Spy and the Chancellor, 2 to 6 players;
- Premium: 32 cards with nine more roles, 5 to 8 players.
With two players, three cards are removed face up at the start of each round.

Run:
    python LoveLetter.py

No third-party dependency: Python 3 + Tkinter (system sounds on Windows).
"""

import random
import tkinter as tk
from collections import Counter
from pathlib import Path
from tkinter import font as tkfont, messagebox, ttk

try:
    import winsound
except ImportError:  # winsound only exists on Windows: the game stays silent elsewhere
    winsound = None


# ---------------------------------------------------------------------------
# Cards and rules
# ---------------------------------------------------------------------------

# A card is identified by an id: its value in the classic deck for the eight
# classic cards, 0 for the Spy, 9 for the Chancellor and 10 to 18 for the
# Premium roles. Its value in the current edition (shown, compared, summed and
# named by the Guard) comes from the edition's ranks.
SPY, GUARD, PRIEST, BARON, HANDMAID, PRINCE, KING, COUNTESS, PRINCESS, CHANCELLOR = range(10)
ASSASSIN, JESTER, CARDINAL, BARONESS, SYCOPHANT, COUNT, CONSTABLE, DOWAGER, BISHOP = range(10, 19)

CARD_INFO = {
    SPY: ("Spy", "No effect. End of round: if you are the only one still in who played a Spy, gain a token."),
    GUARD: ("Guard", "Name a value other than 1: if the chosen player's card has it, they are out."),
    PRIEST: ("Priest", "Secretly look at another player's hand."),
    BARON: ("Baron", "Compare hands with another player: the lower card is out."),
    HANDMAID: ("Handmaid", "You are protected until your next turn."),
    PRINCE: ("Prince", "Choose a player (you included): they discard their hand and draw a new card."),
    KING: ("King", "Trade hands with another player."),
    COUNTESS: ("Countess", "Must be discarded if you also hold the King or the Prince."),
    PRINCESS: ("Princess", "If you discard her, you are out."),
    CHANCELLOR: ("Chancellor", "Draw 2 cards, keep 1 of your 3 cards and put the others at the bottom of the deck."),
    ASSASSIN: ("Assassin", "No effect. If a Guard chooses you, its player is out: you discard this card and draw."),
    JESTER: ("Jester", "Choose another player: if they win the round, you gain a token."),
    CARDINAL: ("Cardinal", "Two players (you included) trade hands, then you look at one of them."),
    BARONESS: ("Baroness", "Secretly look at the hands of one or two other players."),
    SYCOPHANT: ("Sycophant", "Choose a player: the next card played that chooses a player must choose them."),
    COUNT: ("Count", "End of round: +1 to the card in your hand for each Count you discarded."),
    CONSTABLE: ("Constable", "If it is among your discards when you are knocked out, gain a token."),
    DOWAGER: ("Dowager Queen", "Compare hands with another player: the higher card is out."),
    BISHOP: ("Bishop", "Name a value other than 1: if right, gain a token. Loses to the Princess."),
}

# Cards whose effect chooses a player (protected players cannot be chosen).
TARGETED = {GUARD, PRIEST, BARON, PRINCE, KING, JESTER, CARDINAL, BARONESS, SYCOPHANT, DOWAGER, BISHOP}
SELF_TARGET = {PRINCE, CARDINAL}  # These two can also choose their own player

CARD_COUNTS = {1: 5, 2: 2, 3: 2, 4: 2, 5: 2, 6: 1, 7: 1, 8: 1}  # Classic deck
GUESSABLE = list(range(2, 9))  # Classic deck: the Guard cannot name a 1
FACE_UP_CARDS = 3  # 2-player games: three cards removed face up at the start of each round
TARGET_SCORE = 7  # Classic deck, 2 players: tokens of affection needed to win the game

CLASSIC_RANKS = {card: card for card in range(9)}
EDITIONS = {
    # Values start at 1 without the Spy. "targets": tokens to win for each number of players.
    "classic": {"name": "Classic", "counts": CARD_COUNTS, "ranks": CLASSIC_RANKS,
                "targets": {2: 7, 3: 5, 4: 4}, "shared_draw": False},
    # Values start at 0 with the Spy; the Chancellor is 6, so the King, the Countess
    # and the Princess move up to 7, 8 and 9. Players tied at the end all score.
    "2019": {"name": "2019 edition",
             "counts": {SPY: 2, GUARD: 6, PRIEST: 2, BARON: 2, HANDMAID: 2, PRINCE: 2, CHANCELLOR: 2,
                        KING: 1, COUNTESS: 1, PRINCESS: 1},
             "ranks": {SPY: 0, GUARD: 1, PRIEST: 2, BARON: 3, HANDMAID: 4, PRINCE: 5, CHANCELLOR: 6,
                       KING: 7, COUNTESS: 8, PRINCESS: 9},
             "targets": {2: 6, 3: 5, 4: 4, 5: 3, 6: 3}, "shared_draw": True},
    # The classic deck plus three Guards and nine roles, for 5 to 8 players
    # (with 4 players or fewer, the Premium edition plays exactly like the classic deck).
    "premium": {"name": "Premium",
                "counts": {**CARD_COUNTS, GUARD: 8, ASSASSIN: 1, JESTER: 1, CARDINAL: 2, BARONESS: 2,
                           SYCOPHANT: 2, COUNT: 2, CONSTABLE: 1, DOWAGER: 1, BISHOP: 1},
                "ranks": {**CLASSIC_RANKS, ASSASSIN: 0, JESTER: 0, CARDINAL: 2, BARONESS: 3, SYCOPHANT: 4,
                          COUNT: 5, CONSTABLE: 6, DOWAGER: 7, BISHOP: 9},
                "targets": {5: 3, 6: 3, 7: 3, 8: 3}, "shared_draw": True},
}
AI_DELAY_MS = 900  # Pause before an AI plays, so the player can follow (the draw animation included)
DRAW_STEPS, DRAW_STEP_MS = 14, 22  # Draw animation: a card back flies from the deck in about 0.3 s
# Every card on screen (deck, board, your hand, the AIs' cards) has the same outer size, border
# included: the larger one up to four players (one row of AI panels), the smaller one when there are more AI panels.
LARGE_CARDS, SMALL_CARDS = (100, 140), (78, 108)
# Optional pictures of the characters, supplied by the player (none ship with the game): a file
# named after the card ("guard.png", "dowager_queen.jpg"...) in this folder is shown on the card.
PORTRAIT_DIR = Path(__file__).resolve().with_name("portraits")
PORTRAIT_EXTENSIONS = (".png", ".gif", ".jpg", ".jpeg", ".webp")  # JPEG and WebP need Pillow
SIDE_WIDTH = 270  # Width of the side panel (cards left and history)
SEAL = 14  # Diameter of a token of affection

HUMAN, AI = "human", "ai"
AI_PLAYERS = [AI] + [f"ai{n}" for n in range(2, 8)]  # Seat order after the human

# Emblem drawn on each card (symbols, no artwork needed)
CARD_EMBLEMS = {SPY: "☾", GUARD: "⚔", PRIEST: "☀", BARON: "⚖", HANDMAID: "✿", PRINCE: "♞", KING: "♚",
                COUNTESS: "❦", PRINCESS: "♛", CHANCELLOR: "✉", ASSASSIN: "☠", JESTER: "♣", CARDINAL: "✝",
                BARONESS: "❀", SYCOPHANT: "♪", COUNT: "♜", CONSTABLE: "✪", DOWAGER: "♕", BISHOP: "♝"}
# A writing desk at court: walnut wood, cards on vellum, lapis blue for whatever you can act on,
# sealing wax for the tokens of affection, verdigris for protection.
WALNUT = "#2B1F18"  # The window: the desk
WALNUT_LIGHT = "#382920"  # Play areas, a shade lighter than the desk
WALNUT_DARK = "#221811"  # The history, sunk into the desk
VELLUM = "#E8DABF"  # Card stock, prompts and the main text on wood
INK = "#3A281D"  # Text on vellum
MUTED = "#A8957A"  # Secondary text on wood
GILT = "#B08D57"  # Card edges
LAPIS = "#4A6FBF"  # What you can click or choose, and whose turn it is
LAPIS_DEEP = "#24386B"  # Card backs
WAX = "#A3312C"  # Seals (tokens), emblems, players knocked out
VERDIGRIS = "#6FA28C"  # Protection (Handmaid)
GOLD_LEAF = "#E2C27A"  # Frame of an AI's card you know (Priest, Baroness, Cardinal...)

CARD_BORDER, CARD_BORDER_HOVER = GILT, LAPIS
PROTECTED_COLOR, KNOWN_COLOR = VERDIGRIS, GOLD_LEAF
# Former names of the play areas, kept for the dialogs and the icon
FELT, FELT_DARK, PANEL, HUMAN_PANEL, HEADER = WALNUT, WALNUT_LIGHT, WALNUT_LIGHT, WALNUT_LIGHT, WALNUT_DARK
FONT = "Poppins"  # Falls back to FALLBACK_FONT where Poppins is not installed (see use_installed_font)
FALLBACK_FONT = "Segoe UI"
TITLE_FONT = "Palatino Linotype"  # A Renaissance face (Zapf, after Italian types); Georgia where it is missing
TITLE_FALLBACK = "Georgia"
EMBLEM_FONT = "Segoe UI Symbol"  # Has every emblem glyph; Tk substitutes a font elsewhere

TARGET_PROMPTS = {
    GUARD: "Whose card do you want to guess?",
    PRIEST: "Whose hand do you want to look at?",
    BARON: "Who do you compare hands with?",
    PRINCE: "Who must discard their hand and draw a new card?",
    KING: "Who do you trade hands with?",
    JESTER: "Who do you think will win the round?",
    CARDINAL: "First player who trades hands:",
    BARONESS: "Whose hand do you want to look at?",
    SYCOPHANT: "Who must the next card played choose?",
    DOWAGER: "Who do you compare hands with? The higher card is out.",
    BISHOP: "Whose card do you want to guess?",
}


def use_installed_font(root):
    """Keep Poppins if it is installed, otherwise switch to the fallback font (needs a Tk root)."""
    global FONT, TITLE_FONT
    families = tkfont.families(root)
    if FONT not in families:
        FONT = FALLBACK_FONT
    if TITLE_FONT not in families:
        TITLE_FONT = TITLE_FALLBACK


def card_name(card):
    return CARD_INFO[card][0]


def card_text(card, ranks=CLASSIC_RANKS):
    return f"{card_name(card)} ({ranks[card]})"


def portrait_file(card):
    """The picture of `card` in PORTRAIT_DIR, or None."""
    stem = card_name(card).lower().replace(" ", "_")
    return next((path for ext in PORTRAIT_EXTENSIONS
                 if (path := PORTRAIT_DIR / (stem + ext)).is_file()), None)


def guessable(counts, ranks=CLASSIC_RANKS):
    """Values the Guard can name: every value of the deck but 1."""
    return sorted({ranks[card] for card in counts if ranks[card] != 1})


def unseen_counts(visible, deck=None):
    """Copies of each card of `deck` (the classic deck by default) not among the `visible` cards."""
    counts = Counter(deck or CARD_COUNTS)
    counts.subtract(visible)
    return counts


def player_range(edition):
    targets = EDITIONS[edition]["targets"]
    return min(targets), max(targets)


# ---------------------------------------------------------------------------
# Game
# ---------------------------------------------------------------------------

class LoveLetterGame:
    def __init__(self, root):
        self.root = root
        use_installed_font(root)
        self.round_number = 0
        self.next_starter = HUMAN
        self.sound_enabled = tk.BooleanVar(value=True)
        self.edition_var = tk.StringVar(value=EDITIONS["classic"]["name"])
        self.players_var = tk.IntVar(value=2)
        self.players = [HUMAN, AI]
        self._set_edition("classic", 2)
        self._after_id = None
        self._flyer = None  # Card back of the draw animation
        self._portraits = {}  # (card, size) -> PhotoImage or None, cleared by restart()
        self.choice = None  # Choice in progress on the board (target to click, value to name), see _wait_choice
        self.draw_slot = None  # Empty slot in your hand where the drawn card lands

        # Round state, set by new_round().
        self._reset_round_state()
        self.current = "done"
        self.busy = True
        self.round_finished = True
        self.log = []

        self._build_ui()
        self._build_opponents()
        self._bind_keys()
        self.new_round()

    # --- Interface ---------------------------------------------------------

    def _build_ui(self):
        # A writing desk: the play areas are a shade lighter than the wood, with no frames
        # except those that say something (whose turn it is, who can be chosen).
        self.root.title("Love Letter")
        self.root.geometry("1180x800")
        self.root.minsize(960, 720)
        self.root.configure(bg=WALNUT)
        self._icon = self._heart_icon()
        self.root.iconphoto(True, self._icon)

        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        flat = {"background": WALNUT_LIGHT, "foreground": VELLUM, "bordercolor": "#5A4434",
                "lightcolor": WALNUT_LIGHT, "darkcolor": WALNUT_LIGHT, "focuscolor": LAPIS}
        style.configure("TButton", font=(FONT, 10), padding=(14, 6), relief="flat", **flat)
        style.map("TButton", background=[("disabled", WALNUT), ("active", "#4A372B")],
                  foreground=[("disabled", "#6E5B49")], bordercolor=[("active", LAPIS)])
        style.configure("Choice.TButton", font=(FONT, 9), padding=(10, 4), justify="center", **flat)
        style.map("Choice.TButton", background=[("active", "#4A372B")], bordercolor=[("active", LAPIS)])
        style.configure("TCheckbutton", background=WALNUT, foreground=VELLUM, font=(FONT, 10),
                        indicatorbackground=WALNUT_LIGHT, indicatorforeground=VELLUM, focuscolor=WALNUT)
        style.map("TCheckbutton", background=[("active", WALNUT)])
        style.configure("TCombobox", fieldbackground=WALNUT_LIGHT, background=WALNUT_LIGHT, foreground=VELLUM,
                        arrowcolor=VELLUM, bordercolor="#5A4434", lightcolor=WALNUT_LIGHT, darkcolor=WALNUT_LIGHT,
                        selectbackground=WALNUT_LIGHT, selectforeground=VELLUM)
        style.map("TCombobox", fieldbackground=[("readonly", WALNUT_LIGHT)], foreground=[("readonly", VELLUM)])
        self.root.option_add("*TCombobox*Listbox.background", WALNUT_LIGHT)
        self.root.option_add("*TCombobox*Listbox.foreground", VELLUM)
        self.root.option_add("*TCombobox*Listbox.selectBackground", LAPIS)
        style.configure("Vertical.TScrollbar", background=WALNUT_LIGHT, troughcolor=WALNUT_DARK,
                        bordercolor=WALNUT_DARK, arrowcolor=MUTED, lightcolor=WALNUT_LIGHT, darkcolor=WALNUT_LIGHT)

        body = tk.Frame(self.root, bg=WALNUT, padx=22, pady=10)
        body.pack(fill="both", expand=True)

        # Packed first, at the bottom, so it stays visible on small screens.
        footer = tk.Frame(body, bg=FELT)
        footer.pack(side="bottom", fill="x", pady=(6, 0))
        self.new_button = ttk.Button(footer, text="New round", command=self.new_round)
        self.new_button.pack(side="left")
        ttk.Button(footer, text="Rules", command=self.show_rules).pack(side="left", padx=8)
        ttk.Checkbutton(footer, text="Sounds", variable=self.sound_enabled).pack(side="left", padx=8)
        ttk.Button(footer, text="Restart", command=self.restart).pack(side="right")
        # Edition and number of players: applied by "Restart", never in the middle of a game.
        self.players_box = ttk.Combobox(footer, textvariable=self.players_var, state="readonly", width=3,
                                        font=(FONT, 10))
        self.players_box.pack(side="right", padx=(4, 12))
        tk.Label(footer, text="Players", bg=WALNUT, fg=MUTED, font=(FONT, 10)).pack(side="right")
        self.edition_box = ttk.Combobox(footer, textvariable=self.edition_var, state="readonly", width=13,
                                        values=[e["name"] for e in EDITIONS.values()], font=(FONT, 10))
        self.edition_box.pack(side="right", padx=(4, 12))
        tk.Label(footer, text="Edition", bg=WALNUT, fg=MUTED, font=(FONT, 10)).pack(side="right")
        self.edition_box.bind("<<ComboboxSelected>>", lambda _e: self._settings_changed())
        self.players_box.bind("<<ComboboxSelected>>", lambda _e: self._settings_changed())
        self._update_players_box()

        self.status = tk.Label(body, text="", bg=WALNUT, fg=VELLUM,
                               font=(TITLE_FONT, 15, "italic"), wraplength=1100)
        self.status.pack(fill="x", pady=(0, 8))

        self._build_side_panel(body)
        main = tk.Frame(body, bg=FELT)
        main.pack(side="left", fill="both", expand=True)

        # Opponents: one panel per AI, built by _build_opponents().
        self.opponents = tk.Frame(main, bg=FELT)
        self.opponents.pack(fill="x", pady=2)
        self.opponent_widgets = {}

        # Player area, packed before the board so that the board is what shrinks on a small screen
        human_panel = self.human_panel = tk.Frame(main, bg=WALNUT_LIGHT, padx=18, pady=8,
                                                  highlightthickness=2, highlightbackground=WALNUT_LIGHT)
        human_panel.pack(side="bottom", fill="x", pady=(6, 0))
        player_top = tk.Frame(human_panel, bg=WALNUT_LIGHT)
        player_top.pack(fill="x")
        tk.Label(player_top, text="Your hand", bg=WALNUT_LIGHT, fg=VELLUM,
                 font=(TITLE_FONT, 14)).pack(side="left")
        # The effect of the card under the pointer (cards are too small to print it)
        self.hint_label = tk.Label(player_top, text="", bg=WALNUT_LIGHT, fg=MUTED, font=(FONT, 8),
                                   anchor="w", justify="left", wraplength=520)
        self.hint_label.pack(side="left", padx=16, fill="x", expand=True)
        # Your tokens of affection, as wax seals (see _draw_seals)
        self.score_label = tk.Canvas(player_top, bg=WALNUT_LIGHT, highlightthickness=0, width=1, height=SEAL + 2)
        self.score_label.pack(side="right")
        self.human_protection_label = tk.Label(player_top, text="", bg=WALNUT_LIGHT,
                                               fg=VERDIGRIS, font=(FONT, 10))
        self.human_protection_label.pack(side="right", padx=(0, 16))
        self.human_discards_label = tk.Label(player_top, text="", bg=WALNUT_LIGHT,
                                             fg=MUTED, font=(FONT, 10))
        self.human_discards_label.pack(side="right", padx=16)
        self.card_buttons = tk.Frame(human_panel, bg=WALNUT_LIGHT)
        self.card_buttons.pack(fill="x", pady=(4, 0))

        # Central board: face-up cards, deck and discard piles.
        self.table = table = tk.Frame(main, bg=WALNUT, padx=20, pady=4)
        table.pack(fill="both", expand=True, pady=4)
        # The deck sits in the exact middle of the table, under the AI's card and above yours:
        # the face-up cards and the discards share the two side columns equally.
        table_cards = tk.Frame(table, bg=WALNUT)
        table_cards.pack(fill="both", expand=True)
        table_cards.grid_columnconfigure(0, weight=1, uniform="side")
        table_cards.grid_columnconfigure(2, weight=1, uniform="side")
        table_cards.grid_rowconfigure(0, weight=1)
        self.faceup_frame = tk.Frame(table_cards, bg=WALNUT)
        self.faceup_frame.grid(row=0, column=0, sticky="nsew")
        middle = tk.Frame(table_cards, bg=WALNUT)
        middle.grid(row=0, column=1, padx=22, sticky="n")
        # The deck is drawn at the size of the cards on the board.
        self.deck_canvas = tk.Canvas(middle, width=self.card_size[0], height=self.card_size[1], bg=WALNUT,
                                     highlightthickness=0)
        self.deck_canvas.pack(pady=(4, 0))
        self.deck_label = tk.Label(middle, text="", bg=WALNUT, fg=VELLUM, font=(FONT, 10))
        self.deck_label.pack(pady=(4, 0))
        self.reserve_label = tk.Label(middle, text="", bg=WALNUT, fg=MUTED, font=(FONT, 9))
        self.reserve_label.pack()
        self.discard_area = tk.Frame(table_cards, bg=WALNUT)
        self.discard_area.grid(row=0, column=2, sticky="nsew")

    def _build_opponents(self):
        """One panel per AI, up to four per row (rebuilt when the number of players changes)."""
        self._clear(self.opponents)
        self.opponent_widgets = {}
        ais = self.players[1:]
        columns = min(len(ais), 4)
        for column in range(4):
            self.opponents.grid_columnconfigure(column, weight=1 if column < columns else 0,
                                                uniform="opponent" if column < columns else "")
        for i, player in enumerate(ais):
            narrow = columns > 1
            panel = tk.Frame(self.opponents, bg=WALNUT_LIGHT, padx=8 if narrow else 18, pady=6,
                             highlightthickness=2, highlightbackground=WALNUT_LIGHT)
            panel.grid(row=i // columns, column=i % columns, sticky="nsew", padx=3, pady=3)
            # Name and discards on the left, the AI's card in the middle (always on show, face down
            # during the round: see _draw_ai_card), tokens and state on the right. The two side
            # columns share the rest of the width equally, so the card stays centered.
            panel.grid_columnconfigure(0, weight=1, uniform="side")
            panel.grid_columnconfigure(2, weight=1, uniform="side")
            panel.grid_rowconfigure(0, weight=1)
            left = tk.Frame(panel, bg=WALNUT_LIGHT)
            left.grid(row=0, column=0, sticky="nsew")
            card = tk.Frame(panel, bg=WALNUT_LIGHT, width=self.card_size[0], height=self.card_size[1])
            card.pack_propagate(False)  # Holds the AI's card, redrawn by _draw_ai_card
            card.grid(row=0, column=1, padx=8 if narrow else 16)
            right = tk.Frame(panel, bg=WALNUT_LIGHT)
            right.grid(row=0, column=2, sticky="nsew")
            title = "Your opponent" if not narrow else self._label(player)
            name = tk.Label(left, text=title, bg=WALNUT_LIGHT, fg=VELLUM,
                            font=(TITLE_FONT, 12 if narrow else 14))
            name.pack(anchor="w")
            discards = tk.Label(left, bg=WALNUT_LIGHT, fg=MUTED, font=(FONT, 8 if narrow else 10),
                                anchor="w", justify="left")
            discards.pack(anchor="w", fill="x", pady=(2, 0))
            # Wrap the discards to the column, which is narrow with five AIs or more.
            left.bind("<Configure>", lambda e, label=discards: label.config(wraplength=max(e.width, 40)))
            tokens = tk.Canvas(right, bg=WALNUT_LIGHT, highlightthickness=0, width=1, height=SEAL + 2)
            tokens.pack(anchor="e", pady=(4, 0))
            status = tk.Label(right, bg=WALNUT_LIGHT, fg=VERDIGRIS, font=(FONT, 8 if narrow else 10),
                              justify="right")
            status.pack(anchor="e", pady=(4, 0))
            self.opponent_widgets[player] = (panel, tokens, status, discards, card)
            # Clicking anywhere on the panel chooses this AI when a card asks for a player.
            widgets = [panel]
            for widget in widgets:
                widgets.extend(widget.winfo_children())
                widget.bind("<Button-1>", lambda _e, p=player: self._player_clicked(p))

    def _build_side_panel(self, body):
        """Right column: copies of each card not seen yet, then the history of the game."""
        side = tk.Frame(body, bg=WALNUT_LIGHT, width=SIDE_WIDTH, padx=14, pady=10)
        side.pack(side="right", fill="y", padx=(14, 0))
        side.pack_propagate(False)
        tk.Label(side, text="Still unseen", bg=WALNUT_LIGHT, fg=VELLUM,
                 font=(TITLE_FONT, 12)).pack(anchor="w")
        self.reference = tk.Frame(side, bg=WALNUT_LIGHT)
        self.reference.pack(fill="x", pady=(4, 12))
        self.reference_rows = {}  # card -> (row, (emblem, name, count) labels), see _draw_reference
        for card in CARD_INFO:
            row = tk.Frame(self.reference, bg=WALNUT_LIGHT)
            labels = (tk.Label(row, text=CARD_EMBLEMS[card], width=2, font=(EMBLEM_FONT, 9)),
                      tk.Label(row, font=(FONT, 8)),
                      tk.Label(row, font=(FONT, 8)))
            for label, side_ in zip(labels, ("left", "left", "right")):
                label.config(bg=WALNUT_LIGHT, fg=VELLUM, pady=0)
                label.pack(side=side_)
            self.reference_rows[card] = (row, labels)
        self._reference_edition = None  # Edition the rows are laid out for
        tk.Label(side, text="History", bg=WALNUT_LIGHT, fg=VELLUM,
                 font=(TITLE_FONT, 12)).pack(anchor="w")
        box = tk.Frame(side, bg=WALNUT_LIGHT)
        box.pack(fill="both", expand=True, pady=(4, 0))
        scrollbar = ttk.Scrollbar(box, orient="vertical")
        scrollbar.pack(side="right", fill="y")
        self.history = tk.Text(box, bg=WALNUT_DARK, fg=VELLUM, font=(FONT, 9), wrap="word",
                               relief="flat", padx=6, pady=4, state="disabled", cursor="arrow",
                               yscrollcommand=scrollbar.set)
        self.history.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=self.history.yview)
        self.history.tag_configure("round", foreground=GOLD_LEAF, font=(TITLE_FONT, 10, "italic"),
                                   spacing1=8, spacing3=2)

    def _bind_keys(self):
        self.root.bind("1", lambda _e: self.play_human(0))
        self.root.bind("2", lambda _e: self.play_human(1))
        self.root.bind("<F1>", lambda _e: self.show_rules())
        self.root.bind("<Escape>", lambda _e: self._cancel_choice())
        self.root.bind("<Button-3>", lambda _e: self._cancel_choice())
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
                row.append(WAX if inside else WALNUT)
            img.put("{" + " ".join(row) + "}", to=(0, y))
        return img

    def _make_card(self, parent, card, command=None):
        """A card at the size of every card on screen: value, name and emblem, plus the
        character's picture when there is one in PORTRAIT_DIR. Its effect shows in your panel
        while the pointer is on it. The name is always the second child of the frame (the
        run-loveletter driver clicks it)."""
        width, height = self.card_size
        large = self.card_size == LARGE_CARDS
        color = VELLUM  # One card stock: the paintings bring the colour
        frame = tk.Frame(parent, bg=color, width=width, height=height,
                         highlightthickness=3 if command else 2,
                         highlightbackground=CARD_BORDER)
        frame.pack_propagate(False)
        photo = self._portrait(card, self._portrait_size())
        if photo is None:
            tk.Label(frame, text=str(self.ranks[card]), bg=color, fg=INK,
                     font=(TITLE_FONT, 17 if large else 15, "bold")).pack(anchor="nw", padx=6, pady=(3, 0))
            tk.Label(frame, text=card_name(card), bg=color, fg=INK,
                     font=(TITLE_FONT, 10 if large else 9, "bold"), wraplength=width - 10).pack(expand=True)
            tk.Label(frame, text=CARD_EMBLEMS[card], bg=color, fg=WAX,
                     font=(EMBLEM_FONT, 16 if large else 14)).pack(pady=(0, 3))
        else:
            # Value and emblem share the top line, the picture comes under them.
            top = tk.Frame(frame, bg=color)
            top.pack(fill="x", padx=5, pady=(1, 0))
            name = tk.Label(frame, text=card_name(card), bg=color, fg=INK,
                            font=(TITLE_FONT, 10 if large else 8, "bold"), wraplength=width - 6)
            tk.Label(top, text=str(self.ranks[card]), bg=color, fg=INK,
                     font=(TITLE_FONT, 15 if large else 13, "bold")).pack(side="left")
            tk.Label(top, text=CARD_EMBLEMS[card], bg=color, fg=WAX,
                     font=(EMBLEM_FONT, 13 if large else 11)).pack(side="right")
            tk.Label(frame, image=photo, bg=color, bd=0, highlightthickness=1,
                     highlightbackground="#8C7354").pack()
            name.pack(expand=True)
        widgets = [frame]
        for widget in widgets:  # The frame and all its descendants (the top line is a frame)
            widgets.extend(widget.winfo_children())
        for widget in widgets:
            widget.bind("<Enter>", lambda _e: self._show_hint(card), add="+")
            widget.bind("<Leave>", lambda _e: self._show_hint(None), add="+")
        if command:
            # Highlight on hover, like the buttons of the BlackJack table.
            for widget in widgets:
                widget.configure(cursor="hand2")
                widget.bind("<Button-1>", lambda _e: command())
                widget.bind("<Enter>", lambda _e: frame.configure(highlightbackground=CARD_BORDER_HOVER), add="+")
                widget.bind("<Leave>", lambda _e: frame.configure(highlightbackground=CARD_BORDER), add="+")
        return frame

    def _portrait_size(self):
        """The picture on a card: the card's width less its margins, a little over a third of its height."""
        width, height = self.card_size
        return width - 12, round(height * 0.38)

    def _show_hint(self, card):
        """The effect of the card under the pointer, in your panel (None clears it)."""
        text = "" if card is None else f"{card_name(card)} ({self.ranks.get(card, '?')}): {CARD_INFO[card][1]}"
        self.hint_label.config(text=text)

    def _portrait(self, card, size):
        """The character's picture, cropped to `size` (None without a readable file)."""
        key = (card, size)
        if key not in self._portraits:
            self._portraits[key] = self._load_portrait(card, size)
        return self._portraits[key]

    def _load_portrait(self, card, size):
        path = portrait_file(card)
        if path is None:
            return None
        try:
            from PIL import Image, ImageOps, ImageTk
        except ImportError:  # Without Pillow, Tk reads PNG and GIF files itself
            Image = None
        try:
            if Image is not None:
                with Image.open(path) as picture:
                    # Crop the middle, a little above the center where faces usually are.
                    fitted = ImageOps.fit(picture.convert("RGBA"), size, centering=(0.5, 0.3))
                return ImageTk.PhotoImage(fitted, master=self.root)
            return self._fit_photo(tk.PhotoImage(master=self.root, file=str(path)), size)
        except (OSError, tk.TclError):
            return None  # Unreadable file, or a JPEG / WebP without Pillow: the card stays without picture

    def _fit_photo(self, source, size):
        """Scale `source` by whole factors until it covers `size`, then crop it (Tk only)."""
        box_w, box_h = size
        w, h = source.width(), source.height()
        if w < box_w or h < box_h:
            zoom = max(-(-box_w // w), -(-box_h // h))
            source, w, h = source.zoom(zoom), w * zoom, h * zoom
        shrink = max(1, min(w // box_w, h // box_h))
        if shrink > 1:
            source = source.subsample(shrink)
            w, h = source.width(), source.height()
        x, y = (w - box_w) // 2, int((h - box_h) * 0.3)
        picture = tk.PhotoImage(master=self.root, width=box_w, height=box_h)
        # Tk's own "copy -from": the Python wrapper changed in Python 3.13
        picture.tk.call(picture, "copy", source, "-from", x, y, x + box_w, y + box_h)
        return picture

    def _choose(self, title, prompt, options, cancel=True):
        """Modal dialog: returns the value of the chosen option, or None if cancelled.

        `options` is a list of (label, value) pairs. Without `cancel`, there is no
        Cancel button (closing the window still returns None).
        """
        dialog = tk.Toplevel(self.root)
        dialog.title(title)
        dialog.configure(bg=FELT, padx=20, pady=16)
        dialog.transient(self.root)
        dialog.resizable(False, False)
        tk.Label(dialog, text=prompt, bg=FELT, fg=VELLUM, font=(TITLE_FONT, 12, "italic"),
                 wraplength=420, justify="left").pack(anchor="w", pady=(0, 10))
        choice = {"value": None}

        def pick(value):
            choice["value"] = value
            dialog.destroy()

        for label, value in options:
            ttk.Button(dialog, text=label, command=lambda v=value: pick(v)).pack(fill="x", pady=2)
        if cancel:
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

    def ask_guard_guess(self, own_cards, card=GUARD, target=AI):
        """Value named by the human with the Guard or the Bishop (None if cancelled): the cards
        of the deck but the Guard are laid over the table, and clicking one names its value."""
        cards = [(c, self.ranks[c]) for c in self._by_rank(self.card_counts) if self.ranks[c] != 1]
        return self._wait_choice("value", f"{card_name(card)} on {self._name(target)}: click the card "
                                          f"you think {self._name(target)} {self._verb(target, 'hold')}.",
                                 [], target=target, cards=cards)

    def ask_target(self, card, targets, kept=None, prompt=None, optional=False):
        """Player chosen by the human for `card` among `targets` (None if cancelled): no dialog,
        the human clicks the AI's panel, or one of their own cards to choose themselves.

        With `optional`, a "Nobody else" button returns "none" (the Baroness's second player).
        """
        text = f"{card_name(card)}: {prompt or TARGET_PROMPTS[card]} Click the AI's card"
        if HUMAN in targets:
            text += (f", or one of your cards to choose yourself (you discard your {self._text(kept)})"
                     if card == PRINCE else ", or one of your cards to choose yourself")
        options = [("Nobody else", "none")] if optional else []
        return self._wait_choice("target", text + ".", options, targets=targets, cancel=not optional)

    def _wait_choice(self, kind, prompt, options, targets=(), target=None, cancel=True, cards=()):
        """Show the choice on the board (a prompt over the table, the AIs to click highlighted)
        and wait for it without blocking the window, like a dialog would. Returns the value
        chosen, or None when cancelled (Esc, right click, "Cancel", or a restart meanwhile)."""
        var = tk.StringVar(master=self.root)
        self.choice = {"kind": kind, "targets": list(targets), "target": target, "var": var,
                       "result": None, "cancel": cancel}
        self._show_prompt(prompt, options, cancel, cards)
        status = self.status.cget("text")
        self.status.config(text="Click the card of the player to choose." if kind == "target"
                           else "Click a card on the table.")
        self.refresh()
        try:
            self.root.wait_variable(var)
            result = self.choice["result"] if self.choice else None
            self.choice = None
            self._hide_prompt()
            self.status.config(text=status)
            self.refresh()
        except tk.TclError:  # The window was closed meanwhile
            return None
        return result

    def _resolve_choice(self, value):
        if self.choice is not None:
            self.choice["result"] = value
            self.choice["var"].set("done")

    def _cancel_choice(self):
        if self.choice is not None:
            self._resolve_choice(None if self.choice["cancel"] else "none")

    def _player_clicked(self, player):
        """A click on an AI's panel, or on one of your cards while a player is to choose."""
        if self.choice and self.choice["kind"] == "target" and player in self.choice["targets"]:
            self._resolve_choice(player)

    def _show_prompt(self, text, options, cancel, cards=()):
        """The prompt of a choice, laid over the middle of the table (not a separate window).

        `options` are (label, value) buttons; `cards` are (card, value) pairs drawn as small
        clickable cards (`self.prompt_cards` keeps them, for the tests and the driver)."""
        self._hide_prompt()
        # A child of the window placed on the table, so that a tall prompt is not cut by the table.
        frame = self.prompt = tk.Frame(self.root, bg=VELLUM, padx=16, pady=12,
                                       highlightthickness=1, highlightbackground=GILT)
        tk.Label(frame, text=text, bg=VELLUM, fg=INK, font=(TITLE_FONT, 12, "italic"),
                 wraplength=640, justify="center").pack(pady=(0, 8), padx=20)  # Room for the cross
        self.prompt_cards = []
        per_row = 8 if len(cards) > 8 else max(len(cards), 1)  # Premium: 16 cards on two rows
        row = None
        for i, (card, value) in enumerate(cards):
            if i % per_row == 0:
                row = tk.Frame(frame, bg=VELLUM)
                row.pack()
            widget = self._make_card(row, card, command=lambda v=value: self._resolve_choice(v))
            widget.pack(side="left", padx=3, pady=3)
            self.prompt_cards.append((card, widget))
        row = None
        for i, (label, value) in enumerate(options):
            if i % 5 == 0:
                row = tk.Frame(frame, bg=VELLUM)
                row.pack()
            ttk.Button(row, text=label, style="Choice.TButton",
                       command=lambda v=value: self._resolve_choice(v)).pack(side="left", padx=3, pady=2)
        self.prompt_close = None
        if cancel:  # A cross in the top right corner (Esc and a right click cancel too)
            close = self.prompt_close = tk.Label(frame, text="✕", bg=VELLUM, fg="#8C7354", cursor="hand2",
                                                 font=(EMBLEM_FONT, 12, "bold"), padx=4, pady=0)
            close.place(relx=1.0, x=8, y=-6, anchor="ne")
            close.bind("<Button-1>", lambda _e: self._cancel_choice())
            close.bind("<Enter>", lambda _e: close.config(fg=WAX))
            close.bind("<Leave>", lambda _e: close.config(fg="#8C7354"))
        frame.place(in_=self.table, relx=0.5, rely=0.5, anchor="center")
        tk.Misc.tkraise(frame)

    def _hide_prompt(self):
        if getattr(self, "prompt", None) is not None:
            self.prompt.destroy()
            self.prompt = None

    def ask_chancellor_keep(self, cards):
        """Index of the card the human keeps with the Chancellor (None if the window is closed).

        The Chancellor is already played: there is no Cancel button.
        """
        options = [(f"Keep the {self._text(card)}", i) for i, card in enumerate(cards)]
        return self._choose("Chancellor", "Keep one card: the others go to the bottom of the deck.",
                            options, cancel=False)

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
        count = len(self.players)
        setup = ("one card is set aside face down and three are removed face up"
                 if count == 2 else "one card is set aside face down")
        rules = f"{EDITIONS[self.edition]['name']}, {sum(self.card_counts.values())} cards:\n" + "\n".join(
            f"{self.ranks[card]} — {card_name(card)} (×{self.card_counts[card]}): {CARD_INFO[card][1]}"
            for card in self._by_rank(self.card_counts))
        draw = ("all the tied players score" if self.shared_draw else "nobody scores")
        messagebox.showinfo(
            "Love Letter rules",
            f"{count} players. At the start of each round, {setup}. "
            "On your turn, draw a card, then play one of your two cards. "
            "Its effect applies immediately; protected players cannot be chosen. "
            "A knocked-out player is out until the end of the round.\n"
            "The round ends when only one player is left, or when the deck runs out: "
            f"then the higher card wins, then the higher total of discarded cards; if still tied, {draw}.\n"
            "The winner of a round starts the next one.\n\n"
            + rules + f"\n\nThe first player to {self.target_score} tokens of affection wins the game.\n\n"
            "Shortcuts: 1 / 2 play the left / right card, Enter starts the next round."
        )

    # --- Names -------------------------------------------------------------

    def _label(self, player):
        """Short name: "You", "AI" (single opponent) or "AI 2"."""
        if player == HUMAN:
            return "You"
        return "AI" if len(self.players) == 2 else f"AI {self.players.index(player)}"

    def _name(self, player):
        """Name inside a sentence: "you", "the AI" or "AI 2"."""
        if player == HUMAN:
            return "you"
        return "the AI" if len(self.players) == 2 else self._label(player)

    def _cap(self, player):
        name = self._name(player)
        return name[0].upper() + name[1:]

    def _poss(self, player):
        return "your" if player == HUMAN else f"{self._name(player)}'s"

    @staticmethod
    def _verb(player, verb):
        """`verb` conjugated for the player: "you play", "the AI plays"."""
        if player == HUMAN:
            return verb
        irregular = {"are": "is", "have": "has"}
        if verb in irregular:
            return irregular[verb]
        return verb + ("es" if verb.endswith(("s", "sh", "ch", "x")) else "s")

    def _act(self, player, verb):
        return f"{self._cap(player)} {self._verb(player, verb)}"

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
        self._show_hint(None)  # The cards are rebuilt: the one under the pointer may be gone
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
        self._draw_seals(self.score_label, self.scores[HUMAN])
        left = len(self.deck)
        self.deck_label.config(text="Deck empty" if not left else f"{left} card{'s' if left > 1 else ''} left")
        if self.reserve is None:
            reserve = "The set-aside card was drawn"
        elif self.round_finished:
            reserve = f"Set aside: {self._text(self.reserve)}"
        else:
            reserve = "One card set aside"
        self.reserve_label.config(text=reserve)
        for player, (panel, tokens, status, discards, card) in self.opponent_widgets.items():
            self._draw_seals(tokens, self.scores[player], SEAL if len(self.opponent_widgets) < 3 else 11)
            short = len(self.opponent_widgets) > 1
            status.config(text="\n".join(self._status(player, short)), fg=WAX if player in self.out else VERDIGRIS)
            # Narrow panels: the values go under the word, so that they wrap as a block
            discards.config(text=("Played\n" if short else "Played: ") + self._discard_text(self.discards[player]))
            self._draw_ai_card(card, player)
            choosable = bool(self.choice and self.choice["kind"] == "target" and player in self.choice["targets"])
            panel.config(cursor="hand2" if choosable else "")
            if choosable:
                border = CARD_BORDER_HOVER
            elif self.choice and self.choice["target"] == player:
                border = CARD_BORDER_HOVER  # The AI whose value you are naming
            elif self.current == player:
                border = LAPIS
            else:
                border = WALNUT_LIGHT  # No frame: the panel is only a shade lighter than the desk
            panel.config(highlightbackground=border)
        human = []
        if HUMAN in self.out:
            human.append("Out of the round")
        if self.protected[HUMAN]:
            human.append("Protected")
        if self.jester and self.jester[1] == HUMAN:
            human.append("Jester token")
        self.human_protection_label.config(text=", ".join(human), fg=WAX if HUMAN in self.out else VERDIGRIS)
        self.human_discards_label.config(text="Played: " + self._discard_text(self.discards[HUMAN]))
        self.human_panel.config(highlightbackground=LAPIS if self.current == HUMAN else WALNUT_LIGHT)

    def _status(self, player, short):
        """State shown under an opponent's tokens, in words (the card itself shows the rest)."""
        parts = []
        if player in self.out:
            parts.append("Out" if short else "Out of the round")
        if self.protected[player]:
            parts.append("Protected")
        if self.jester and self.jester[1] == player:
            parts.append("Jester" if short else "Jester token")
        return parts

    def _draw_ai_card(self, holder, player):
        """An AI's card in its panel, at the size of every other card: its back during the round
        (green frame and shield while protected), its face once revealed (knocked out or end of
        the round) or while you know it (Priest, Baroness...: blue frame), and a gold frame when
        you can click it to choose this AI."""
        self._clear(holder)
        width, height = self.card_size
        hand = self.hands[player]
        choosable = bool(self.choice and self.choice["kind"] == "target" and player in self.choice["targets"])
        known = bool(hand) and self.known[HUMAN].get(player) == hand[0]
        revealed = player in self.out or self.round_finished
        if not hand:  # Knocked out by a Prince on the Princess: nothing left in hand
            widget = tk.Canvas(holder, width=width, height=height, bg=WALNUT_LIGHT, highlightthickness=0)
            widget.create_rectangle(2, 2, width - 2, height - 2, outline="#6E5B49", width=2, dash=(4, 3))
        elif revealed or known:
            widget = self._make_card(holder, hand[0])
            frame = CARD_BORDER_HOVER if choosable else PROTECTED_COLOR if self.protected[player] else (
                KNOWN_COLOR if known and not revealed else None)
            if frame:
                widget.config(highlightbackground=frame, highlightthickness=3)
        else:
            widget = tk.Canvas(holder, width=width, height=height, bg=WALNUT_LIGHT, highlightthickness=0)
            self._draw_card_back(widget, width, height)
            if self.protected[player]:
                widget.create_rectangle(1, 1, width - 1, height - 1, outline=PROTECTED_COLOR, width=3)
            if choosable:
                widget.create_rectangle(2, 2, width - 2, height - 2, outline=CARD_BORDER_HOVER, width=4)
        widget.pack()
        widgets = [widget]  # The holder itself was bound once, by _build_opponents
        for w in widgets:  # Clicking the card chooses this AI when a card asks for a player
            widgets.extend(w.winfo_children())
            w.bind("<Button-1>", lambda _e, p=player: self._player_clicked(p), add="+")
            w.config(cursor="hand2" if choosable else "")
        holder.config(cursor="hand2" if choosable else "")

    def _draw_deck(self):
        width, height = self.card_size
        if self.deck:
            self._draw_card_back(self.deck_canvas, width, height)
        else:
            self.deck_canvas.delete("all")
            self.deck_canvas.create_rectangle(2, 2, width - 2, height - 2, outline="#6E5B49",
                                              width=2, dash=(4, 3))

    @staticmethod
    def _draw_card_back(canvas, width, height):
        """The back of a card, filling a `width` x `height` canvas (the deck and the flying card):
        lapis with a gilt fillet and a wax seal in the middle, like a folded letter."""
        canvas.delete("all")
        canvas.create_rectangle(0, 0, width, height, fill=GILT, width=0)
        canvas.create_rectangle(2, 2, width - 2, height - 2, fill=LAPIS_DEEP, width=0)
        inset = max(width * 0.08, 3)
        canvas.create_rectangle(inset, inset, width - inset, height - inset, outline=GILT, width=1)
        r = max(width * 0.17, 4)
        cx, cy = width / 2, height / 2
        canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill=WAX, outline="#7E2421", width=2)
        canvas.create_text(cx, cy, text="♥", fill="#E9B8A8", font=(TITLE_FONT, max(int(r * 0.9), 6)))

    @staticmethod
    def _clear(frame):
        for child in frame.winfo_children():
            child.destroy()

    def _draw_face_up(self):
        """The three cards removed face up, with two players only (nothing is shown otherwise)."""
        self._clear(self.faceup_frame)
        if not self.face_up:
            return
        tk.Label(self.faceup_frame, text="Removed this round", bg=WALNUT, fg=MUTED,
                 font=(FONT, 9)).pack(pady=(0, 6))
        row = tk.Frame(self.faceup_frame, bg=WALNUT)
        row.pack()
        for card in self.face_up:
            self._make_card(row, card).pack(side="left", padx=5)

    def _draw_discards(self):
        self._clear(self.discard_area)
        tk.Label(self.discard_area, text="Last played", bg=WALNUT, fg=MUTED,
                 font=(FONT, 9)).pack(pady=(0, 2))
        piles = tk.Frame(self.discard_area, bg=WALNUT)
        piles.pack()
        # Your pile, and the pile of the last AI that discarded a card.
        last_ai = next((p for p in reversed(self.discard_order) if p != HUMAN), self.players[1])
        for player in (HUMAN, last_ai):
            cards = self.discards[player]
            pile = tk.Frame(piles, bg=WALNUT)
            pile.pack(side="left", padx=12)
            tk.Label(pile, text=self._label(player), bg=WALNUT, fg=VELLUM, font=(FONT, 9)).pack()
            if cards:
                self._make_card(pile, cards[-1]).pack(pady=(1, 0))
            else:  # An empty place, at the size of a card
                width, height = self.card_size
                empty = tk.Canvas(pile, width=width, height=height, bg=WALNUT, highlightthickness=0)
                empty.create_rectangle(2, 2, width - 2, height - 2, outline="#4E3B2E", width=2, dash=(4, 3))
                empty.pack(pady=(1, 0))

    def _draw_hand(self):
        self._clear(self.card_buttons)
        self.draw_slot = None
        holders = []
        if self.current == HUMAN and self.human_drawn is not None and self.busy:
            # The drawn card is flying from the deck: an empty slot waits for it.
            holders.append(self._hand_card(self.hands[HUMAN][0], "In hand (1)"))
            holder = tk.Frame(self.card_buttons, bg=WALNUT_LIGHT)
            tk.Label(holder, text="Drawn (2)", bg=WALNUT_LIGHT, fg=MUTED, font=(FONT, 8)).pack(pady=(0, 4))
            self.draw_slot = tk.Frame(holder, bg=WALNUT_LIGHT, width=self.card_size[0], height=self.card_size[1],
                                      highlightthickness=1, highlightbackground="#5A4434")
            self.draw_slot.pack()
            holders.append(holder)
        elif self.current == HUMAN and not self.busy and self.human_drawn is not None:
            cards = [self.hands[HUMAN][0], self.human_drawn]
            for i, (card, caption) in enumerate(zip(cards, ("In hand (1)", "Drawn (2)"))):
                holders.append(self._hand_card(card, caption, command=lambda idx=i: self.play_human(idx)))
        elif self.hands[HUMAN]:
            caption = "Out of the round" if HUMAN in self.out else "In hand"
            holders.append(self._hand_card(self.hands[HUMAN][0], caption))
        # Centered on the axis of the deck and of the AI's card: two empty columns of equal
        # weight on each side, the cards side by side between them.
        for column in range(4):
            outside = column == 0 or column == len(holders) + 1
            self.card_buttons.grid_columnconfigure(column, weight=1 if outside else 0,
                                                   uniform="hand" if outside else "")
        for i, holder in enumerate(holders):
            holder.grid(row=0, column=i + 1, padx=14)

    def _hand_card(self, card, caption, command=None):
        """A caption above a card in the player's panel (the run-loveletter driver relies on this layout)."""
        holder = tk.Frame(self.card_buttons, bg=WALNUT_LIGHT)
        tk.Label(holder, text=caption, bg=WALNUT_LIGHT, fg=MUTED, font=(FONT, 8)).pack(pady=(0, 4))
        self._make_card(holder, card, command=command).pack()
        return holder

    def _draw_seals(self, canvas, score, size=SEAL):
        """Tokens of affection as wax seals: one for each token won, an empty ring for each one
        still to win (`size` is smaller in the narrow AI panels)."""
        canvas.delete("all")
        step = size + (4 if size >= SEAL else 2)
        canvas.config(width=step * self.target_score, height=size + 2)
        for i in range(self.target_score):
            x0, y0 = i * step + 1, 1
            if i < score:
                canvas.create_oval(x0, y0, x0 + size, y0 + size, fill=WAX, outline="#7E2421", width=1.5)
                inner = size * 0.25
                canvas.create_oval(x0 + inner, y0 + inner, x0 + size - inner, y0 + size - inner,
                                   outline="#C9605A", width=1)
            else:
                canvas.create_oval(x0 + 1, y0 + 1, x0 + size - 1, y0 + size - 1, outline="#6E5B49", width=1.5)

    def _seen_by(self, player, own_cards):
        """Cards `player` has seen: face-up cards, discards, knocked-out hands and `own_cards`."""
        seen = list(self.face_up) + list(own_cards)
        for p in self.players:
            seen += self.discards[p]
            if p in self.out and p != player:
                seen += self.hands[p]
        return seen

    def _draw_reference(self):
        """Copies of each card the player has not seen (the AIs' hands are among them)."""
        own = self.hands[HUMAN] + ([self.human_drawn] if self.human_drawn is not None else [])
        left = unseen_counts(self._seen_by(HUMAN, own), self.card_counts)
        if self._reference_edition != self.edition:  # Lay the rows out again, in the edition's order
            self._reference_edition = self.edition
            for row, labels in self.reference_rows.values():
                row.pack_forget()
            for card in self._by_rank(self.card_counts):
                row, labels = self.reference_rows[card]
                labels[1].config(text=f"{self.ranks[card]}  {card_name(card)}")
                row.pack(fill="x")
        for card in self.card_counts:
            labels = self.reference_rows[card][1]
            gone = left[card] <= 0
            for label in labels:
                label.config(fg="#6E5B49" if gone else VELLUM)
            labels[0].config(fg="#6E5B49" if gone else WAX)
            labels[-1].config(text=f"{max(left[card], 0)} of {self.card_counts[card]}")

    def _discard_text(self, cards):
        """Values only, so that a long round still fits on one line (names are in the side panel)."""
        return ", ".join(str(self.ranks[c]) for c in cards) if cards else "nothing yet"

    # --- Settings ------------------------------------------------------------

    def _set_edition(self, edition, players=None):
        """Use `edition` with `players` players (the current number by default, kept in its range)."""
        low, high = player_range(edition)
        count = min(max(players or len(self.players), low), high)
        rules = EDITIONS[edition]
        self.edition = edition
        self.card_counts, self.ranks = rules["counts"], rules["ranks"]
        self.target_score, self.shared_draw = rules["targets"][count], rules["shared_draw"]
        self.players = [HUMAN] + AI_PLAYERS[:count - 1]
        self.scores = {p: 0 for p in self.players}
        self.card_size = LARGE_CARDS if count <= 4 else SMALL_CARDS

    def _edition_key(self):
        return next(key for key, e in EDITIONS.items() if e["name"] == self.edition_var.get())

    def _update_players_box(self):
        """Offer the numbers of players of the chosen edition, and keep the choice among them."""
        low, high = player_range(self._edition_key())
        self.players_box.config(values=list(range(low, high + 1)))
        self.players_var.set(min(max(self.players_var.get(), low), high))

    def _settings_changed(self):
        self._update_players_box()
        self.log_event(f"{self.edition_var.get()} with {self.players_var.get()} players: "
                       "from the next game (\"Restart\").")
        self.refresh()

    def _text(self, card):
        """Name and value of a card in the current edition."""
        return card_text(card, self.ranks)

    def _by_rank(self, cards):
        return sorted(cards, key=lambda c: (self.ranks[c], c))

    def _guessable(self):
        return guessable(self.card_counts, self.ranks)

    # --- Round flow --------------------------------------------------------

    def _match_over(self):
        return max(self.scores.values()) >= self.target_score

    def _cancel_ai_turn(self):
        """Cancel the pending step of the turn (draw animation or AI move)."""
        if self._after_id is not None:
            self.root.after_cancel(self._after_id)
            self._after_id = None
        if self._flyer is not None:
            self._flyer.destroy()
            self._flyer = None

    def _animate_draw(self, target, size, done):
        """Fly a card back from the deck to the middle of `target`, growing or shrinking
        to `size`, then call `done` (at once when DRAW_STEPS is 0)."""
        if not DRAW_STEPS or target is None:
            done()
            return
        self.root.update_idletasks()  # Lay the board out, so the positions are right
        rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
        deck = self.deck_canvas
        start = (deck.winfo_rootx() - rx, deck.winfo_rooty() - ry) + tuple(self.card_size)
        end = (target.winfo_rootx() - rx + (target.winfo_width() - size[0]) / 2,
               target.winfo_rooty() - ry + (target.winfo_height() - size[1]) / 2) + tuple(size)
        self._flyer = flyer = tk.Canvas(self.root, highlightthickness=0, bg=FELT_DARK,
                                        width=self.card_size[0], height=self.card_size[1])

        def step(i):
            t = 1 - (1 - i / DRAW_STEPS) ** 3  # Ease out: fast from the deck, slow on arrival
            x, y, width, height = (a + (b - a) * t for a, b in zip(start, end))
            self._draw_card_back(flyer, width, height)
            flyer.place(x=x, y=y, width=width, height=height)
            tk.Misc.tkraise(flyer)  # Canvas.lift raises canvas items, not the widget
            if i < DRAW_STEPS:
                self._after_id = self.root.after(DRAW_STEP_MS, lambda: step(i + 1))
            else:
                self._after_id = None
                self._flyer = None
                flyer.destroy()
                done()

        step(0)

    def _active(self):
        """Players still in the round, in seat order."""
        return [p for p in self.players if p not in self.out]

    def _after(self, player):
        """The other players, in seat order starting after `player`."""
        i = self.players.index(player)
        return [self.players[(i + k) % len(self.players)] for k in range(1, len(self.players))]

    def _next_active(self, player):
        return next(p for p in self._after(player) if p not in self.out)

    def restart(self):
        self._resolve_choice(None)  # A choice in progress is cancelled: nothing is played
        self._cancel_ai_turn()
        self._portraits.clear()  # Pictures added to PORTRAIT_DIR show from the next game
        self._set_edition(self._edition_key(), self.players_var.get())
        self.deck_canvas.config(width=self.card_size[0], height=self.card_size[1])
        self._build_opponents()
        self.history.config(state="normal")
        self.history.delete("1.0", "end")
        self.history.config(state="disabled")
        self.round_number = 0
        self.next_starter = HUMAN
        self.round_finished = True
        self.new_round()

    def _reset_round_state(self):
        self.deck, self.reserve, self.face_up = [], None, []
        self.hands = {p: [] for p in self.players}
        self.discards = {p: [] for p in self.players}
        self.discard_order = []  # Owner of each discard, in order (for the "last discards" pile)
        self.protected = {p: False for p in self.players}
        self.out = set()  # Players knocked out of the round
        self.known = {p: {} for p in self.players}  # known[a][b]: the card a knows b holds
        self.forced = None  # Player the next card that chooses a player must choose (Sycophant)
        self.jester = None  # (player of the Jester, player who got the token)
        self.human_drawn = None

    def new_round(self):
        if not self.round_finished:
            return  # Use "Restart" to abandon a round in progress
        if self._match_over():
            self.restart()
            return
        self._cancel_ai_turn()
        self.round_number += 1
        self.round_finished = False
        self._reset_round_state()
        self.deck = [n for n, count in self.card_counts.items() for _ in range(count)]
        random.shuffle(self.deck)
        # One card set aside face down; with two players, three more removed face up.
        self.reserve = self.deck.pop()
        if len(self.players) == 2:
            self.face_up = [self.deck.pop() for _ in range(FACE_UP_CARDS)]
        self.hands = {p: [self.deck.pop()] for p in self.players}
        self.log = []
        starter = self.next_starter
        self.log_event(f"Round {self.round_number}: {self._name(starter)} {self._verb(starter, 'start')}.")
        self._start_turn(starter)

    def _start_turn(self, player):
        if player == HUMAN:
            self._start_human_turn()
        else:
            self._start_ai_turn(player)

    def _start_human_turn(self):
        if not self.deck:
            self._compare_hands()
            return
        self.protected[HUMAN] = False  # Protection ends at the start of your own turn
        self.human_drawn = self.deck.pop()
        self.current = HUMAN
        self.busy = True  # Until the drawn card has landed in your hand
        self.status.config(text="You draw a card…")
        self.refresh()
        self._animate_draw(self.draw_slot, self.card_size, self._human_card_drawn)

    def _human_card_drawn(self):
        self.busy = False
        self.status.config(text="Your turn: click the card you want to play.")
        self.refresh()

    def _start_ai_turn(self, player=AI):
        self.current = player
        self.busy = True
        out = " (you are out of this round)" if HUMAN in self.out else ""
        self.status.config(text=f"{self._cap(player)} is thinking…{out}")
        self.refresh()
        card = self.opponent_widgets[player][4] if player in self.opponent_widgets else None

        def think():
            self._after_id = self.root.after(max(AI_DELAY_MS - DRAW_STEPS * DRAW_STEP_MS, 100), self.ai_turn)

        self._animate_draw(card, self.card_size, think)  # The drawn card lands on the AI's card

    def _end_turn(self, player):
        if self.round_finished:
            return
        if not self.deck:
            self._compare_hands()
        else:
            self._start_turn(self._next_active(player))

    def play_human(self, index):
        if self.choice is not None:
            self._player_clicked(HUMAN)  # Your cards stand for yourself while you choose a player
            return
        if self.current != HUMAN or self.busy or self.human_drawn is None:
            return
        cards = [self.hands[HUMAN][0], self.human_drawn]
        played, kept = cards[index], cards[1 - index]
        if not self._human_may_play(cards, played):
            return
        choice = self._ask_effect_choice(cards, played, kept)
        if choice is None:
            return  # Dialog cancelled: nothing is played
        self.human_drawn = None
        self.busy = True
        self._play(HUMAN, played, kept, *choice)

    def _human_may_play(self, cards, played):
        """Countess rule and Princess confirmation."""
        if self._must_play_countess(cards) and played != COUNTESS:
            messagebox.showwarning("Countess", "You must play the Countess when you also hold the King or the Prince.")
            return False
        return played != PRINCESS or messagebox.askyesno(
            "Princess", "Discarding the Princess knocks you out of the round. Play her anyway?")

    def _ask_effect_choice(self, cards, played, kept):
        """Return (guess, target, second target) for the card, or None when the player cancels."""
        if played not in TARGETED:
            return None, None, None
        targets = self._targets(HUMAN, played)
        if played == CARDINAL:
            return self._ask_cardinal(targets)
        if not targets:
            return None, None, None  # Every other player is protected: no effect
        if targets == [HUMAN]:  # Prince when every other player is protected
            if kept == PRINCESS and not messagebox.askyesno(
                    "Prince", "Every other player is protected: the Prince targets you and makes you "
                              "discard the Princess. Play it anyway?"):
                return None
            return None, HUMAN, None
        target = targets[0] if len(targets) == 1 and played != PRINCE else self.ask_target(played, targets, kept)
        if target is None:
            return None
        guess = extra = None
        if played in (GUARD, BISHOP):
            guess = self.ask_guard_guess(cards, played, target)
            if guess is None:
                return None
        if played == BARONESS:
            others = [p for p in self._targets(HUMAN, BARONESS, forced=False) if p != target]
            if others:
                extra = self.ask_target(BARONESS, others, prompt="And a second player?", optional=True)
                extra = None if extra == "none" else extra
        return guess, target, extra

    def _ask_cardinal(self, targets):
        if len(targets) < 2:
            return None, None, None  # Not enough players to choose from: no effect
        first = self.forced if self.forced in targets else self.ask_target(CARDINAL, targets)
        if first is None:
            return None
        second = self.ask_target(CARDINAL, [p for p in targets if p != first],
                                 prompt=f"Who trades hands with {self._name(first)}?")
        return None if second is None else (None, first, second)

    def ai_turn(self):
        self._after_id = None
        player = self.current
        if player in (HUMAN, "done") or self.round_finished:
            return
        if not self.deck:
            self._compare_hands()
            return
        self.protected[player] = False  # Protection ends at the start of the player's turn
        cards = [self.hands[player][0], self.deck.pop()]
        index, guess, target = self._choose_ai_move(cards, player)
        self._play(player, cards[index], cards[1 - index], guess, target)

    def _play(self, player, played, kept, guess=None, target=None, extra=None):
        """`player` discards `played`, keeps `kept`, applies the effect and ends the turn."""
        self.hands[player] = [kept]
        self._discard(player, played)
        for known in self.known.values():
            if known.get(player) == played:
                del known[player]  # The others can no longer tell which copy was kept
        self.log_event(f"{self._act(player, 'play')} the {card_name(played)}.")
        self._sound("play")
        self._apply_effect(player, played, guess=guess, target=target, extra=extra)
        self._end_turn(player)

    def _discard(self, player, card):
        self.discards[player].append(card)
        self.discard_order.append(player)

    @staticmethod
    def _must_play_countess(cards):
        return COUNTESS in cards and (PRINCE in cards or KING in cards)

    def _targets(self, player, card, forced=True):
        """Players `card` can choose: the others still in and not protected (and the
        player itself for the Prince and the Cardinal). A Sycophant's choice is the only
        one left when it is among them (except for the Cardinal, which picks two)."""
        targets = [p for p in self._after(player) if p not in self.out and not self.protected[p]]
        if card in SELF_TARGET:
            targets.append(player)
        if forced and self.forced in targets and card != CARDINAL:
            return [self.forced]
        return targets

    def _apply_effect(self, player, card, guess=None, target=None, extra=None):
        forced, self.forced = self.forced, None  # A Sycophant's choice binds the next card only
        if card not in TARGETED:
            effect = {HANDMAID: self._handmaid, PRINCESS: self._princess, CHANCELLOR: self._chancellor}.get(card)
            if effect:  # The Spy, the Countess, the Assassin, the Count and the Constable do nothing when played
                effect(player)
            return
        self.forced = forced
        legal = self._targets(player, card)
        self.forced = None
        if card == CARDINAL:
            self._cardinal(player, legal, forced, target, extra)
            return
        if target not in legal:
            target = legal[0] if legal else None
        if target is None:
            self.log_event("Every other player is protected: no effect.")
            return
        if card in (GUARD, BISHOP) and guess is None:
            guess = random.choice(self._guessable())
        effects = {
            GUARD: lambda: self._guard(player, target, guess),
            PRIEST: lambda: self._priest(player, target),
            BARON: lambda: self._duel(player, target, lower_loses=True),
            PRINCE: lambda: self._prince(target),
            KING: lambda: self._king(player, target),
            JESTER: lambda: self._jester(player, target),
            BARONESS: lambda: self._baroness(player, target, extra),
            SYCOPHANT: lambda: self._sycophant(player, target),
            DOWAGER: lambda: self._duel(player, target, lower_loses=False),
            BISHOP: lambda: self._bishop(player, target, guess),
        }
        effects[card]()

    def _guard(self, player, target, guess):
        held = self.hands[target][0]
        named = f"{self._act(player, 'name')} {guess} for {self._name(target)}"
        if held == ASSASSIN:
            self._redraw(target)
            self._eliminate(player, f"{named}: {self._name(target)} {self._verb(target, 'reveal')} "
                                    f"the Assassin, {self._name(player)} {self._verb(player, 'are')} out!")
        elif self.ranks[held] == guess:
            self._eliminate(target, f"{named}: correct, {self._name(target)} {self._verb(target, 'are')} out!")
        else:
            self.log_event(f"{named}: wrong.")

    def _priest(self, player, target):
        seen = self.hands[target][0]
        self.known[player][target] = seen
        if player == HUMAN:
            # No message box: the AI's card shows face up in its panel while you know it.
            self.log_event(f"You look at {self._poss(target)} hand: {self._text(seen)}.")
        else:
            self.log_event(f"{self._act(player, 'look')} at {self._poss(target)} hand.")

    def _baroness(self, player, target, extra):
        others = [p for p in self._targets(player, BARONESS, forced=False) if p != target]
        if extra not in others:
            extra = None
            if player != HUMAN and others:  # The AI looks at a hand it does not know, if any
                unknown = [p for p in others if p not in self.known[player]]
                extra = unknown[0] if unknown else None
        looked = [target] + ([extra] if extra else [])
        for p in looked:
            self.known[player][p] = self.hands[p][0]
        names = " and ".join(self._poss(p) + " hand" for p in looked)
        if player == HUMAN:
            self.log_event(f"You look at {names}: " + ", ".join(self._text(self.hands[p][0]) for p in looked) + ".")
        else:
            self.log_event(f"{self._act(player, 'look')} at {names}.")

    def _duel(self, player, target, lower_loses):
        """Baron (the lower card is out) or Dowager Queen (the higher card is out)."""
        name = "Baron" if lower_loses else "Dowager Queen"
        mine, theirs = self.hands[player][0], self.hands[target][0]
        if self.ranks[mine] == self.ranks[theirs]:
            self.known[player][target], self.known[target][player] = theirs, mine
            self.log_event(f"{name}: tie ({self.ranks[mine]} against {self.ranks[theirs]}), nobody is out.")
            return
        lower = player if self.ranks[mine] < self.ranks[theirs] else target
        loser = lower if lower_loses else (target if lower == player else player)
        self._eliminate(loser, f"{name}: {self._poss(player)} {self._text(mine)} against "
                               f"{self._poss(target)} {self._text(theirs)}, "
                               f"{self._name(loser)} {self._verb(loser, 'are')} out.")

    def _handmaid(self, player):
        self.protected[player] = True
        self.log_event(f"{self._cap(player)} {self._verb(player, 'are')} protected until "
                       f"{'your' if player == HUMAN else 'its'} next turn.")

    def _prince(self, target):
        discarded, source = self._redraw(target)
        if discarded == PRINCESS:
            self._eliminate(target, f"Prince: {self._name(target)} {self._verb(target, 'discard')} "
                                    f"the Princess and {self._verb(target, 'are')} out.")
        else:
            self.log_event(f"Prince: {self._name(target)} {self._verb(target, 'discard')} the "
                           f"{self._text(discarded)} and {self._verb(target, 'take')} {source}.")

    def _redraw(self, player):
        """`player` discards their hand and draws a new card (the set-aside card if the deck
        is empty), except after discarding the Princess. Returns (discarded card, source)."""
        discarded = self.hands[player].pop()
        self._discard(player, discarded)
        for known in self.known.values():
            known.pop(player, None)
        if discarded == PRINCESS:
            return discarded, None
        if self.deck:
            self.hands[player].append(self.deck.pop())
            return discarded, "a new card"
        # Empty deck: the player takes the card set aside at the start of the round.
        self.hands[player].append(self.reserve)
        self.reserve = None
        return discarded, "the set-aside card"

    def _chancellor(self, player):
        drawn = [self.deck.pop() for _ in range(min(2, len(self.deck)))]
        if not drawn:
            self.log_event("Chancellor: the deck is empty, no effect.")
            return
        cards = self.hands[player] + drawn
        if player == HUMAN:
            keep = self.ask_chancellor_keep(list(cards))
            keep = 0 if keep is None else keep  # Closing the dialog keeps the card already in hand
        else:
            keep = self._choose_ai_chancellor_keep(cards)
        for known in self.known.values():
            known.pop(player, None)  # Nobody knows which card was kept
        self.hands[player] = [cards.pop(keep)]
        self.deck[:0] = cards  # The bottom of the deck: cards are drawn from the end of the list
        kept = f"keep the {self._text(self.hands[player][0])}" if player == HUMAN else "keeps a card"
        self.log_event(f"Chancellor: {self._name(player)} {kept} and {self._verb(player, 'put')} "
                       f"{len(cards)} card(s) at the bottom of the deck.")

    def _swap(self, a, b):
        """`a` and `b` trade hands; what anyone knew follows the cards, and each knows what it gave."""
        given_by_a, given_by_b = self.hands[a][0], self.hands[b][0]
        self.hands[a][0], self.hands[b][0] = given_by_b, given_by_a
        for known in self.known.values():
            about_a, about_b = known.pop(a, None), known.pop(b, None)
            if about_b is not None:
                known[a] = about_b
            if about_a is not None:
                known[b] = about_a
        self.known[a][b], self.known[b][a] = given_by_a, given_by_b

    def _king(self, player, target):
        self._swap(player, target)
        if HUMAN in (player, target):
            received = f"you receive the {self._text(self.hands[HUMAN][0])}"
        else:
            received = "you do not see the cards"
        self.log_event(f"{self._act(player, 'trade')} hands with {self._name(target)}: {received}.")

    def _cardinal(self, player, legal, forced, first, second):
        if player != HUMAN:  # The AI trades with the player it chose (with the Sycophant's choice if any)
            first, second = player, (forced if forced in legal and forced != player else first)
        if first not in legal or second not in legal or first == second:
            self.log_event("Cardinal: not enough players can be chosen, no effect.")
            return
        self._swap(first, second)
        looked = second if player == first else first
        if player not in (first, second):
            self.known[player][looked] = self.hands[looked][0]
        text = f"Cardinal: {self._name(first)} and {self._name(second)} trade hands"
        if player == HUMAN:
            seen = self.hands[looked][0]
            self.log_event(f"{text}; you look at {self._poss(looked)} hand: {self._text(seen)}.")
        else:
            mine = f": you receive the {self._text(self.hands[HUMAN][0])}" if HUMAN in (first, second) else ""
            self.log_event(text + mine + ".")

    def _jester(self, player, target):
        self.jester = (player, target)
        self.log_event(f"{self._act(player, 'give')} the Jester token to {self._name(target)}.")

    def _sycophant(self, player, target):
        self.forced = target
        self.log_event(f"Sycophant: the next card that chooses a player must choose {self._name(target)}.")

    def _bishop(self, player, target, guess):
        named = f"{self._act(player, 'name')} {guess} for {self._name(target)}"
        if self.ranks[self.hands[target][0]] != guess:
            self.log_event(f"{named}: wrong.")
            return
        self.scores[player] += 1
        self.log_event(f"{named}: correct, {self._name(player)} {self._verb(player, 'gain')} a token!")
        if self._bishop_redraw(target):
            discarded, source = self._redraw(target)
            self.log_event(f"{self._act(target, 'discard')} the {self._text(discarded)} "
                           f"and {self._verb(target, 'take')} {source}.")

    def _bishop_redraw(self, target):
        """Whether the Bishop's target discards its hand to draw a new card (it may)."""
        card = self.hands[target][0]
        if card == PRINCESS:
            return False  # Discarding her would knock the player out
        if target == HUMAN:
            return messagebox.askyesno("Bishop", f"Your card is known. Discard your {self._text(card)} "
                                                 "and draw a new card?")
        return self.ranks[card] <= 4

    def _princess(self, player):
        self._eliminate(player, f"{self._act(player, 'discard')} the Princess: "
                                f"{self._name(player)} {self._verb(player, 'are')} out.")

    def _eliminate(self, player, reason):
        if self.round_finished or player in self.out:
            return
        self.out.add(player)
        if CONSTABLE in self.discards[player]:
            self.scores[player] += 1
            reason += f" Constable: {self._name(player)} {self._verb(player, 'gain')} a token."
        alive = self._active()
        if len(alive) == 1:
            self._award_round(alive, reason)
            return
        self.log_event(reason)
        if player == HUMAN:
            self.status.config(text="You are out of this round: the AIs finish it.")

    def _end_value(self, player):
        """Value of a hand at the end of the round: its rank, +1 per Count discarded;
        a Bishop loses to any Princess still in the round."""
        card = self.hands[player][0]
        value = self.ranks[card] + self.discards[player].count(COUNT)
        if card == BISHOP:
            princesses = [self.ranks[PRINCESS] + self.discards[p].count(COUNT)
                          for p in self._active() if p != player and self.hands[p][0] == PRINCESS]
            if princesses:
                value = min(value, min(princesses) - 0.5)
        return value

    def _compare_hands(self):
        alive = self._active()
        values = {p: self._end_value(p) for p in alive}
        best = max(values.values())
        top = [p for p in alive if values[p] == best]
        cards = ", ".join(f"{self._label(p)}: {self._text(self.hands[p][0])}" for p in alive)
        reason = f"The deck is empty. {cards}."
        if len(top) > 1:
            totals = {p: sum(self.ranks[c] for c in self.discards[p]) for p in top}
            most = max(totals.values())
            top = [p for p in top if totals[p] == most]
            reason = (f"The deck is empty. {cards}; discard totals "
                      + " against ".join(str(totals[p]) for p in totals) + ".")
            if len(top) > 1 and not self.shared_draw:
                top = []
                reason = reason[:-1] + ": a draw."
        self._award_round(top, reason)

    def _spy_bonus(self):
        """The only player still in who played or discarded a Spy (None if several or nobody did)."""
        spies = [p for p in self._active() if SPY in self.discards[p]]
        return spies[0] if len(spies) == 1 else None

    def _award_round(self, winners, reason):
        if self.round_finished:
            return
        self._cancel_ai_turn()
        self.round_finished = True
        self.current = "done"
        self.busy = True
        self.human_drawn = None
        for winner in winners:
            self.scores[winner] += 1
        if len(winners) > 1:
            names = " and ".join(self._name(p) for p in winners)
            reason += f" {names[0].upper() + names[1:]} win the round."
        spy = self._spy_bonus()
        if spy:
            self.scores[spy] += 1
            reason += f"\n{self._cap(spy)} {self._verb(spy, 'are')} the only one with a Spy: one more token."
        if self.jester and self.jester[1] in winners:
            giver = self.jester[0]
            self.scores[giver] += 1
            reason += f"\nJester: {self._name(giver)} {self._verb(giver, 'gain')} a token too."
        # A winner starts the next round; after a draw, the next player starts.
        order = [self.next_starter] + self._after(self.next_starter)
        self.next_starter = next((p for p in order if p in winners), order[1])
        if HUMAN in winners:
            title, sound = "Round won!", "win"
        elif winners:
            title, sound = "Round lost", "lose"
        else:
            title, sound = "Draw", "tie"
        self.log_event(reason)
        self.status.config(text=f"{title.rstrip('!')}. Click “{'New game' if self._match_over() else 'New round'}” to continue.")
        self.refresh()
        self._sound(sound)
        score = "Score: " + " — ".join(f"{self._name(p)} {self.scores[p]}" for p in self.players) + "."
        if self._match_over():
            messagebox.showinfo("Game over", f"{reason}\n\n{score}\n{self._champion_text()}")
        else:
            messagebox.showinfo(title, f"{reason}\n\n{score}")

    def _champion_text(self):
        best = max(self.scores.values())
        champions = [p for p in self.players if self.scores[p] == best]
        if champions == [HUMAN]:
            return "You win the game!"
        if HUMAN in champions:
            return "You share the victory!"
        names = " and ".join(self._name(p) for p in champions)
        return f"{names[0].upper() + names[1:]} {'wins' if len(champions) == 1 else 'win'} the game."

    # --- AI ----------------------------------------------------------------

    def _choose_ai_move(self, cards, player=AI):
        """Return (index of the card to play, Guard or Bishop guess, target)."""
        if self._must_play_countess(cards):
            return cards.index(COUNTESS), None, None

        # Cards the AI has not seen: the other players' cards are among them.
        left = unseen_counts(self._seen_by(player, cards), self.card_counts)
        left = {c: n for c, n in left.items() if n > 0}
        total = sum(left.values()) or 1

        best = None
        for index, card in enumerate(cards):
            kept = cards[1 - index]
            score, guess, target = self._score_move(player, card, kept, left, total)
            score += 0.3 * self.ranks[kept] + random.random() * 0.1  # Keep the higher card for the end of the deck
            if best is None or score > best[0]:
                best = (score, index, guess, target)
        return best[1], best[2], best[3]

    def _choose_ai_chancellor_keep(self, cards):
        """Index of the card the AI keeps with the Chancellor: the highest one, for the end of the deck."""
        return max(range(len(cards)), key=lambda i: self.ranks[cards[i]])

    def _score_move(self, player, card, kept, left, total):
        """Return (score, guess, target) for `player` playing `card` and keeping `kept`."""
        if card not in TARGETED:
            return self._score_other(card), None, None
        targets = self._targets(player, card)
        others = [p for p in targets if p != player]
        known = self.known[player]
        if card == PRINCE:
            options = [(95 if known.get(p) == PRINCESS else 5, None, p) for p in others]
            if player in targets:
                options.append((-1000 if kept == PRINCESS else 3 - self.ranks[kept] * 0.5, None, player))
            return max(options, key=lambda o: o[0])
        if not others:
            return 1, None, None  # Every other player is protected: the card does nothing
        if card in (GUARD, BISHOP):
            options = [self._score_guess(card, known.get(p), left, total) + (p,) for p in others]
        elif card in (BARON, DOWAGER):
            options = [(self._score_duel(card, kept, known.get(p), left, total), None, p) for p in others]
        elif card in (KING, CARDINAL):
            options = [(self._score_swap(kept, known.get(p)) - (card == CARDINAL) * 0.5, None, p) for p in others]
        elif card in (PRIEST, BARONESS):
            unknown = [p for p in others if p not in known]
            options = [((6.5 if card == BARONESS else 6) if unknown else 2, None, (unknown or others)[0])]
        elif card == JESTER:  # The player most likely to win, from what the AI knows
            options = [(4, None, max(others, key=lambda p: self.ranks[known[p]] if p in known else 4.5))]
        else:  # Sycophant
            options = [(3, None, random.choice(others))]
        return max(options, key=lambda o: o[0])

    def _score_guess(self, card, known_card, left, total):
        """(score, value to name) for a Guard or a Bishop aimed at a player."""
        if known_card is not None:
            if known_card == ASSASSIN and card == GUARD:
                return -500, None
            if self.ranks[known_card] != 1:
                return (100 if card == GUARD else 80), self.ranks[known_card]
        by_value = Counter()
        for c, n in left.items():
            if self.ranks[c] != 1:
                by_value[self.ranks[c]] += n
        if not by_value:
            return 1, random.choice(self._guessable())
        weight = max(by_value.values())
        guess = random.choice([v for v, n in by_value.items() if n == weight])
        score = (8 if card == GUARD else 6) + 40 * weight / total
        if card == GUARD:
            score -= 60 * left.get(ASSASSIN, 0) / total  # An unseen Assassin could knock the AI out
        return score, guess

    def _score_duel(self, card, kept, known_card, left, total):
        """Baron (wins with the higher card) or Dowager Queen (wins with the lower card)."""
        mine = self.ranks[kept]

        def wins(theirs):
            return mine > theirs if card == BARON else mine < theirs

        if known_card is None:
            won = sum(n for c, n in left.items() if wins(self.ranks[c]))
            lost = sum(n for c, n in left.items() if self.ranks[c] != mine and not wins(self.ranks[c]))
            return 5 + 40 * (won - lost) / total
        theirs = self.ranks[known_card]
        if theirs == mine:
            return 1
        return 90 if wins(theirs) else -500

    def _score_swap(self, kept, known_card):
        if known_card is None:
            return 6 - self.ranks[kept]
        return 3 + self.ranks[known_card] - self.ranks[kept]

    @staticmethod
    def _score_other(card):
        scores = {
            PRINCESS: -1000,
            SPY: 6,  # A token if nobody else plays one, and the lowest card to keep
            CHANCELLOR: 4,  # Two more cards to choose from
            HANDMAID: 7,
            ASSASSIN: 0.5,  # Better kept: it knocks out the next Guard
            COUNT: 5,
            CONSTABLE: 5.5,
        }
        return scores.get(card, 2)  # The Countess played freely: harmless


if __name__ == "__main__":
    root = tk.Tk()
    LoveLetterGame(root)
    root.mainloop()
