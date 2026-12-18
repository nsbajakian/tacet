"""Original wireframe models (RENDERING §6, ADR-007).

Every shape here is our own design: small, closed and convex. Body space is `x` right,
`y` up, `z` forward (the nose points to `+z`). Face loops wind counter-clockwise seen
from outside.
"""

import math

from tacet.render.math3d import Vec3
from tacet.render.mesh import Mesh

# Player ship (viewer and attract mode only): flat arrowhead with a raised spine.
KESTREL = Mesh.build(
    "kestrel",
    verts=[
        (0, -4, 22),  # 0 nose
        (18, -4, -16),  # 1 right wing tip
        (8, -4, -22),  # 2 right tail
        (-8, -4, -22),  # 3 left tail
        (-18, -4, -16),  # 4 left wing tip
        (0, 4, -22),  # 5 spine top, rear
        (0, 0, 8),  # 6 spine front
        (7, 0, -22),  # 7 right shoulder
        (-7, 0, -22),  # 8 left shoulder
    ],
    faces=[
        (2, 1, 0, 4, 3),
        (6, 0, 1),
        (4, 0, 6),
        (7, 1, 2),
        (6, 1, 5),
        (5, 1, 7),
        (5, 7, 2, 3, 8),
        (8, 3, 4),
        (5, 4, 6),
        (8, 4, 5),
    ],
)

# Light pirate: short hexagonal wedge with swept tips, thicker at the back.
MOTH = Mesh.build(
    "moth",
    verts=[
        (-5, -3, 11),
        (5, -3, 11),
        (13, -3, -7),
        (9, -3, -11),
        (-9, -3, -11),
        (-13, -3, -7),
        (-5, 3, -11),
        (5, 3, -11),
        (-3, 3, -1),
        (3, 3, -1),
    ],
    faces=[
        (3, 2, 1, 0, 5, 4),
        (9, 8, 0, 1),
        (5, 0, 8),
        (9, 1, 2),
        (7, 2, 3),
        (9, 2, 7),
        (6, 7, 3, 4),
        (6, 4, 5),
        (6, 5, 8),
        (7, 6, 8, 9),
    ],
)

# Heavy pirate: long box hull with a narrower nose set low.
HOUND = Mesh.build(
    "hound",
    verts=[
        (-15, -6, -24),
        (15, -6, -24),
        (15, 6, -24),
        (-15, 6, -24),
        (-15, -6, 12),
        (15, -6, 12),
        (15, 6, 12),
        (-15, 6, 12),
        (-7, -4, 24),
        (7, -4, 24),
        (7, 2, 24),
        (-7, 2, 24),
    ],
    faces=[
        (1, 0, 3, 2),
        (4, 0, 1, 5),
        (3, 0, 4, 7),
        (6, 5, 1, 2),
        (6, 2, 3, 7),
        (9, 8, 4, 5),
        (7, 4, 8, 11),
        (10, 9, 5, 6),
        (11, 10, 6, 7),
        (11, 8, 9, 10),
    ],
)

# Trader: blunt rectangular freighter; the bow tapers in width and drops its deck.
BARGE = Mesh.build(
    "barge",
    verts=[
        (-20, -10, -30),
        (20, -10, -30),
        (20, 10, -30),
        (-20, 10, -30),
        (-20, -10, 14),
        (20, -10, 14),
        (20, 10, 14),
        (-20, 10, 14),
        (-11, -10, 30),
        (11, -10, 30),
        (11, 4, 30),
        (-11, 4, 30),
    ],
    faces=[
        (1, 0, 3, 2),
        (9, 8, 4, 0, 1, 5),  # flat keel, hull and bow in one plane
        (3, 0, 4, 7),
        (5, 1, 2, 6),
        (6, 2, 3, 7),
        (7, 4, 8, 11),
        (10, 9, 5, 6),
        (11, 10, 6, 7),
        (10, 11, 8, 9),
    ],
)

# Police: narrow dart with a diamond cross-section; the tail diamond is the mid one
# scaled by 1/2, so the side panels are planar.
WARDEN = Mesh.build(
    "warden",
    verts=[
        (0, 0, 20),
        (11, 0, -6),
        (0, 5, -6),
        (-11, 0, -6),
        (0, -5, -6),
        (5.5, 0, -20),
        (0, 2.5, -20),
        (-5.5, 0, -20),
        (0, -2.5, -20),
    ],
    faces=[
        (2, 0, 1),
        (1, 0, 4),
        (3, 0, 2),
        (4, 0, 3),
        (2, 1, 5, 6),
        (8, 5, 1, 4),
        (3, 2, 6, 7),
        (4, 3, 7, 8),
        (6, 5, 8, 7),
    ],
)

