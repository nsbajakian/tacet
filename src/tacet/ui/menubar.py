"""Custom dark menu strip (UI_STYLE §6): Game, View, Help and a context label."""

import tkinter as tk
from typing import Any

from tacet.layout import MENU_H
from tacet.ui.popup import PopupMenu

PAD = 8  # px at S = 1
MENU_NAMES = ("Game", "View", "Help")
# (settings field, label)
VIEW_TOGGLES = (
    ("always_on_top", "Always on top"),
    ("reduced_motion", "Reduced motion"),
    ("auto_pause", "Pause when inactive"),
    ("show_fps", "Show frame rate"),
)


class MenuStrip(tk.Frame):
    """The strip is a 20 px Frame of Labels; each opens a self-drawn `PopupMenu` below it.

    Menus are not modal: the Tk loop keeps running, `app.menu_open` pauses the sim while
    one is up, and the app sends key presses here first (`handle_key`).

    `app` supplies `palette`, `S`, `font_menu`, `settings`, `commands`, `set_setting()`,
    `menu_open` and `can_save()`.
    """

    def __init__(self, parent: tk.Misc, app: Any) -> None:
        p, s = app.palette, app.S
        super().__init__(parent, bg=p.surface, height=round(MENU_H * s), bd=0, highlightthickness=0)
        self.pack_propagate(False)
        self.app = app
        self.current: str | None = None
        self._alt_pending = False
        self._anchor = ""  # window geometry when the open menu was posted
        self.labels: dict[str, tk.Label] = {}
        self.menus: dict[str, PopupMenu] = {}
        self._vars: dict[str, tk.BooleanVar] = {}
        self._game_items: dict[str, int] = {}
        pad = round(PAD * s)
        for name in MENU_NAMES:
            lab = tk.Label(
                self, text=name, bg=p.surface, fg=p.text, font=app.font_menu, padx=pad, pady=0,
                bd=0, underline=0,
            )  # fmt: skip
            lab.pack(side="left", fill="y")
            lab.bind("<Enter>", lambda _e, n=name: self._hover(n, True))
            lab.bind("<Leave>", lambda _e, n=name: self._hover(n, False))
            lab.bind("<Button-1>", lambda _e, n=name: self._click(n))
            self.labels[name] = lab
        self.context = tk.Label(
            self, text="", bg=p.surface, fg=p.dim, font=app.font_menu, padx=pad, pady=0, bd=0
        )
        self.context.pack(side="right", fill="y")
        self._build_menus()
        self._bind_keys()

    # -- menus -------------------------------------------------------------------------

    def _new_menu(self) -> PopupMenu:
        a = self.app
        return PopupMenu(
            self, a.palette, a.font_menu, a.S, on_close=self._closed, on_key=self.handle_key
        )

    def _build_menus(self) -> None:
        game = self._new_menu()
        for key, label in (("new", "New game…"), ("continue", "Continue"), ("save", "Save")):
            game.add_command(label=label, command=lambda k=key: self._run(k))
            self._game_items[key] = game.index("end")
        game.add_separator()
        game.add_command(label="Quit", accelerator="Ctrl+Q", command=lambda: self._run("quit"))
        self._game_items["quit"] = game.index("end")
        self.menus["Game"] = game

        view = self._new_menu()
        for field, label in VIEW_TOGGLES:
            var = tk.BooleanVar(master=self, value=bool(getattr(self.app.settings, field)))
            self._vars[field] = var
            view.add_checkbutton(label=label, variable=var, command=lambda f=field: self._toggle(f))
        self.menus["View"] = view

        helpm = self._new_menu()
        helpm.add_command(label="Controls", accelerator="F1", command=lambda: self._run("controls"))
        helpm.add_command(label="About", command=lambda: self._run("about"))
        self.menus["Help"] = helpm
        for idx, key in enumerate(("controls", "about")):
            ok = bool(self.app.commands.get(key))
            helpm.entryconfigure(idx, state="normal" if ok else "disabled")
        self._refresh_game()

    def _refresh_game(self) -> None:
        """Enable items that have a command; Save only while docked."""
        game, cmds = self.menus["Game"], self.app.commands
        for key, idx in self._game_items.items():
            ok = bool(cmds.get(key)) and (key != "save" or self.app.can_save())
            game.entryconfigure(idx, state="normal" if ok else "disabled")

    def _run(self, key: str) -> None:
        cmd = self.app.commands.get(key)
        if cmd:
            cmd()

    def _toggle(self, field: str) -> None:
        self.app.set_setting(field, bool(self._vars[field].get()))

    def sync_settings(self) -> None:
        for field, var in self._vars.items():
            var.set(bool(getattr(self.app.settings, field)))

    def set_context(self, text: str) -> None:
        self.context.configure(text=text)

    # -- opening and closing -------------------------------------------------------------

    def _hover(self, name: str, inside: bool) -> None:
        if inside and self.current and name != self.current:
            self.open(name)  # hovering another label while a menu is open switches to it
        elif self.current != name:
            p = self.app.palette
            self.labels[name].configure(bg=p.line if inside else p.surface)

    def _click(self, name: str) -> None:
        if self.current == name:
            self.close()
        else:
            self.open(name)

    def _mark_open(self, name: str | None) -> None:
        p = self.app.palette
        self.current = name
        for n, lab in self.labels.items():
            lab.configure(bg=p.line if n == name else p.surface)

    def open(self, name: str, keyboard: bool = False) -> None:
        """Open a menu below its label, replacing any open one."""
        if self.current:
            self.close()
        if name == "Game":
            self._refresh_game()
        lab = self.labels[name]
        self._mark_open(name)
        self.app.menu_open = True
        x, y = lab.winfo_rootx(), lab.winfo_rooty() + lab.winfo_height()
        self._anchor = self.winfo_toplevel().winfo_geometry()
        self.menus[name].post(x, y, keyboard=keyboard)

    def close(self) -> None:
        if self.current:
            self.menus[self.current].unpost()  # calls _closed

    def _closed(self) -> None:
        self._mark_open(None)
        self.app.menu_open = False
        try:
            self.winfo_toplevel().focus_set()
        except tk.TclError:
            pass

    def click_outside(self, widget: Any) -> None:
        """A click anywhere that isn't the open menu or the strip closes the menu."""
        if not self.current:
            return
        if self.menus[self.current].contains(widget) or widget in self.labels.values():
            return
        self.close()

    # -- keyboard --------------------------------------------------------------------------

    def handle_key(self, keysym: str) -> bool:
        """Keys while a menu is open. True if used; other keys close the menu first."""
        if not self.current:
            return False
        if keysym in ("Left", "Right"):
            i = MENU_NAMES.index(self.current) + (1 if keysym == "Right" else -1)
            self.open(MENU_NAMES[i % len(MENU_NAMES)], keyboard=True)
            return True
        if keysym in ("Alt_L", "Alt_R"):
            return True  # handled on release
        if self.menus[self.current].handle_key(keysym):
            return True
        self.close()
        return False

    def _bind_keys(self) -> None:
        top = self.winfo_toplevel()
        for name in MENU_NAMES:
            top.bind(
                f"<Alt-KeyPress-{name[0].lower()}>",
                lambda _e, n=name: self._alt_key(n),
                add="+",
            )
        top.bind("<KeyPress-Alt_L>", self._alt_down, add="+")
        top.bind("<KeyPress-Alt_R>", self._alt_down, add="+")
        top.bind("<KeyRelease-Alt_L>", self._alt_up, add="+")
        top.bind("<KeyRelease-Alt_R>", self._alt_up, add="+")
        top.bind("<KeyPress>", self._other_key, add="+")
        top.bind_all("<ButtonPress>", lambda e: self.click_outside(e.widget), add="+")
        top.bind("<Configure>", lambda e: self._moved(e, top), add="+")

    def _moved(self, e: tk.Event, top: tk.Misc) -> None:
        """Close when the window moves or resizes, or the menu would float.

        On Windows, Tk also sends <Configure> when only the stacking order changes, which
        posting the popup itself does, so compare the geometry instead.
        """
        if e.widget is top and self.current and top.winfo_geometry() != self._anchor:
            self.close()

    def _alt_key(self, name: str) -> str:
        self._alt_pending = False
        self.open(name, keyboard=True)
        return "break"  # keep the Windows system menu from opening

    def _alt_down(self, _e: tk.Event) -> None:
        self._alt_pending = True

    def _other_key(self, e: tk.Event) -> None:
        if e.keysym not in ("Alt_L", "Alt_R"):
            self._alt_pending = False

    def _alt_up(self, _e: tk.Event) -> str | None:
        if self._alt_pending:  # Alt pressed and released alone: toggle the Game menu
            self._alt_pending = False
            if self.current:
                self.close()
            else:
                self.open("Game", keyboard=True)
            return "break"
        return None
