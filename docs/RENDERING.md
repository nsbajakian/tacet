# Rendering

## 1. Conventions

- **Units:** 1 unit ≈ 1 m. Ships are 20–60 units across; the station is about 320.
- **Body axes:** `Mat3` rows `right`, `up`, `fwd`, unit vectors in world space. A ship
  moves along `fwd`.
- **Camera space:** `x` right, `y` up, `z` forward (into the screen). A point is
  visible when `z > NEAR`.
- **Rotations** (tests pin the signs):
  - pitch `a > 0` (nose up): `fwd' = fwd·cos a + up·sin a`; `up' = up·cos a − fwd·sin a`
  - roll `a > 0` (clockwise, right wing down): `right' = right·cos a − up·sin a`;
    `up' = up·cos a + right·sin a`
  - yaw `a > 0` (nose right): `fwd' = fwd·cos a + right·sin a`; `right' = right·cos a − fwd·sin a`
  - Re-orthonormalize every 30 ticks with Gram–Schmidt (`fwd`, then `up`, then
    `right = up × fwd`).

## 2. Projection

Viewport `W × H` pixels (nominal 400 × 236 at S = 1) with its origin at the top left of
the canvas.

```
HFOV = 70°
F    = (W / 2) / tan(HFOV / 2)       # ≈ 285.6 at W = 400
sx   = W/2 + F · x / z
sy   = H/2 − F · y / z
NEAR = 2.0
```

The vertical FOV follows from `H` (≈ 45° at H = 236). In rear view the camera basis is
`(−right, up, −fwd)`.

## 3. Model → camera transform

For a camera `C` (pos `c`, ori `Mc`) and an entity `E` (pos `e`, ori `Me`), compute per
entity per frame:

```
t  = Mc.to_local(e − c)                              # entity origin in camera space
K  = 3×3 with K[i][j] = Mc_axis_i · Me_axis_j       # 9 dot products
v_cam = t + K · v_model                              # per vertex: 9 mul + 9 add
n_cam = K · n_model                                  # per face normal
```

**Culling before any vertex work:**

- `t.z + radius < NEAR`: behind the camera, skip.
- `|t.x| − radius > t.z · W/(2F)` or the same test for `y`: outside the view frustum, skip.
- `t.z > DRAW_FAR` (30,000): skip. It still shows on the radar if within range.
- Projected radius `F · radius / t.z < 1.5` px: draw a 2 px dot (LOD) instead of the mesh.

## 4. Hidden lines (ADR-008)

A face is front-facing when `dot(n_cam, p0_cam) < 0`, where `p0` is any vertex on the
face. An edge is drawn if either of its two faces is front-facing. Meshes are convex and
closed, so this is exact.

## 5. Clipping

1. **Near plane (3D):** for edge `(a, b)` in camera space, drop it if both endpoints have
   `z < NEAR`. If only one does, move that endpoint to `a + (b − a) · (NEAR − a.z)/(b.z − a.z)`.
2. **Project** both endpoints.
3. **Viewport (2D):** Liang–Barsky against `[0, W] × [0, H]`, then drop the segment if
   it's fully outside. Tk accepts off-canvas coordinates, but clipping stops huge values
   near the near plane and keeps lines out of the dashboard region.

Unit tests cover lines that cross the near plane, are fully behind it, are fully inside,
cross corners, and are degenerate (zero length).

## 6. Mesh format (`render/mesh.py`)

```python
@dataclass(frozen=True)
class Mesh:
    name: str
    verts: tuple[Vec3, ...]
    faces: tuple[tuple[int, ...], ...]  # vertex loops; (v1−v0)×(v2−v0) points outward
    # derived at construction:
    normals: tuple[Vec3, ...]  # outward unit normals
    edges: tuple[tuple[int, int, int, int], ...]  # (v0, v1, face_a, face_b)
    radius: float  # bounding sphere about the origin
```

The constructor validates the mesh, and the tests run the same checks:

- every edge is shared by exactly 2 faces (closed manifold);
- every face is planar (all vertices within 0.01 of the face plane);
- normals point outward (`dot(n, face_centroid − mesh_centroid) > 0`);
- the mesh is convex (every vertex lies on or behind every face plane, within ε).

### Original models (`render/models.py`)

All shapes are original designs, kept small: 6–16 vertices and ≤ 40 edges each.

