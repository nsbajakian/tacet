"""M1.4: every original model is a valid mesh of the size RENDERING §6 gives."""

import pytest

from tacet.render import models
from tacet.render.math3d import Vec3
from tacet.render.mesh import validate

# (w, h, l) from the RENDERING §6 table.
SIZES = {
    "kestrel": (36, 8, 44),
    "moth": (26, 6, 22),
    "hound": (30, 12, 48),
    "barge": (40, 20, 60),
    "warden": (22, 10, 40),
    "harrier": (28, 10, 36),
    "drum": (320, 320, 200),
    "missile": (3, 3, 10),
    "canister": (4, 4, 4),
}

ALL = pytest.mark.parametrize("mesh", models.MODELS, ids=lambda m: m.name)


def test_all_models_listed():
    assert [m.name for m in models.MODELS] == list(SIZES)
    assert set(models.BY_NAME) == set(SIZES)


@ALL
def test_validates(mesh):
    validate(mesh)


@ALL
def test_small(mesh):
    assert 6 <= len(mesh.verts) <= 16
    assert len(mesh.edges) <= 40
    assert len(mesh.verts) - len(mesh.edges) + len(mesh.faces) == 2  # Euler


@ALL
def test_size_matches_table(mesh):
    pts = [tuple(v) for v in mesh.verts]
    for axis, w in enumerate(SIZES[mesh.name]):
        got = max(p[axis] for p in pts) - min(p[axis] for p in pts)
        assert got == pytest.approx(w, rel=0.02), (mesh.name, axis)


@ALL
def test_centred_on_origin(mesh):
    """Bounding sphere is about the origin, so keep the origin near the middle."""
    lo = [min(tuple(v)[a] for v in mesh.verts) for a in range(3)]
    hi = [max(tuple(v)[a] for v in mesh.verts) for a in range(3)]
    for a in range(3):
        assert abs(lo[a] + hi[a]) <= 0.25 * (hi[a] - lo[a]), (mesh.name, a)


@ALL
def test_nose_points_forward(mesh):
    assert max(v.z for v in mesh.verts) >= -min(v.z for v in mesh.verts)


def test_drum_slot_decal():
    drum = models.DRUM
    cap = drum.normals[models.DRUM_SLOT_FACE]
    assert cap.is_close(Vec3(0, 0, 1), 1e-9)
    slot = models.DRUM_SLOT
    assert len(slot) == 4
    cap_z = drum.verts[drum.faces[models.DRUM_SLOT_FACE][0]].z
    for p in slot:
        assert p.z == pytest.approx(cap_z - models.SLOT_INSET)
        # inside the cap (the inscribed circle of the octagon)
        assert abs(p.x) < models.DRUM_HALF_W and abs(p.y) < models.DRUM_HALF_W
    assert models.DECALS["drum"] == ((models.DRUM_SLOT_FACE, slot),)


def test_canister_matches_spec_example():
    c = models.CANISTER
    assert len(c.verts) == 8 and len(c.edges) == 12
    assert c.faces[0] == (0, 3, 2, 1)
