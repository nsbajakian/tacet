"""Tk smoke tests for the window, pause card and quiet features (need a display)."""

import argparse
import sys

import pytest

pytestmark = pytest.mark.tk


@pytest.fixture
def app(tmp_path):
    from tacet.app import App

    opts = argparse.Namespace(debug=False, data_dir=str(tmp_path), strict_pixels=True, seed=None)
    a = App(opts)
    yield a
    a.root.destroy()


def test_window_and_layout(app):
    app.root.update()
    lay = app.layout
    assert app.S == 1.0
    assert (lay.width, lay.height) == (400, 368)
    assert lay.viewport.h == 236 and lay.dashboard.h == 96 and lay.status.h == 16
    assert app.canvas.winfo_height() == lay.canvas.h
    assert float(app.root.attributes("-alpha")) == 1.0
    assert app.root.resizable() == (False, False)


def test_pause_card_and_resume(app):
    app.pause()
    assert app.paused
    items = app.canvas.find_withtag("pause_card")
    assert len(items) == 2
    texts = [app.canvas.itemcget(i, "text") for i in items if app.canvas.type(i) == "text"]
    assert texts == ["Paused"]
    app.pause()  # idempotent
    assert len(app.canvas.find_withtag("pause_card")) == 2
    app.resume()
    assert not app.paused and not app.canvas.find_withtag("pause_card")


def test_any_key_resumes_but_restore_does_not(app):
    app.pause()
    app.root.event_generate("<<Restore>>")  # restoring alone must not resume
    app.root.update()
    assert app.paused
    app._on_key(None)
    assert not app.paused


def test_quiet_pauses_then_iconifies(app, monkeypatch):
    calls = []
    monkeypatch.setattr(app.root, "iconify", lambda: calls.append(app.paused))
    app.quiet()
    assert calls == [True]  # the card existed before minimizing
    assert app.canvas.find_withtag("pause_card")


def test_focus_loss_pauses_only_when_enabled(app, monkeypatch):
    monkeypatch.setattr(app.root, "focus_displayof", lambda: None)
    app._check_deactivated()
    assert app.paused
    app.resume()
    app.settings.auto_pause = False
    app._check_deactivated()
    assert not app.paused
    app.settings.auto_pause = True
    app.pauses_on_focus_loss = lambda: False
    app._check_deactivated()
    assert not app.paused


def test_focus_inside_app_does_not_pause(app, monkeypatch):
    monkeypatch.setattr(app.root, "focus_displayof", lambda: app.root)
    app._check_deactivated()
    assert not app.paused


@pytest.mark.skipif(sys.platform == "win32", reason="topmost query differs")
def test_always_on_top_persists(app, tmp_path):
    from tacet import settings

    app.set_always_on_top(True)
    assert bool(app.root.attributes("-topmost"))
    assert settings.load(tmp_path).always_on_top is True
    app.set_always_on_top(False)
    assert not bool(app.root.attributes("-topmost"))


def test_scale_factor_snaps_to_quarters(app, monkeypatch):
    from tacet.app import scale_factor

    for dpi, want in [(96.05, 1.0), (120.0, 1.25), (144.2, 1.5), (72.0, 1.0)]:
        monkeypatch.setattr(app.root, "winfo_fpixels", lambda _u, d=dpi: d)
        assert scale_factor(app.root) == want
    assert scale_factor(app.root, strict=True) == 1.0
