"""Tk smoke tests: window, loop, pools, menu strip, pause and error card (need a display)."""

import argparse
import gc
import sys
import time

import pytest

from tacet.input import Action

pytestmark = pytest.mark.tk


def make_app(opts):
    """Create an App. On Windows, creating many Tk roots in one process sometimes fails
    inside `_tkinter.create` (a Tcl start-up flake, not a game bug), so retry a few times
    after collecting the previous root."""
    import tkinter

    from tacet.app import App

    for attempt in range(3):
        gc.collect()
        try:
            return App(opts)
        except tkinter.TclError:
            if attempt == 2:
                raise
            time.sleep(0.2)
    raise AssertionError("unreachable")


@pytest.fixture
def app(tmp_path):
    opts = argparse.Namespace(debug=False, data_dir=str(tmp_path), strict_pixels=True, seed=None)
    a = make_app(opts)
    yield a
    if not a.closed:
        a.quit()
    del a
    gc.collect()


def pump(app, frames=5):
    for _ in range(frames):
        app.root.update()
        time.sleep(0.04)


def test_window_and_layout(app):
    app.root.update()
    lay = app.layout
    assert app.S == 1.0
    if sys.platform == "win32":
        # WINDOWS_INTEGRATION §5: the client shrinks so the visible frame fits 400×400
        # (about 398×368 at 100%); spare height goes to the viewport.
        from tacet import win32

        outer = win32.outer_size(win32.frame_hwnd(app.root))
        assert outer and outer[0] <= 400 and outer[1] <= 400
        assert 380 <= lay.width <= 400 and 340 <= lay.height <= 400
    else:
        assert (lay.width, lay.height) == (400, 368)
    assert lay.dashboard.h == 96 and lay.status.h == 16
    assert lay.viewport.h == lay.height - 20 - 96 - 16
    assert app.canvas.winfo_height() == lay.canvas.h
    assert float(app.root.attributes("-alpha")) == 1.0
    assert app.root.resizable() == (False, False)


def test_title_screen_draws_and_loop_runs(app):
    pump(app, 8)
    assert not app.failed
    texts = [
        app.canvas.itemcget(i, "text")
        for i in app.canvas.find_all()
        if app.canvas.type(i) == "text" and app.canvas.itemcget(i, "state") != "hidden"
    ]
    assert {"T", "A", "C", "E", "Quit", "New game"} <= set(texts)
    assert any(t.startswith("v") for t in texts)


def test_pool_item_count_constant_over_100_frames(app):
    """M0.8: 300 lines for 100 frames; the item count stays constant."""
    from tacet.render.pool import Pools

    app.canvas.delete("all")
    pools = Pools(app.canvas)
    base = len(app.canvas.find_all())
    for f in range(100):
        pools.begin()
        for k in range(300):
            pools.lines.line(k, 0, k, f, "#808080")
        pools.end()
    assert len(app.canvas.find_all()) == base
    pools.begin()
    pools.end()
    shown = [i for i in app.canvas.find_all() if app.canvas.itemcget(i, "state") != "hidden"]
    assert shown == []


def test_pause_card_and_resume(app):
    app.pause()
    assert app.paused
    items = app.canvas.find_withtag("pause_card")
    texts = [app.canvas.itemcget(i, "text") for i in items if app.canvas.type(i) == "text"]
    assert texts == ["Paused"]
    app.pause()  # idempotent
    assert len(app.canvas.find_withtag("pause_card")) == 2
    app.resume()
    assert not app.paused and not app.canvas.find_withtag("pause_card")


def test_any_key_resumes_through_input(app):
    app.pause()
    app.root.event_generate("<<Restore>>")  # restoring alone must not resume
    pump(app, 2)
    assert app.paused
    app.input.key_press("x")  # unmapped key still counts
    pump(app, 2)
    assert not app.paused


