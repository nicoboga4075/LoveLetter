"""Drive the real LoveLetter.py window: click cards, answer dialogs, take screenshots.

Runs the game in this process (the real LoveLetterGame on a real Tk window and
mainloop) and drives it with Tk events, the way a mouse would: <Enter> to hover a
card, <Button-1> to play it, ttk.Button.invoke() for the Guard / Prince dialogs.

Usage (from the repository root, with the venv's python):
    .venv/Scripts/python .claude/skills/run-loveletter/driver.py [--rounds 1] [--seed 7]
        [--pick smart|left|right|random] [--guess 2-8] [--target ai|self]
        [--out DIR] [--launch-only]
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
        """Poll for the Guard / Prince dialogs (they block in wait_window)."""
        for dialog in [w for w in self.root.winfo_children() if isinstance(w, tk.Toplevel)]:
            buttons = [b for b in dialog.winfo_children() if isinstance(b, ttk.Button)][:-1]  # minus Cancel
            self.shot(f"dialog_{dialog.title()}", dialog)
            if dialog.title() == "Guard":
                wanted = self.a.guess or self.rng.choice(ll.GUESSABLE)
                button = next(b for b in buttons if b.cget("text").startswith(f"{wanted} "))
            else:  # Prince: "The AI" first, "Yourself" second
                button = buttons[0 if self.a.target == "ai" else 1]
            log(f"[dialog] {dialog.title()}: {button.cget('text')}")
            button.invoke()
        self.root.after(200, self.answer_dialogs)

    def choose(self, cards):
        if self.game._must_play_countess(cards):
            return cards.index(7)
        if self.a.pick == "left":
            return 0
        if self.a.pick == "right":
            return 1
        if self.a.pick == "random":
            return self.rng.randrange(2)
        # smart: never the Princess, otherwise play the lower card
        if 8 in cards:
            return 1 - cards.index(8)
        return 0 if cards[0] <= cards[1] else 1

    def dialog_open(self):
        return any(isinstance(w, tk.Toplevel) for w in self.root.winfo_children())

    def step(self):
        g = self.game
        if self.dialog_open():
            pass  # answer_dialogs() handles it; event_generate ignores the dialog's grab
        elif g.round_finished:
            self.rounds_done += 1
            self.shot("round_end")
            log(f"Round {g.round_number} over. Score: you {g.scores[ll.HUMAN]} — {g.scores[ll.AI]} AI")
            if self.rounds_done >= self.a.rounds:
                return self.quit()
            if g._match_over():
                log("Game over")
                return self.quit()
            log('Clicking "New round"')
            g.new_button.invoke()
        elif g.current == ll.HUMAN and not g.busy:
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
    p.add_argument("--guess", type=int, choices=ll.GUESSABLE, help="card named with the Guard (random by default)")
    p.add_argument("--target", choices=("ai", "self"), default="ai", help="target of the Prince")
    p.add_argument("--out", default=os.path.join(tempfile.gettempdir(), "loveletter-run"), help="screenshot folder")
    p.add_argument("--launch-only", action="store_true", help="screenshot the first turn, then quit")
    Driver(p.parse_args()).run()


if __name__ == "__main__":
    main()