# Bounty hunter: wide box tail with a pyramid nose that dips below the centreline.
HARRIER = Mesh.build(
    "harrier",
    verts=[
        (-14, -5, -18),
        (14, -5, -18),
        (14, 5, -18),
        (-14, 5, -18),
        (-14, -5, 0),
        (14, -5, 0),
        (14, 5, 0),
        (-14, 5, 0),
        (0, -1, 18),
    ],
    faces=[
        (1, 0, 3, 2),
        (5, 4, 0, 1),
        (3, 0, 4, 7),
        (5, 1, 2, 6),
        (7, 6, 2, 3),
        (8, 4, 5),
        (7, 4, 8),
        (8, 5, 6),
        (8, 6, 7),
    ],
)

# Station: an 8-sided drum, 320 across the flats and 200 long, flats up and down.
DRUM_HALF_W = 160.0
DRUM_HALF_L = 100.0
_R = DRUM_HALF_W / math.cos(math.pi / 8)  # circumradius for 320 across the flats
_RING = [
    (_R * math.cos(math.pi / 8 + k * math.pi / 4), _R * math.sin(math.pi / 8 + k * math.pi / 4))
    for k in range(8)
]
DRUM = Mesh.build(
    "drum",
    verts=[(x, y, z) for z in (-DRUM_HALF_L, DRUM_HALF_L) for x, y in _RING],
    faces=[
        (3, 2, 1, 0, 7, 6, 5, 4),  # −fwd cap
        (8, 0, 1, 9),
        (7, 0, 8, 15),
        (10, 9, 1, 2),
        (10, 2, 3, 11),
        (12, 11, 3, 4),
        (12, 4, 5, 13),
        (14, 13, 5, 6),
        (14, 6, 7, 15),
        (13, 14, 15, 8, 9, 10, 11, 12),  # +fwd cap: the slot side
    ],
)
DRUM_SLOT_FACE = 9  # draw the slot only while this face is front-facing
SLOT_HALF_W = 40.0
SLOT_HALF_H = 12.0
SLOT_INSET = 2.0
# The slot decal: a closed loop of 4 corners (4 lines), inset 2 units behind the cap.
DRUM_SLOT: tuple[Vec3, ...] = tuple(
    Vec3(x, y, DRUM_HALF_L - SLOT_INSET)
    for x, y in (
        (-SLOT_HALF_W, -SLOT_HALF_H),
        (SLOT_HALF_W, -SLOT_HALF_H),
        (SLOT_HALF_W, SLOT_HALF_H),
        (-SLOT_HALF_W, SLOT_HALF_H),
    )
)

# Missile: square prism with a pointed nose.
MISSILE = Mesh.build(
    "missile",
    verts=[
        (-1.5, -1.5, -5),
        (1.5, -1.5, -5),
        (1.5, 1.5, -5),
        (-1.5, 1.5, -5),
        (-1.5, -1.5, 2),
        (1.5, -1.5, 2),
        (1.5, 1.5, 2),
        (-1.5, 1.5, 2),
        (0, 0, 5),
    ],
    faces=[
        (1, 0, 3, 2),
        (4, 0, 1, 5),
        (3, 0, 4, 7),
        (5, 1, 2, 6),
        (6, 2, 3, 7),
        (8, 4, 5),
        (7, 4, 8),
        (8, 5, 6),
        (8, 6, 7),
    ],
)

# Cargo canister: a cube (RENDERING §6 example).
CANISTER = Mesh.build(
    "canister",
    verts=[
        (-2, -2, -2),
        (2, -2, -2),
        (2, 2, -2),
        (-2, 2, -2),
        (-2, -2, 2),
        (2, -2, 2),
        (2, 2, 2),
        (-2, 2, 2),
    ],
    faces=[(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (0, 4, 7, 3)],
)

# Viewer order: ships, then the station, then small objects.
MODELS: tuple[Mesh, ...] = (
    KESTREL,
    MOTH,
    HOUND,
    BARGE,
    WARDEN,
    HARRIER,
    DRUM,
    MISSILE,
    CANISTER,
)
BY_NAME: dict[str, Mesh] = {m.name: m for m in MODELS}

# Decals drawn on top of a mesh: (face index that must face the camera, closed loop).
DECALS: dict[str, tuple[tuple[int, tuple[Vec3, ...]], ...]] = {
    "drum": ((DRUM_SLOT_FACE, DRUM_SLOT),),
}