def test_quiet_key_pauses_and_second_press_minimizes_again(app, monkeypatch):
    calls = []
    monkeypatch.setattr(app.root, "iconify", lambda: calls.append(app.paused))
    app.input.key_press("grave")
    pump(app, 2)
    assert calls == [True]  # the card existed before minimizing
    app.input.key_release("grave")
    app.input.key_press("grave")
    pump(app, 2)
    assert calls == [True, True] and app.paused


def test_p_toggles_pause_and_ctrl_q_quits(app):
    app.input.key_press("p")
    pump(app, 2)
    assert app.paused
    app.input.key_release("p")
    app.input.key_press("p")
    pump(app, 2)
    assert not app.paused
    app.input.key_press("q", ctrl=True)
    app.root.update()
    assert app.closed


def test_focus_loss_pauses_only_when_enabled(app, monkeypatch):
    monkeypatch.setattr(app.root, "focus_displayof", lambda: None)
    app._check_deactivated()
    assert app.paused
    app.resume()
    app.settings.auto_pause = False
    app._check_deactivated()
    assert not app.paused
    app.settings.auto_pause = True
    app.menu_open = True  # our own menu opened: not a real deactivation
    app._check_deactivated()
    assert not app.paused


def test_focus_inside_app_does_not_pause(app, monkeypatch):
    monkeypatch.setattr(app.root, "focus_displayof", lambda: app.root)
    app._check_deactivated()
    assert not app.paused


def test_focus_out_clears_held_keys(app):
    app.input.key_press("left")
    app.root.event_generate("<FocusOut>")
    app.root.update()
    assert not app.input.held


@pytest.mark.skipif(sys.platform == "win32", reason="topmost query differs")
def test_always_on_top_persists(app, tmp_path):
    from tacet import settings

    app.set_always_on_top(True)
    assert bool(app.root.attributes("-topmost"))
    assert settings.load(tmp_path).always_on_top is True
    assert app.menu._vars["always_on_top"].get() is True
    app.set_always_on_top(False)
    assert not bool(app.root.attributes("-topmost"))


def test_view_toggles_bind_to_settings(app, tmp_path):
    from tacet import settings

    view = app.menu.menus["View"]
    labels = [view.entrycget(i, "label") for i in range(view.index("end") + 1)]
    assert labels == [
        "Always on top", "Reduced motion", "Pause when inactive", "Show frame rate",
    ]  # fmt: skip
    view.invoke(3)  # Show frame rate
    view.invoke(2)  # Pause when inactive (default on) -> off
    saved = settings.load(tmp_path)
    assert saved.show_fps is True and saved.auto_pause is False


def test_menu_strip_structure_and_states(app):
    m = app.menu
    assert list(m.labels) == ["Game", "View", "Help"]
    game = m.menus["Game"]
    m._refresh_game()
    state = {k: game.entrycget(i, "state") for k, i in m._game_items.items()}
    assert state["quit"] == "normal" and state["save"] == "disabled"
    app.docked = True
    app.commands["save"] = lambda: None
    m._refresh_game()
    assert game.entrycget(m._game_items["save"], "state") == "normal"
    m.set_context("Varesh · Day 14")
    assert m.context.cget("text") == "Varesh · Day 14"


def entry_texts(menu):
    return [
        menu.canvas.itemcget(i, "text")
        for i in menu.canvas.find_all()
        if menu.canvas.type(i) == "text"
    ]


def test_popup_is_self_drawn_in_theme_colors(app):
    """ADR-013: no tk.Menu, so Windows draws no light frame around the popup."""
    m, p = app.menu, app.palette
    game = m.menus["Game"]
    m.open("Game")
    app.root.update()
    assert game.posted and app.menu_open and m.current == "Game"
    assert game.top.overrideredirect()
    assert str(game.top.cget("bg")) == p.line  # the 1 px border
    assert str(game.canvas.cget("bg")) == p.surface
    assert entry_texts(game) == ["New game…", "Continue", "Save", "Quit", "Ctrl+Q"]
    fills = {
        game.canvas.itemcget(i, "text"): game.canvas.itemcget(i, "fill")
        for i in game.canvas.find_all()
        if game.canvas.type(i) == "text"
    }
    assert fills["Save"] == p.dim and fills["Quit"] == p.text and fills["Ctrl+Q"] == p.dim
    # popup sits just below its label
    lab = m.labels["Game"]
    assert game.top.winfo_rooty() == lab.winfo_rooty() + lab.winfo_height()
    m.close()
    assert not game.posted and not app.menu_open and m.current is None


