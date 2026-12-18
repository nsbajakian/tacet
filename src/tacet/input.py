"""Keyboard input: held set, press queue with repeat filter, action map (ARCHITECTURE §5)."""

from dataclasses import dataclass
from enum import Enum, auto


class Action(Enum):
    # Held (flight)
    PITCH_UP = auto()
    PITCH_DOWN = auto()
    ROLL_LEFT = auto()
    ROLL_RIGHT = auto()
    YAW_LEFT = auto()
    YAW_RIGHT = auto()
    THROTTLE_UP = auto()
    THROTTLE_DOWN = auto()
    FIRE = auto()
    # Discrete
    TARGET = auto()
    MISSILE = auto()
    ECM = auto()
    TIME_SKIP = auto()
    HYPERSPACE = auto()
    DOCKING_COMPUTER = auto()
    VIEW = auto()
    HELP = auto()
    CHART = auto()
    MARKET = auto()
    STATUS = auto()
    BACK = auto()
    PAUSE = auto()
    QUIET = auto()
    QUIT = auto()
    # Menu navigation (every screen)
    MENU_UP = auto()
    MENU_DOWN = auto()
    SELECT = auto()
    # Any other key; lets "any key" resume from the pause card
    OTHER = auto()


# Key names are lowercased Tk keysyms; "ctrl+" prefixes a Control chord.
# Plane-style pitch (UI_STYLE §7): S pulls the nose up, W pushes it down, unless
# `invert_pitch`. A/D yaw, Q/E roll, the arrow keys set the throttle.
DEFAULT_KEYS: dict[str, Action] = {
    "s": Action.PITCH_UP,
    "w": Action.PITCH_DOWN,
    "a": Action.YAW_LEFT,
    "d": Action.YAW_RIGHT,
    "q": Action.ROLL_LEFT,
    "e": Action.ROLL_RIGHT,
    "up": Action.THROTTLE_UP,
    "down": Action.THROTTLE_DOWN,
    "space": Action.FIRE,
    "t": Action.TARGET,
    "m": Action.MISSILE,
    "x": Action.ECM,
    "j": Action.TIME_SKIP,
    "h": Action.HYPERSPACE,
    "c": Action.DOCKING_COMPUTER,
    "v": Action.VIEW,
    "f1": Action.HELP,
    "f2": Action.CHART,
    "f3": Action.MARKET,
    "f4": Action.STATUS,
    "escape": Action.BACK,
    "p": Action.PAUSE,
    "grave": Action.QUIET,
    "pause": Action.QUIET,
    "ctrl+q": Action.QUIT,
}

# Also queued for every press, so lists work with the arrow keys used in flight.
NAV_KEYS: dict[str, Action] = {
    "up": Action.MENU_UP,
    "down": Action.MENU_DOWN,
    "return": Action.SELECT,
    "kp_enter": Action.SELECT,
}

MODIFIER_KEYS = frozenset(
    {
        "shift_l", "shift_r", "control_l", "control_r", "alt_l", "alt_r", "meta_l", "meta_r",
        "caps_lock", "num_lock", "super_l", "super_r", "iso_level3_shift",
    }
)  # fmt: skip


@dataclass(frozen=True)
class Controls:
    pitch: int = 0  # +1 nose up
    roll: int = 0  # +1 clockwise (right wing down)
    yaw: int = 0  # +1 nose right
    throttle: int = 0
    fire: bool = False


def build_key_map(
    overrides: dict[str, str] | None = None, invert_pitch: bool = False
) -> dict[str, Action]:
    """Default map plus `settings.keys` overrides (`{"fire": "x"}` rebinds Fire to X)."""
    keys = dict(DEFAULT_KEYS)
    if invert_pitch:
        for k, a in list(keys.items()):
            if a is Action.PITCH_UP:
                keys[k] = Action.PITCH_DOWN
            elif a is Action.PITCH_DOWN:
                keys[k] = Action.PITCH_UP
    for name, key in (overrides or {}).items():
        try:
            action = Action[name.upper()]
        except KeyError:
            continue
        if not key or action in (Action.OTHER, Action.MENU_UP, Action.MENU_DOWN, Action.SELECT):
            continue
        for k in [k for k, a in keys.items() if a is action]:
            del keys[k]
        keys[key.lower()] = action
    return keys


class Input:
    def __init__(self, keys: dict[str, Action] | None = None) -> None:
        self.keys = dict(DEFAULT_KEYS) if keys is None else keys
        self.held: set[str] = set()
        self._presses: list[Action] = []

    def key_press(self, keysym: str, ctrl: bool = False) -> None:
        key = keysym.lower()
        if key in MODIFIER_KEYS:
            return
        if ctrl:  # chords are never "held"
            action = self.keys.get(f"ctrl+{key}")
            if action:
                self._presses.append(action)
            return
        if key in self.held:  # auto-repeat: Windows sends presses without releases
            return
        self.held.add(key)
        self._presses.append(self.keys.get(key, Action.OTHER))
        if key in NAV_KEYS:
            self._presses.append(NAV_KEYS[key])

    def key_release(self, keysym: str) -> None:
        self.held.discard(keysym.lower())

    def clear(self) -> None:
        """Focus loss: forget held keys so none stay stuck."""
        self.held.clear()

    def drain_presses(self) -> list[Action]:
        out, self._presses = self._presses, []
        return out

    def is_held(self, action: Action) -> bool:
        return any(self.keys.get(k) is action for k in self.held)

    def controls(self) -> Controls:
        h = self.is_held
        return Controls(
            pitch=int(h(Action.PITCH_UP)) - int(h(Action.PITCH_DOWN)),
            roll=int(h(Action.ROLL_RIGHT)) - int(h(Action.ROLL_LEFT)),
            yaw=int(h(Action.YAW_RIGHT)) - int(h(Action.YAW_LEFT)),
            throttle=int(h(Action.THROTTLE_UP)) - int(h(Action.THROTTLE_DOWN)),
            fire=h(Action.FIRE),
        )
