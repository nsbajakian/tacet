import pytest

from tacet.layout import Layout, compute_layout


def test_reference_layout_at_s1():
    lay = compute_layout(400, 368, 1.0)
    assert lay.menu.h == 20 and lay.viewport.h == 236
    assert lay.dashboard.h == 96 and lay.dashboard.y0 == 236
    assert lay.status.h == 16 and lay.status.y1 == lay.canvas.y1 == 348


def test_spare_height_goes_to_viewport():
    base = compute_layout(398, 368, 1.0)
    short = compute_layout(398, 360, 1.0)
    assert short.viewport.h == base.viewport.h - 8
    assert short.dashboard.h == base.dashboard.h and short.status.h == base.status.h


@pytest.mark.parametrize("s", [1.0, 1.25, 1.5, 2.0])
def test_regions_tile_the_client_area(s):
    lay: Layout = compute_layout(round(400 * s), round(368 * s), s)
    assert lay.menu.h + lay.canvas.h == lay.height
    assert lay.viewport.y1 == lay.dashboard.y0
    assert lay.dashboard.y1 == lay.status.y0
    assert lay.status.y1 == lay.canvas.y1
    assert lay.dashboard.h == round(96 * s)


def test_tiny_client_never_negative():
    assert compute_layout(100, 50, 1.0).viewport.h == 0