| Mesh | Shape idea | Approx. size (w × h × l) |
|---|---|---|
| `kestrel` (player; seen only in the viewer and attract mode) | flat arrowhead with a raised spine | 36 × 8 × 44 |
| `moth` (light pirate) | short hexagonal wedge with swept tips | 26 × 6 × 22 |
| `hound` (heavy pirate) | long box hull with angled nose | 30 × 12 × 48 |
| `barge` (trader) | blunt rectangular freighter with tapered bow | 40 × 20 × 60 |
| `warden` (police) | narrow diamond-section dart | 22 × 10 × 40 |
| `harrier` (bounty hunter) | tetrahedral nose plus box tail | 28 × 10 × 36 |
| `drum` (station) | 8-sided prism (drum), slot on the +fwd cap | 320 × 320 × 200 |
| `missile` | 4-sided prism with a pointed nose | 3 × 3 × 10 |
| `canister` | cube | 4 × 4 × 4 |

Example: the `canister` mesh fixes the format.

```python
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
```

The station slot is not part of the convex hull. It's an extra decal rectangle (4 lines)
drawn on the +fwd cap when that cap is front-facing, inset 2 units so it reads as an
opening.

## 7. Canvas item pools (`render/pool.py`)

Creating and deleting Canvas items every frame is slow and fragments item ids. Pools
create items once and reuse them:

```python
class LinePool:
    def __init__(self, canvas, size=320): ...  # create_line(0,0,0,0, state="hidden")
    def begin(self) -> None:
        self.n = 0

    def line(self, x0, y0, x1, y1, color, width=1) -> None:
        item = self.items[self.n]  # grows by 64 if exhausted
        canvas.coords(item, x0, y0, x1, y1)
        if self.style[self.n] != (color, width):  # only call itemconfigure on change
            canvas.itemconfigure(item, fill=color, width=width)
        if self.hidden[self.n]:
            canvas.itemconfigure(item, state="normal")
        self.n += 1

    def end(self) -> None: ...  # hide items n..last_n
```

`OvalPool` (planet, sun, radar ring, markers) and `TextPool` (HUD readouts, screens) work
the same way. Text items also cache their last string, so unchanged text isn't redrawn.
Polylines (planet equator, radar circle) are separate pooled line items with many points
(`coords(item, *flat_points)`).

**Draw order:** the pools are created in z-order: background lines (stars), then ovals
(planet, sun), then mesh lines, then HUD lines, then HUD text. Pool items never need
raising.

**Budget:** ≤ 300 lines per frame in combat scenes. `--debug` shows `L:nnn` next to the FPS.

## 8. Scenery (`render/scenery.py`)

- **Stars:** 48 points in a camera-space box (|x|,|y| ≤ 1000, z 50–2000). Each tick they
  move by `−speed·dt` along `z` and by the inverse of the frame's pitch and roll, then
  wrap around. Each is drawn as a line from its previous to current projected position,
  1–6 px long, in `dim`. With reduced motion they're 1 px dots that don't streak. During
  time-skip, streaks are capped at 6 px.
- **Planet:** circle centered on the projected sphere center, with radius `F·R/√(d² − R²)`, where `d` is the distance to the center (falls back
  to `F·R/z` when far away). Outline in `wire`. Adds an equator ring:
  a 24-point polyline of the planet's equatorial circle, near-plane clipped and drawn in
  `dim`. Points on the far side of the planet (farther from the camera than its
  center) are skipped, so the ring reads as a front arc.
- **Sun:** circle outline in `warn`, with 3 horizontal chords inside in `dim`. No fill.
- **Laser beam:** two lines from the viewport's bottom left and bottom right to the
  center, for 0.06 s, in `wire`. When firing at a target that's hit, the endpoint moves
  to the target's projected center.
- **Debris:** when a ship is destroyed, each visible edge becomes a free segment with a
  random velocity (20–60 u/s) and spin. They fade from `wire` → `dim` → hidden over
  1.5 s, capped at 40 segments.
- **Launch/jump effects:** 6 expanding concentric rectangles (launch) or circles (jump)
  in `dim` over 1 s. Skipped with reduced motion; a 0.5 s blank screen replaces them.

## 9. Radar (dashboard)

An original top-down design (UI_STYLE §4). The radar is a circle of radius `Rr` (42 px
at S = 1) centered in the dashboard. It shows contacts within `RADAR_RANGE = 8000`.

```
l  = Mp.to_local(e − p)                   # player-relative position
d  = |l|;  k = Rr / RADAR_RANGE
mx = cx + l.x · k
my = cy − l.z · k                          # ahead = up on the radar
```

- Marker: a 3×3 px square, color by role (see UI_STYLE §2). Filled if the contact is
  above the player (`l.y ≥ 0`), hollow if below.
- Altitude stalk: a vertical line from the marker of length `clamp(l.y · k, −10, 10)` px.
- Contacts beyond range are clamped to the ring as 1 px dots (`dim`).
- The station gets an `S` glyph instead of a square.

**Compass** (circle of radius 10 px, right side): a dot shows the direction to the station, or to
the planet when the station is beyond `RADAR_RANGE`. Its position is `(l.x, l.y)` normalized
times the radius. Filled when the target is ahead (`l.z > 0`), hollow when behind.
