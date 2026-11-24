"""Drive the real LoveLetter.py window: click cards, answer dialogs, take screenshots.

Runs the game in this process (the real LoveLetterGame on a real Tk window and
mainloop) and drives it with Tk events, the way a mouse would: <Enter> to hover a
card, <Button-1> to play it, ttk.Button.invoke() for the Guard / Prince dialogs.

Usage (from the repository root, with the venv's python):
    .venv/Scripts/python .claude/skills/run-loveletter/driver.py [--rounds 1] [--seed 7]
        [--pick smart|left|right|random] [--guess CARD] [--target ai|self]
        [--keep high|first] [--edition classic|2019|premium] [--players N] [--out DIR] [--launch-only]
"""
import argparse, ctypes, os, random, sys, tempfile, tkinter as tk
import ctypes.wintypes as wt
from pathlib import Path
from tkinter import ttk

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))

from PIL import Image  # noqa: E402
import LoveLetter as ll  # noqa: E402


u32, g32 = ctypes.windll.user32, ctypes.windll.gdi32


def capture(hwnd):
    """PrintWindow on the HWND: works when the window is covered, on any monitor and
    at any scaling, and catches no fade-in animation (a screen grab did all three)."""
    r = wt.RECT()
    u32.GetWindowRect(hwnd, ctypes.byref(r))
    w, h = r.right - r.left, r.bottom - r.top
    hdc = u32.GetWindowDC(hwnd)
    mdc = g32.CreateCompatibleDC(hdc)
    bmp = g32.CreateCompatibleBitmap(hdc, w, h)
    g32.SelectObject(mdc, bmp)
    u32.PrintWindow(hwnd, mdc, 2)  # PW_RENDERFULLCONTENT
    buf = ctypes.create_string_buffer(w * h * 4)
    bi = (ctypes.c_uint32 * 10)(40, w, (-h) & 0xFFFFFFFF, 1 | (32 << 16), 0, 0, 0, 0, 0, 0)
    g32.GetDIBits(mdc, bmp, 0, h, buf, bi, 0)
    g32.DeleteObject(bmp); g32.DeleteDC(mdc); u32.ReleaseDC(hwnd, hdc)
    return Image.frombuffer("RGB", (w, h), buf, "raw", "BGRX", 0, 1)


def log(msg):
    print(msg, flush=True)


