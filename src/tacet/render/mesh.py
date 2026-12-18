"""Convex wireframe meshes (RENDERING §6).

`Mesh.build` derives normals, edges with their two faces, and the bounding radius,
then validates the mesh: closed manifold, planar faces, outward normals, convex.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from tacet.render.math3d import Vec3

PLANAR_TOL = 0.01
CONVEX_TOL = 0.01


class MeshError(ValueError):
    """A mesh failed validation."""


@dataclass(frozen=True)
class Mesh:
    name: str
    verts: tuple[Vec3, ...]
    faces: tuple[tuple[int, ...], ...]  # vertex loops; (v1−v0)×(v2−v0) points outward
    normals: tuple[Vec3, ...]  # outward unit normals
    edges: tuple[tuple[int, int, int, int], ...]  # (v0, v1, face_a, face_b)
    radius: float  # bounding sphere about the origin

    @classmethod
    def build(
        cls,
        name: str,
        verts: Sequence[Vec3 | tuple[float, float, float]],
        faces: Sequence[Sequence[int]],
    ) -> Mesh:
        vs = tuple(Vec3.of(v) for v in verts)
        fs = tuple(tuple(int(i) for i in f) for f in faces)
        _check_indices(name, vs, fs)
        normals = tuple(_face_normal(name, vs, f, k) for k, f in enumerate(fs))
        edges = _edges(name, fs)
        radius = max(v.length() for v in vs)
        mesh = cls(name, vs, fs, normals, edges, radius)
        validate(mesh)
        return mesh


def validate(mesh: Mesh) -> None:
    """Raise MeshError unless the mesh is closed, planar, outward-facing and convex."""
    name, vs, fs = mesh.name, mesh.verts, mesh.faces
    _check_indices(name, vs, fs)
    _edges(name, fs)  # closed manifold with consistent winding
    centroid = sum(vs, Vec3()) / len(vs)
    for k, (face, n) in enumerate(zip(fs, mesh.normals, strict=True)):
        p0 = vs[face[0]]
        for i in face:
            if abs(n.dot(vs[i] - p0)) > PLANAR_TOL:
                raise MeshError(f"{name}: face {k} is not planar (vertex {i})")
        face_centroid = sum((vs[i] for i in face), Vec3()) / len(face)
        if n.dot(face_centroid - centroid) <= 0.0:
            raise MeshError(f"{name}: face {k} normal points inward")
        for i, v in enumerate(vs):
            if n.dot(v - p0) > CONVEX_TOL:
                raise MeshError(f"{name}: not convex (vertex {i} is in front of face {k})")


def _check_indices(name: str, vs: tuple[Vec3, ...], fs: tuple[tuple[int, ...], ...]) -> None:
    if len(vs) < 4:
        raise MeshError(f"{name}: needs at least 4 vertices, got {len(vs)}")
    if len(fs) < 4:
        raise MeshError(f"{name}: needs at least 4 faces, got {len(fs)}")
    used: set[int] = set()
    for k, f in enumerate(fs):
        if len(f) < 3:
            raise MeshError(f"{name}: face {k} has fewer than 3 vertices")
        if len(set(f)) != len(f):
            raise MeshError(f"{name}: face {k} repeats a vertex")
        for i in f:
            if not 0 <= i < len(vs):
                raise MeshError(f"{name}: face {k} has vertex index {i} out of range")
        used.update(f)
    if len(used) != len(vs):
        unused = sorted(set(range(len(vs))) - used)
        raise MeshError(f"{name}: vertices {unused} are not used by any face")


def _face_normal(name: str, vs: tuple[Vec3, ...], face: tuple[int, ...], k: int) -> Vec3:
    # Newell's method: robust when the first three vertices are nearly collinear, and
    # points the same way as (v1−v0)×(v2−v0) for a convex loop.
    nx = ny = nz = 0.0
    for j, i in enumerate(face):
        a = vs[i]
        b = vs[face[(j + 1) % len(face)]]
        nx += (a.y - b.y) * (a.z + b.z)
        ny += (a.z - b.z) * (a.x + b.x)
        nz += (a.x - b.x) * (a.y + b.y)
    n = Vec3(nx, ny, nz)
    if n.length() < 1e-9:
        raise MeshError(f"{name}: face {k} has zero area")
    return n.normalized()


def _edges(name: str, fs: tuple[tuple[int, ...], ...]) -> tuple[tuple[int, int, int, int], ...]:
    """Each undirected edge with the face that walks it a→b and the one that walks b→a."""
    directed: dict[tuple[int, int], int] = {}
    for k, f in enumerate(fs):
        for j, a in enumerate(f):
            b = f[(j + 1) % len(f)]
            if (a, b) in directed:
                raise MeshError(
                    f"{name}: edge {a}-{b} used twice in the same direction "
                    f"(faces {directed[(a, b)]} and {k}); winding is inconsistent or "
                    "the edge has more than 2 faces"
                )
            directed[(a, b)] = k
    edges = []
    for (a, b), fa in directed.items():
        fb = directed.get((b, a))
        if fb is None:
            raise MeshError(f"{name}: edge {a}-{b} has only one face (mesh is not closed)")
        if a < b:
            edges.append((a, b, fa, fb))
    return tuple(sorted(edges))
