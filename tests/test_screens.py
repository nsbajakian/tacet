from types import SimpleNamespace

from tacet.input import Action
from tacet.screens.base import ScreenManager
from tacet.screens.title import ENTRIES, TitleScreen


class Rec:
    paused_by_focus = True

    def __init__(self, name, log):
        self.name, self.log = name, log

    def enter(self, app, **kw):
        self.log.append(("enter", self.name, kw))

    def exit(self):
        self.log.append(("exit", self.name))

    def on_action(self, a): ...
    def update(self, dt): ...
    def draw(self): ...


def test_push_pop_replace_order():
    log = []
    m = ScreenManager(None)
    a, b, c = (Rec(n, log) for n in "abc")
    m.push(a)
    m.push(b, x=1)  # overlay: a stays under it
    assert m.top is b and len(m) == 2
    assert log == [("enter", "a", {}), ("enter", "b", {"x": 1})]
    m.replace(c)
    assert m.top is c and len(m) == 2
    assert log[-2:] == [("exit", "b"), ("enter", "c", {})]
    m.pop()
    assert m.top is a
    m.clear()
    assert not m and log[-1] == ("exit", "a")


def title(tmp_path, save=False):
    if save:
        (tmp_path / "save1.json").write_text("{}")
    posted, quit_calls = [], []
    app = SimpleNamespace(
        data_dir=tmp_path,
        msgs=SimpleNamespace(post=lambda t, **k: posted.append(t)),
        quit=lambda: quit_calls.append(1),
    )
    t = TitleScreen()
    t.enter(app)
    return t, posted, quit_calls


def test_title_skips_disabled_continue(tmp_path):
    t, _, _ = title(tmp_path)
    t.on_action(Action.MENU_DOWN)
    assert ENTRIES[t.sel] == "Quit"  # Continue is dim without a save
    t.on_action(Action.MENU_UP)
    assert ENTRIES[t.sel] == "New game"


def test_title_continue_available_with_save(tmp_path):
    t, _, _ = title(tmp_path, save=True)
    t.on_action(Action.MENU_DOWN)
    assert ENTRIES[t.sel] == "Continue"


def test_title_quit_and_placeholder_actions(tmp_path):
    t, posted, quit_calls = title(tmp_path)
    t.on_action(Action.SELECT)
    assert posted and not quit_calls
    t.on_action(Action.MENU_UP)  # wraps to Quit
    t.on_action(Action.SELECT)
    assert quit_calls == [1]