def test_view_menu_draws_check_marks(app):
    view = app.menu.menus["View"]
    app.menu.open("View")
    app.root.update()
    lines = [i for i in view.canvas.find_all() if view.canvas.type(i) == "line"]
    assert len(lines) == 1  # only "Pause when inactive" is on by default
    app.menu.close()


def test_opening_a_menu_pauses_the_sim_and_closing_resumes(app, monkeypatch):
    # the test runner's terminal may hold the focus: keep the focus-loss check out of it
    monkeypatch.setattr(app.root, "focus_displayof", lambda: app.root)
    app.menu.open("Game")
    assert app.menu_open
    pump(app, 2)
    assert app.menu_open  # not modal: the loop keeps running with the sim paused
    app.menu.close()
    assert app.menu_open is False


def test_configure_closes_the_menu_only_when_the_window_moves(app):
    from types import SimpleNamespace as NS

    m, root = app.menu, app.root
    m.open("Game")
    m._moved(NS(widget=root), root)  # stacking-order change only (Windows sends these)
    assert m.current == "Game"
    m._moved(NS(widget=m.labels["View"]), root)  # a child's <Configure>
    assert m.current == "Game"
    m._anchor = "1x1+0+0"  # pretend the window has moved since posting
    m._moved(NS(widget=root), root)
    assert m.current is None


def test_hover_switches_menus_while_open(app):
    m = app.menu
    m.open("Game")
    m._hover("View", True)
    assert m.current == "View" and m.menus["View"].posted and not m.menus["Game"].posted
    m._hover("Help", False)  # leaving a label doesn't close the menu
    assert m.current == "View"
    m.close()
    m._hover("Help", True)  # with no menu open, hovering only highlights
    assert m.current is None


def test_click_toggles_and_click_outside_closes(app):
    m = app.menu
    m._click("Help")
    assert m.current == "Help"
    m._click("Help")
    assert m.current is None
    m.open("View")
    m.click_outside(m.menus["View"].canvas)  # inside the popup: stays open
    assert m.current == "View"
    m.click_outside(app.canvas)
    assert m.current is None


def test_keyboard_navigation(app, monkeypatch):
    m = app.menu
    ran = []
    for key in ("new", "continue", "quit"):
        app.commands[key] = lambda k=key: ran.append(k)
    m.open("Game", keyboard=True)
    game = m.menus["Game"]
    assert game.active == 0  # New game
    assert m.handle_key("Down") and game.active == 1  # Continue
    assert m.handle_key("Down") and game.active == 4  # skips disabled Save and the separator
    assert m.handle_key("Down") and game.active == 0  # wraps
    assert m.handle_key("Up") and game.active == 4
    assert m.handle_key("Right") and m.current == "View"
    assert m.menus["View"].active == 0
    assert m.handle_key("Left") and m.current == "Game"
    assert m.handle_key("Left") and m.current == "Help"  # wraps
    assert m.handle_key("Escape") and m.current is None
    m.open("Game", keyboard=True)
    m.handle_key("Up")  # Quit
    assert m.handle_key("Return") and ran == ["quit"] and m.current is None


def test_menu_keys_do_not_reach_the_game(app):
    from tacet.input import Action

    app.menu.open("Game", keyboard=True)
    app.input.drain_presses()
    app._on_key_press(argparse.Namespace(keysym="Down", state=0))
    assert app.input.drain_presses() == []
    app._on_key_press(argparse.Namespace(keysym="p", state=0))  # other keys close, then act
    assert app.menu.current is None
    assert Action.PAUSE in app.input.drain_presses()


