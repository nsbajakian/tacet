"""Screen protocol and the screen stack (ARCHITECTURE §2, §4)."""

from typing import Any, Protocol

from tacet.input import Action


class Screen(Protocol):
    paused_by_focus: bool  # True if this screen pauses on focus loss

    def enter(self, app: Any, **kw: Any) -> None: ...
    def exit(self) -> None: ...
    def on_action(self, a: Action) -> None: ...  # discrete presses
    def update(self, dt: float) -> None: ...  # fixed step, 1/30 s
    def draw(self) -> None: ...  # once per frame


class ScreenManager:
    """A stack. Overlays (pause, help) are pushed; everything else replaces the top."""

    def __init__(self, app: Any) -> None:
        self.app = app
        self._stack: list[Screen] = []

    @property
    def top(self) -> Screen:
        return self._stack[-1]

    def __len__(self) -> int:
        return len(self._stack)

    def __bool__(self) -> bool:
        return bool(self._stack)

    def push(self, screen: Screen, **kw: Any) -> None:
        screen.enter(self.app, **kw)
        self._stack.append(screen)

    def pop(self) -> Screen:
        screen = self._stack.pop()
        screen.exit()
        return screen

    def replace(self, screen: Screen, **kw: Any) -> None:
        if self._stack:
            self._stack.pop().exit()
        self.push(screen, **kw)

    def clear(self) -> None:
        while self._stack:
            self.pop()
