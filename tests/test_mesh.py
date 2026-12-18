import dataclasses
import math

import pytest

from tacet.render.math3d import Vec3
from tacet.render.mesh import Mesh, MeshError, validate

CUBE_VERTS = [
    (-2, -2, -2),
    (2, -2, -2),
    (2, 2, -2),
    (-2, 2, -2),
    (-2, -2, 2),
    (2, -2, 2),
    (2, 2, 2),
    (-2, 2, 2),
]
CUBE_FACES = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (0, 4, 7, 3)]

TETRA_VERTS = [(0, 0, 3), (3, 0, -1), (-1.5, 2.6, -1), (-1.5, -2.6, -1)]
TETRA_FACES = [(0, 1, 2), (0, 2, 3), (0, 3, 1), (1, 3, 2)]


@pytest.fixture
def canister():
    return Mesh.build("canister", verts=CUBE_VERTS, faces=CUBE_FACES)


def test_canister_validates(canister):
    validate(canister)
    assert len(canister.verts) == 8
    assert len(canister.edges) == 12
    assert canister.radius == pytest.approx(2 * math.sqrt(3))


def test_canister_normals(canister):
    want = [Vec3(0, 0, -1), Vec3(0, 0, 1), Vec3(0, -1, 0), Vec3(0, 1, 0), Vec3(1, 0, 0)]
    want.append(Vec3(-1, 0, 0))
    for got, w in zip(canister.normals, want, strict=True):
        assert got.is_close(w, 1e-12)


def test_normal_matches_first_corner_cross(canister):
    vs = canister.verts
    for face, n in zip(canister.faces, canister.normals, strict=True):
        v0, v1, v2 = (vs[i] for i in face[:3])
        assert (v1 - v0).cross(v2 - v0).dot(n) > 0


def test_edges_and_adjacency(canister):
    seen = set()
    for a, b, fa, fb in canister.edges:
        assert a < b
        assert fa != fb
        assert {a, b} <= set(canister.faces[fa])
        assert {a, b} <= set(canister.faces[fb])
        seen.add((a, b))
    assert len(seen) == 12
    # Euler: V − E + F = 2
    assert len(canister.verts) - len(canister.edges) + len(canister.faces) == 2


def test_tetrahedron():
    m = Mesh.build("tetra", TETRA_VERTS, TETRA_FACES)
    assert len(m.edges) == 6
    assert m.radius == pytest.approx(max(math.hypot(*v) for v in TETRA_VERTS))


def test_mesh_is_frozen(canister):
    with pytest.raises(dataclasses.FrozenInstanceError):
        canister.radius = 1.0


def test_offset_mesh_radius_about_origin():
    verts = [(x + 10, y, z) for x, y, z in CUBE_VERTS]
    m = Mesh.build("offset", verts, CUBE_FACES)
    assert m.radius == pytest.approx(math.sqrt(12**2 + 2**2 + 2**2))


# --- deliberately broken meshes ---


def broken(match: str, verts=CUBE_VERTS, faces=CUBE_FACES):
    with pytest.raises(MeshError, match=match):
        Mesh.build("bad", verts, faces)


def test_open_mesh_raises():
    broken("only one face", faces=CUBE_FACES[:-1])


def test_flipped_face_raises():
    faces = list(CUBE_FACES)
    faces[1] = tuple(reversed(faces[1]))
    broken("same direction", faces=faces)


def test_all_faces_inward_raises():
    broken("inward", faces=[tuple(reversed(f)) for f in CUBE_FACES])


def test_nonplanar_face_raises():
    verts = list(CUBE_VERTS)
    verts[6] = (2, 2, 2.5)
    broken("not planar", verts=verts)


def test_concave_mesh_raises():
    # push one cube corner inward along the diagonal; split its three faces into triangles
    verts = list(CUBE_VERTS)
    verts[6] = (0.5, 0.5, 0.5)  # inside the plane x + y + z = 2 of its neighbours
    faces = [
        (0, 3, 2, 1),
        (0, 1, 5, 4),
        (0, 4, 7, 3),
        (4, 5, 6),
        (4, 6, 7),
        (2, 3, 7),
        (2, 7, 6),
        (1, 2, 6),
        (1, 6, 5),
    ]
    broken("not convex", verts=verts, faces=faces)


def test_edge_with_three_faces_raises():
    broken("same direction", faces=[*CUBE_FACES, (0, 1, 2)])


def test_index_out_of_range_raises():
    broken("out of range", faces=[*CUBE_FACES[:-1], (0, 4, 7, 8)])


def test_short_face_raises():
    broken("fewer than 3", faces=[*CUBE_FACES, (0, 1)])


def test_repeated_vertex_raises():
    broken("repeats", faces=[*CUBE_FACES[:-1], (0, 4, 4, 3)])


def test_unused_vertex_raises():
    broken("not used", verts=[*CUBE_VERTS, (0, 0, 0)])


def test_zero_area_face_raises():
    verts = [(0, 0, 0), (1, 0, 0), (2, 0, 0), (0, 1, 0)]
    broken("zero area", verts=verts, faces=[(0, 1, 2), (0, 2, 3), (0, 3, 1), (1, 3, 2)])


def test_too_few_vertices_raises():
    broken("at least 4 vertices", verts=CUBE_VERTS[:3], faces=[(0, 1, 2)])


def test_validate_catches_tampered_normals(canister):
    tampered = dataclasses.replace(canister, normals=tuple(-n for n in canister.normals))
    with pytest.raises(MeshError):
        validate(tampered)
