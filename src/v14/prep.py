"""V14 texture preparation: paints every print, sky, sign and screen once, in parallel, into the cache."""
from __future__ import annotations

import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import tex
from .cast_db import DINOS, PEOPLE

CACHE = Path(__file__).resolve().parents[2] / "out" / "v14_cache"
SCREENS = ("dna", "seribu", "bahaya", "cctv", "grafik", "peta")
POSTERS = ("rex", "raptor", "trike", "cari")
BOARD = [("Rexo", 100), ("Bu Leher", 90), ("Bara", 80), ("Toska", 80), ("Zila", 80), ("Tanduk", 60), ("Piko", 1)]


def _signs():
    # read the table without importing bpy
    import ast
    src = (Path(__file__).parent / "bl_sets.py").read_text(encoding="utf-8")
    node = next(n for n in ast.parse(src).body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "SIGNS")
    return eval(compile(ast.Expression(node.value), "signs", "eval"), {"dict": dict})


def jobs(cache=CACHE, board_rows=None):
    c = str(cache)
    col = {d["nama"]: d["top"] for d in DINOS.values()}
    rows = [(n, v, col.get(n, "#FFFFFF")) for n, v in (board_rows or BOARD)]
    out = [(c, "sky", k, {}) for k in tex.SKY] + [(c, "screen", k, {}) for k in SCREENS] + [(c, "poster", k, {}) for k in POSTERS]
    out += [(c, "sign", k, {"sign": v}) for k, v in _signs().items()] + [(c, "window", "jendela", {}), (c, "board", "papan", {"rows": rows})]
    out += [(c, k, d, {}) for d in DINOS for k in ("body", "head", "limb")] + [(c, k, p, {}) for p in PEOPLE for k in ("face", "torso")]
    return out


def prepare(cache=CACHE, workers=None, board_rows=None):
    Path(cache).mkdir(parents=True, exist_ok=True)
    todo = [j for j in jobs(cache, board_rows) if not os.path.exists(tex.texture_path(j[0], j[1], j[2]))]
    if todo:
        with ProcessPoolExecutor(workers or max(2, min(5, (os.cpu_count() or 4) // 3))) as ex:      # skies need about 0.6 GB each
            list(ex.map(tex.paint, todo))
    return str(cache), len(todo)


if __name__ == "__main__":
    print(prepare())
