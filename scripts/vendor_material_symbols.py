#!/usr/bin/env python3
"""Vendor the Material Symbols used by icons.py into scripts/material_symbols.json.

Material Symbols are published by Google under the Apache License 2.0. Download and extract the
SVG package first, then point this script at it:

    npm pack @material-symbols/svg-400
    tar -xzf material-symbols-svg-400-*.tgz
    python3 scripts/vendor_material_symbols.py --package ./package

Only the symbols referenced by icons.MATERIAL_SYMBOLS are stored, as absolute M/L/Q paths on the
16x16 grid, so the build itself stays offline and dependency-free.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

import icons

STYLE = "rounded"
VIEWBOX = 960.0
_TOKEN = re.compile(r"[MmLlHhVvQqTtZz]|-?(?:\d+\.?\d*|\.\d+)")
_ARGS = {"M": 2, "L": 2, "H": 1, "V": 1, "Q": 4, "T": 2, "Z": 0}


def parse(d: str) -> list[list[tuple]]:
    """SVG path data (M/L/H/V/Q/T/Z only) -> contours of absolute ("M"|"L"|"Q", ...) segments."""
    tokens = _TOKEN.findall(d)
    contours: list[list[tuple]] = []
    cur = start = (0.0, 0.0)
    ctrl: tuple[float, float] | None = None
    i, cmd = 0, ""
    while i < len(tokens):
        if tokens[i].isalpha():
            cmd = tokens[i]
            i += 1
        elif cmd in ("M", "m"):
            cmd = "L" if cmd == "M" else "l"  # extra pairs after a move are line segments
            continue
        op, rel = cmd.upper(), cmd.islower()
        if op not in _ARGS:
            raise ValueError(f"Unsupported path command '{cmd}'")
        n = _ARGS[op]
        a = [float(t) for t in tokens[i:i + n]]
        i += n
        ox, oy = cur if rel else (0.0, 0.0)
        if op == "Z":
            cur, ctrl = start, None
        elif op == "M":
            cur = start = (a[0] + ox, a[1] + oy)
            contours.append([("M", cur)])
            ctrl = None
            if tokens[i - n - 1].isalpha():
                cmd = "l" if rel else "L"
        elif op in ("L", "H", "V"):
            if op == "H":
                cur = (a[0] + ox, cur[1])
            elif op == "V":
                cur = (cur[0], a[0] + oy)
            else:
                cur = (a[0] + ox, a[1] + oy)
            contours[-1].append(("L", cur))
            ctrl = None
        else:
            if op == "Q":
                ctrl = (a[0] + ox, a[1] + oy)
                end = (a[2] + ox, a[3] + oy)
            else:
                ctrl = (2 * cur[0] - ctrl[0], 2 * cur[1] - ctrl[1]) if ctrl else cur
                end = (a[0] + ox, a[1] + oy)
            contours[-1].append(("Q", ctrl, end))
            cur = end
    return contours


def _area(contour: list[tuple]) -> float:
    pts = [seg[-1] for seg in contour]
    return sum(pts[k][0] * pts[(k + 1) % len(pts)][1] - pts[(k + 1) % len(pts)][0] * pts[k][1] for k in range(len(pts)))


def normalize(d: str) -> str:
    """Scale to the 16x16 grid and drop the zero-area subpaths the exporter leaves behind."""
    k = 16.0 / VIEWBOX
    f = lambda p: f"{icons._num(p[0] * k)} {icons._num((p[1] + VIEWBOX) * k)}"  # noqa: E731
    parts = []
    for contour in parse(d):
        if abs(_area(contour)) < 1.0:
            continue
        for seg in contour:
            parts.append(f"{seg[0]}{f(seg[1])}" if seg[0] != "Q" else f"Q{f(seg[1])} {f(seg[2])}")
        parts.append("Z")
    return "".join(parts)


def main() -> int:
    parser = argparse.ArgumentParser(description="Vendor Material Symbols for the icon generator.")
    parser.add_argument("--package", required=True, type=pathlib.Path, help="Extracted @material-symbols/svg-400 package directory.")
    args = parser.parse_args()

    meta = json.loads((args.package / "package.json").read_text(encoding="utf-8"))
    glyphs: dict[str, str] = {}
    missing: list[str] = []
    for name in sorted(icons.material_symbol_names()):
        svg = args.package / STYLE / f"{name}.svg"
        if not svg.exists():
            missing.append(name)
            continue
        glyphs[name] = normalize(re.search(r'\sd="([^"]+)"', svg.read_text(encoding="utf-8")).group(1))
    if missing:
        print("Symbols not found in the package:", ", ".join(missing), file=sys.stderr)
        return 1
    doc = {
        "source": meta["name"],
        "version": meta["version"],
        "style": STYLE,
        "license": "Apache-2.0",
        "copyright": "Material Symbols, Copyright Google LLC",
        "glyphs": glyphs,
    }
    icons.MATERIAL_DATA_PATH.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Vendored {len(glyphs)} symbols from {meta['name']} {meta['version']} ({STYLE}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