class Driver:
    def __init__(self, args):
        self.a = args
        self.out = Path(args.out)
        self.out.mkdir(parents=True, exist_ok=True)
        for old in self.out.glob("*.png"):
            old.unlink()
        self.n = 0
        self.answering = False
        self.turn = 0
        self.rounds_done = 0
        self.rng = random.Random(args.seed)
        if args.seed is not None:
            random.seed(args.seed)  # The game shuffles with the global random module

        # Native message boxes (round over, Priest, Countess warning) run a modal
        # Win32 loop that nothing here can click: log them and answer "yes".
        for kind in ("showinfo", "showwarning", "askyesno"):
            setattr(ll.messagebox, kind, self._box(kind))

        self.root = tk.Tk()
        self.game = ll.LoveLetterGame(self.root)
        if args.edition != "classic" or args.players:
            # The edition and the number of players apply from a new game, like the footer's boxes
            self.game.edition_var.set(ll.EDITIONS[args.edition]["name"])
            self.game._update_players_box()
            if args.players:
                self.game.players_var.set(args.players)
                self.game._update_players_box()  # Keeps the number in the edition's range
            self.game.restart()

    def _box(self, kind):
        def box(title, message, **_):
            log(f"[{kind}] {title}: {message!r}")
            self.shot(f"box_{title}", events=False)
            return True
        return box

    def shot(self, name, widget=None, events=True):
        widget = widget or self.root
        # update() runs pending callbacks: never from inside a game call (message
        # box), or step() re-enters and plays on before the screenshot is taken.
        self.root.update() if events else self.root.update_idletasks()
        self.n += 1
        path = self.out / f"{self.n:02d}_{name.replace(' ', '_')}.png"
        # wm_frame() is the outer Win32 window (title bar included) of a toplevel.
        capture(int(widget.wm_frame(), 16)).save(path)
        log(f"  [screenshot] {path}")

    def answer_dialogs(self):
        """Poll for the choices: on the board (target to click, value prompt over the table)
        or in a dialog (the Chancellor, which blocks in wait_window)."""
        g = self.game
        if g.choice is not None and not self.answering:
            self.answering = True  # One answer per choice: the next poll may come before it closes
            self.root.after(0, self.answer_choice)
        for dialog in [w for w in self.root.winfo_children() if isinstance(w, tk.Toplevel)]:
            buttons = [b for b in dialog.winfo_children()
                       if isinstance(b, ttk.Button) and b.cget("text") != "Cancel"]
            self.shot(f"dialog_{dialog.title()}", dialog)
            # Chancellor: "Keep the <name> (<value>)", card in hand first
            ranks = [int(b.cget("text").rsplit("(", 1)[1].rstrip(")")) for b in buttons]
            button = buttons[0] if self.a.keep == "first" else buttons[ranks.index(max(ranks))]
            log(f"[dialog] {dialog.title()}: {button.cget('text')}")
            button.invoke()
        self.root.after(200, self.answer_dialogs)

    def answer_choice(self):
        g = self.game
        choice = g.choice
        if choice is None:
            self.answering = False
            return
        buttons = [w for row in g.prompt.winfo_children() for w in [row] + row.winfo_children()
                   if isinstance(w, ttk.Button) and not w.cget("text").startswith("Cancel")]
        if choice["kind"] == "value":
            self.shot("choice_value")
            # The cards of the deck (but the Guard) over the table: click the one to name
            cards = g.prompt_cards
            matching = [w for c, w in cards if ll.card_name(c).lower() == self.a.guess] if self.a.guess else []
            widget = matching[0] if matching else self.rng.choice([w for _c, w in cards])
            name = widget.winfo_children()[1]  # The card name, second child of the card frame
            log(f"[choice] value: clicking the {name.cget('text')} card")
            self.answering = False
            name.event_generate("<Button-1>")
            return
        # A player to choose: click the AI's card, or one of your cards for yourself
        # ("Nobody else" is a button over the table, for the Baroness's second player)
        targets = choice["targets"]
        ais = [p for p in targets if p != ll.HUMAN]
        if self.a.target == "self" and ll.HUMAN in targets:
            target = ll.HUMAN
        elif self.a.target == "random":
            target = self.rng.choice(targets + (["none"] if buttons else []))
        else:
            target = ais[0] if ais else ll.HUMAN
        self.shot("choice_target")
        self.answering = False
        if target == "none":
            log("[choice] target: nobody else")
            buttons[0].invoke()
        elif target == ll.HUMAN:
            log("[choice] target: yourself (clicking your card)")
            g.card_buttons.winfo_children()[0].winfo_children()[1].winfo_children()[1].event_generate("<Button-1>")
        else:
            log(f"[choice] target: clicking {g._label(target)}'s card")
            g.opponent_widgets[target][4].event_generate("<Button-1>")  # The holder of the AI's card

    def choose(self, cards):
        if self.game._must_play_countess(cards):
            return cards.index(ll.COUNTESS)
        if self.a.pick == "left":
            return 0
        if self.a.pick == "right":
            return 1
        if self.a.pick == "random":
            return self.rng.randrange(2)
        # smart: never the Princess, otherwise play the lower card (value of the edition)
        if ll.PRINCESS in cards:
            return 1 - cards.index(ll.PRINCESS)
        ranks = self.game.ranks
        return 0 if ranks[cards[0]] <= ranks[cards[1]] else 1

    def dialog_open(self):
        return any(isinstance(w, tk.Toplevel) for w in self.root.winfo_children())

    def step(self):
        g = self.game
        if self.dialog_open() or g.choice is not None:
            pass  # answer_dialogs() handles it; event_generate ignores the dialog's grab
        elif g.round_finished:
            self.rounds_done += 1
            self.shot("round_end")
            log(f"Round {g.round_number} over. Score: "
                + ", ".join(f"{g._label(p)} {g.scores[p]}" for p in g.players))
            if self.rounds_done >= self.a.rounds:
                return self.quit()
            if g._match_over():
                log("Game over")
                return self.quit()
            log('Clicking "New round"')
            g.new_button.invoke()
        elif g.current == ll.HUMAN and not g.busy and g.human_drawn is not None:
            cards = [g.hands[ll.HUMAN][0], g.human_drawn]
            index = self.choose(cards)
            holder = g.card_buttons.winfo_children()[index]
            name_label = holder.winfo_children()[1].winfo_children()[1]
            self.turn += 1
            log(f"Turn {self.turn}: hand {[ll.card_name(c) for c in cards]}, clicking {name_label.cget('text')}")
            name_label.event_generate("<Enter>")
            self.shot(f"turn{self.turn}")
            name_label.event_generate("<Button-1>")
        self.root.after(300, self.step)

    def quit(self):
        log("Log of the last round:\n  " + "\n  ".join(self.game.log))
        self.root.after(100, self.root.destroy)

    def run(self):
        def start():
            self.shot("start")
            if self.a.launch_only:
                return self.quit()
            self.step()
        self.root.after(1000, start)
        self.root.after(1000, self.answer_dialogs)
        self.root.mainloop()
        log("Game closed")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--rounds", type=int, default=1, help="rounds to play (stops early at the end of the game)")
    p.add_argument("--seed", type=int, help="seed the shuffle and the driver's choices to replay a deal")
    p.add_argument("--pick", choices=("smart", "left", "right", "random"), default="smart",
                   help="which card to play (smart: never the Princess, else the lower card)")
    p.add_argument("--guess", type=str.lower, choices=[ll.card_name(c).lower() for c in ll.CARD_INFO if c != ll.GUARD],
                   help="card whose value is named with the Guard or the Bishop (random by default, "
                        "and when the card is not in the edition)")
    p.add_argument("--target", choices=("ai", "self", "random"), default="ai",
                   help="player chosen in the target dialogs: the first AI offered, yourself when offered, or random")
    p.add_argument("--keep", choices=("high", "first"), default="high",
                   help="card kept with the Chancellor: the highest value, or the card already in hand")
    p.add_argument("--edition", choices=tuple(ll.EDITIONS), default="classic",
                   help="classic: 16 cards, 2-4 players; 2019: 21 cards with the Spy and the Chancellor, "
                        "2-6 players; premium: 32 cards, 5-8 players")
    p.add_argument("--players", type=int, choices=range(2, 9),
                   help="number of players, you included (2 by default, 5 for premium; kept in the edition's range)")
    p.add_argument("--out", default=os.path.join(tempfile.gettempdir(), "loveletter-run"), help="screenshot folder")
    p.add_argument("--launch-only", action="store_true", help="screenshot the first turn, then quit")
    Driver(p.parse_args()).run()


if __name__ == "__main__":
    main()
