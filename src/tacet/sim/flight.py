"""Flight model (GAME_DESIGN §4): arcade, velocity is always `fwd × speed`.

Turn rates ramp toward their target instead of jumping; speed changes at the
class-independent acceleration and braking. NPCs use the same step with their own limits.
"""

from tacet.balance.schema.flight import FlightBalance
from tacet.sim.entity import Entity, Role


def approach(value: float, target: float, step: float) -> float:
    """Move `value` toward `target` by at most `step`, without overshooting."""
    if value < target:
        return min(value + step, target)
    return max(value - step, target)


def ramp_rate(rate: float, direction: float, limit: float, fb: FlightBalance, dt: float) -> float:
    """One tick of a turn rate: ramp toward `direction × limit` while held, else decay to 0.

    Reaching the limit from rest takes `ramp_up` seconds; decaying from it, `ramp_down`.
    """
    if direction:
        target = max(-limit, min(limit, direction * limit))
        return approach(rate, target, limit / fb.ramp_up * dt)
    return approach(rate, 0.0, limit / fb.ramp_down * dt)


def step_flight(
    e: Entity,
    fb: FlightBalance,
    dt: float,
    pitch: float = 0.0,
    roll: float = 0.0,
    throttle: float = 0.0,
    yaw: float = 0.0,
    travel_speed: float | None = None,
) -> None:
    """Advance `e` by `dt`. Inputs are in [-1, 1]: pitch +1 nose up, roll +1 clockwise,
    throttle +1 accelerate and -1 brake, yaw +1 nose right. Yaw ramps like the other
    rates; NPCs are capped at `npc_yaw_max` (small aiming corrections).
    `travel_speed` replaces `e.speed` for the move only (the time-skip drive); the
    throttle still sets `e.speed`, which applies again once the drive drops out."""
    cls = e.cls
    e.pitch_rate = ramp_rate(e.pitch_rate, pitch, cls.max_pitch, fb, dt)
    e.roll_rate = ramp_rate(e.roll_rate, roll, cls.max_roll, fb, dt)
    e.ori.pitch(e.pitch_rate * dt)
    e.ori.roll(e.roll_rate * dt)
    yaw_max = cls.max_yaw if e.role is Role.PLAYER else min(cls.max_yaw, fb.npc_yaw_max)
    e.yaw_rate = ramp_rate(e.yaw_rate, yaw, yaw_max, fb, dt)
    if e.yaw_rate:
        e.ori.yaw(e.yaw_rate * dt)

    if throttle:
        rate = fb.acceleration if throttle > 0 else fb.braking
        e.speed = e.speed + throttle * rate * dt
    e.speed = max(0.0, min(cls.max_speed, e.speed))  # also follows a lowered limit

    v = e.speed if travel_speed is None else travel_speed
    e.pos = e.pos + e.ori.fwd * (v * dt)

    e.ticks += 1
    if e.ticks % fb.orthonormalize_every == 0:
        e.ori.orthonormalize()
