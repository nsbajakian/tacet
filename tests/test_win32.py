import sys

import pytest

from tacet import win32
from tacet.theme import PALETTE

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="off-Windows no-op contract")


def test_every_helper_is_a_noop_off_windows():
    assert win32.enable_dpi_awareness() is False
    assert win32.frame_hwnd(object()) is False
    assert win32.apply_dark_frame(1, PALETTE) is False
    assert win32.enable_dark_menus() is False
    assert win32.outer_size(1) is False
    assert win32.fit_outer_size(object(), 1, 400, 400) is False
    assert win32.refresh_frame(1) is False
    assert win32.timer_period(True) is False
    assert win32.timer_period(False) is False


def test_helpers_survive_bad_arguments():
    assert win32.apply_dark_frame(0, PALETTE) is False
    assert win32.fit_outer_size(None, 0, 0, 0) is False
