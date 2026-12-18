"""Codebase rules (TESTING §2): no hex outside theme, layering, no print."""

import ast
import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "tacet"

HEX = re.compile(r"#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
NO_TK_DIRS = ("world", "sim")
NO_TK_FILES = ("render/math3d.py", "render/camera.py", "render/mesh.py")


def _files(root: Path) -> list[Path]:
    return sorted(root.rglob("*.py"))


def _rel(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def _imports(tree: ast.AST) -> list[str]:
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = ("." * node.level) + (node.module or "")
            names.append(base)
            names += [f"{base}.{a.name}" for a in node.names]
    return names


def hex_violations(root: Path) -> list[str]:
    out = []
    for path in _files(root):
        if _rel(path, root) == "theme.py":
            continue
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if HEX.search(node.value):
                    out.append(f"{_rel(path, root)}:{node.lineno}: hex color literal")
    return out


def layering_violations(root: Path) -> list[str]:
    out = []
    for path in _files(root):
        rel = _rel(path, root)
        tree = ast.parse(path.read_text())
        mods = _imports(tree)
        if rel.split("/")[0] in NO_TK_DIRS or rel in NO_TK_FILES:
            if any(m.split(".")[0] in ("tkinter", "_tkinter") for m in mods):
                out.append(f"{rel}: imports tkinter")
        # math3d is the shared base layer (ARCHITECTURE §1): sim may import it.
        sim_render = [
            m
            for m in mods
            if re.match(r"(tacet\.|\.+)?render\b", m) and not re.search(r"render\.math3d\b", m)
        ]
        if rel.startswith("sim/") and sim_render:
            out.append(f"{rel}: sim imports render")
        if rel.startswith("render/") and any(re.match(r"(tacet\.|\.+)?sim\b", m) for m in mods):
            out.append(f"{rel}: render imports sim")
    return out


def print_violations(root: Path) -> list[str]:
    out = []
    for path in _files(root):
        for node in ast.walk(ast.parse(path.read_text())):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "print"
            ):
                out.append(f"{_rel(path, root)}:{node.lineno}: print()")
    return out


def test_no_hex_outside_theme():
    assert hex_violations(SRC) == []


def test_layering():
    assert layering_violations(SRC) == []


def test_no_print():
    assert print_violations(SRC) == []


def _tree(tmp_path: Path, files: dict[str, str]) -> Path:
    for rel, text in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return tmp_path


def test_planted_hex_is_caught(tmp_path):
    root = _tree(tmp_path, {"theme.py": 'X = "#123456"\n', "ui/a.py": 'C = "#abc123"\n'})
    assert len(hex_violations(root)) == 1


def test_planted_layering_violations_are_caught(tmp_path):
    root = _tree(
        tmp_path,
        {
            "world/a.py": "import tkinter\n",
            "render/camera.py": "from tkinter import font\n",
            "sim/b.py": "from tacet.render import mesh\n",
            "render/c.py": "from ..sim import space\n",
            "render/ok.py": "import math\n",
            "sim/ok.py": "from tacet.render.math3d import Vec3\n",
        },
    )
    assert len(layering_violations(root)) == 4


def test_planted_print_is_caught(tmp_path):
    root = _tree(tmp_path, {"a.py": "print('x')\n"})
    assert len(print_violations(root)) == 1
