"""Layout regions from the client size (UI_STYLE §4). Pure arithmetic, no Tk."""

from dataclasses import dataclass
from typing import NamedTuple

# Reference geometry at S = 1.
MENU_H = 20
DASHBOARD_H = 96
STATUS_H = 16
CLIENT_W = 400
CLIENT_H = 368  # menu strip + viewport + dashboard + status line


class Rect(NamedTuple):
    x0: int
    y0: int
    x1: int
    y1: int

    @property
    def w(self) -> int:
        return self.x1 - self.x0

    @property
    def h(self) -> int:
        return self.y1 - self.y0

    @property
    def center(self) -> tuple[float, float]:
        return (self.x0 + self.x1) / 2, (self.y0 + self.y1) / 2


@dataclass(frozen=True)
class Layout:
    """Regions in canvas coordinates, except `menu` which is in window coordinates."""

    width: int
    height: int  # whole client height, menu strip included
    menu: Rect
    canvas: Rect  # everything below the menu strip
    viewport: Rect
    dashboard: Rect
    status: Rect


def scaled(v: float, s: float) -> int:
    return round(v * s)


def compute_layout(width: int, height: int, s: float) -> Layout:
    """Fixed-height strips scale with `s`; the viewport takes all remaining height."""
    menu_h, dash_h, status_h = scaled(MENU_H, s), scaled(DASHBOARD_H, s), scaled(STATUS_H, s)
    canvas_h = height - menu_h
    view_h = max(0, canvas_h - dash_h - status_h)
    return Layout(
        width=width,
        height=height,
        menu=Rect(0, 0, width, menu_h),
        canvas=Rect(0, 0, width, canvas_h),
        viewport=Rect(0, 0, width, view_h),
        dashboard=Rect(0, view_h, width, view_h + dash_h),
        status=Rect(0, view_h + dash_h, width, view_h + dash_h + status_h),
    )