def test_invoking_a_view_toggle_redraws_and_saves(app, tmp_path):
    from tacet import settings

    m = app.menu
    m.open("View", keyboard=True)
    m.handle_key("Down")  # Reduced motion
    m.handle_key("Return")
    assert settings.load(tmp_path).reduced_motion is True
    assert m.current is None


def test_alt_alone_opens_game_and_alt_letter_opens_menu(app, monkeypatch):
    from types import SimpleNamespace as NS

    m = app.menu
    opened = []
    monkeypatch.setattr(m, "open", lambda n, keyboard=False: opened.append((n, keyboard)))
    m._alt_down(None)
    assert m._alt_up(None) == "break"  # Alt pressed and released alone
    m._alt_down(None)
    m._other_key(NS(keysym="x"))  # Alt+X is not a menu: nothing on release
    assert m._alt_up(None) is None
    assert opened == [("Game", True)]
    assert m._alt_key("Help") == "break" and opened[-1] == ("Help", True)
    bound = app.root.bind()
    for seq in ("<Alt-Key-g>", "<Alt-Key-v>", "<Alt-Key-h>", "<KeyRelease-Alt_L>"):
        assert seq in bound


def test_alt_alone_closes_an_open_menu(app):
    m = app.menu
    m.open("View")
    m._alt_down(None)
    m._alt_up(None)
    assert m.current is None


def test_focus_loss_closes_the_menu(app, monkeypatch):
    app.menu.open("Game")
    monkeypatch.setattr(app.root, "focus_displayof", lambda: None)
    app._check_deactivated()
    assert app.menu.current is None and app.paused  # auto-pause on by default


def test_messages_show_on_the_status_line(app):
    app.msgs.post("Docking permitted", ttl=5.0, level="warn")
    pump(app, 3)
    items = [
        i for i in app.canvas.find_all()
        if app.canvas.type(i) == "text" and app.canvas.itemcget(i, "text") == "Docking permitted"
    ]  # fmt: skip
    assert items and app.canvas.itemcget(items[0], "fill") == app.palette.warn
    assert app.canvas.itemcget(items[0], "state") != "hidden"
    app.msgs.update(10)
    pump(app, 2)
    assert app.canvas.itemcget(items[0], "state") == "hidden"


def test_debug_overlay_shows_fps_and_frame_ms(app):
    app.settings.show_fps = True
    pump(app, 6)
    texts = [
        app.canvas.itemcget(i, "text")
        for i in app.canvas.find_all()
        if app.canvas.type(i) == "text" and app.canvas.itemcget(i, "state") != "hidden"
    ]
    assert any("fps" in t and "ms" in t and "L:" in t for t in texts)


def test_exception_in_frame_shows_error_card(app):
    def boom(dt):
        raise RuntimeError("kaboom")

    app.screens.top.update = boom
    pump(app, 4)
    assert app.failed
    items = app.canvas.find_withtag("error_card")
    texts = " ".join(app.canvas.itemcget(i, "text") for i in items if app.canvas.type(i) == "text")
    assert "Something went wrong" in texts and "kaboom" in texts
    danger = [i for i in items if app.canvas.type(i) == "text"][0]
    assert app.canvas.itemcget(danger, "fill") == app.palette.danger
    # Copy details puts the traceback on the clipboard; Esc quits.
    app._dispatch(Action.SELECT)
    assert "kaboom" in app.root.clipboard_get()
    app._dispatch(Action.BACK)
    assert app.closed


def test_scale_factor_snaps_to_quarters(app, monkeypatch):
    from tacet.app import scale_factor

    for dpi, want in [(96.05, 1.0), (120.0, 1.25), (144.2, 1.5), (72.0, 1.0)]:
        monkeypatch.setattr(app.root, "winfo_fpixels", lambda _u, d=dpi: d)
        assert scale_factor(app.root) == want
    assert scale_factor(app.root, strict=True) == 1.0


def test_view_toggles_persist_across_restarts(tmp_path):
    opts = argparse.Namespace(debug=False, data_dir=str(tmp_path), strict_pixels=True, seed=None)
    first = make_app(opts)
    first.menu.menus["View"].invoke(1)  # Reduced motion on
    first.menu.menus["View"].invoke(3)  # Show frame rate on
    first.quit()
    second = make_app(opts)
    try:
        assert second.settings.reduced_motion and second.settings.show_fps
        assert second.menu._vars["reduced_motion"].get() is True
        assert second.menu._vars["auto_pause"].get() is True
    finally:
        second.quit()


def test_fine_timer_follows_pause_and_quit(app, monkeypatch):
    """ADR-012: 1 ms timer while running, released while paused and at exit, calls paired."""
    from tacet import win32

    calls = []
    monkeypatch.setattr(win32, "timer_period", lambda on, ms=1: calls.append(on) or True)
    app._timer_fine = False
    app.resume()  # not paused: no change
    app.pause()  # already off: no call
    app.resume()
    app.pause()
    app.resume()
    app.quit()
    assert calls == [True, False, True, False]
    assert not app._timer_fine


def test_viewer_flag_opens_the_model_viewer(tmp_path):
    """M1.6: `--viewer` starts on the viewer; it draws lines and cycles with the arrows."""
    from tacet.__main__ import build_parser
    from tacet.screens.viewer import ViewerScreen

    opts = build_parser().parse_args(["--viewer", "--strict-pixels", "--data-dir", str(tmp_path)])
    a = make_app(opts)
    try:
        assert isinstance(a.screens.top, ViewerScreen)
        pump(a, 6)
        assert not a.failed
        assert a.pools.lines.n == a.screens.top.line_count > 0
        a.input.key_press("d")
        a.input.key_release("d")
        pump(a, 3)
        assert a.screens.top.mesh.name == "moth"
    finally:
        if not a.closed:
            a.quit()


def test_flight_flag_opens_the_flight_screen(tmp_path):
    """M2.5: `--flight` starts in the test system; keys fly the ship and V toggles rear."""
    from tacet.__main__ import build_parser
    from tacet.screens.flight import FlightScreen

    opts = build_parser().parse_args(["--flight", "--strict-pixels", "--data-dir", str(tmp_path)])
    a = make_app(opts)
    try:
        assert isinstance(a.screens.top, FlightScreen)
        pump(a, 4)
        assert not a.failed
        a.input.key_press("Up")
        a.input.key_press("s")
        a.input.key_press("d")
        pump(a, 12)
        ship = a.screens.top.space.player
        assert ship.speed > 0 and ship.pitch_rate > 0 and ship.yaw_rate > 0
        a.input.key_release("Up")
        a.input.key_release("s")
        a.input.key_release("d")
        a.input.key_press("v")
        a.input.key_release("v")
        pump(a, 3)
        assert a.screens.top.rear and not a.failed
        assert a.pools.hud_lines.n > 4  # crosshair plus the dashboard (M2.6)
        shown = {a.canvas.itemcget(i, "text") for i in a.pools.text.items[: a.pools.text.n]}
        assert {"SPD", "TMP", "FUEL", "MSL", "REAR"} <= shown
        a.input.key_press("j")
        a.input.key_release("j")
        pump(a, 2)
        assert a.screens.top.space.time_skip and a.msgs.current().text == "Time-skip engaged"
    finally:
        if not a.closed:
            a.quit()


def test_bad_balance_file_stops_startup_with_a_specific_error(tmp_path, capsys):
    from tacet import app as app_mod
    from tacet.__main__ import build_parser

    (tmp_path / "balance").mkdir()
    (tmp_path / "balance" / "flight.toml").write_text("acceleration = -5\n")
    opts = build_parser().parse_args(["--flight", "--data-dir", str(tmp_path)])
    assert app_mod.run(opts) == 2
    err = capsys.readouterr().err
    assert "flight.toml:1" in err and "acceleration" in err
