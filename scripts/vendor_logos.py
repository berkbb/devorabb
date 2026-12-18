#!/usr/bin/env python3
"""Vendor the language logos used by icons.py into the JSON files next to it.

Devicon (https://github.com/devicons/devicon), Developer Icons
(https://github.com/xandemon/developer-icons) and Material Icon Theme
(https://github.com/material-extensions/vscode-material-icon-theme) are all published under the
MIT License. Fetch them first, then point this script at the directories (fontTools is required
to read the SVGs):

    npm pack devicon && tar -xzf devicon-*.tgz
    git clone --depth 1 https://github.com/xandemon/developer-icons
    git clone --depth 1 https://github.com/material-extensions/vscode-material-icon-theme
    python3 scripts/vendor_logos.py --devicon ./package --developer-icons ./developer-icons \
        --material-icon-theme ./vscode-material-icon-theme

Only the logos referenced by the mappings in icons.LOGO_SOURCES are stored, as absolute M/L/Q
paths fitted into the 16x16 grid, so the build itself stays offline. Any source may be omitted
to refresh only the others.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
import xml.etree.ElementTree as ET

from fontTools.pens.basePen import decomposeQuadraticSegment
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.svgLib import SVGPath

import icons

BOX = 13.6  # the longest side of a logo on the 16x16 grid
MAX_ERR = 0.25  # cubic -> quadratic tolerance in source units (128 grid)
BACKDROP_FILLS = {"#fff", "#ffffff", "white", "#ededed"}  # plates and highlights that would flatten into a blob
FIRST_SHAPE_ONLY = {"elixir"}  # gradient layers stacked on one silhouette


def outline(svg: pathlib.Path) -> list[list[tuple]]:
    """Every visible shape of the SVG as closed contours of ("M"|"L"|"Q", points...) segments."""
    root = ET.fromstring(svg.read_text(encoding="utf-8"))
    for parent in list(root.iter()):
        for child in list(parent):
            tag = child.tag.rsplit("}", 1)[-1]
            if tag in ("defs", "clipPath", "mask") or child.get("fill", "").lower() in BACKDROP_FILLS:
                parent.remove(child)
    if svg.stem in FIRST_SHAPE_ONLY:
        for child in list(root)[1:]:
            root.remove(child)
    rec = RecordingPen()
    SVGPath.fromstring(ET.tostring(root)).draw(Cu2QuPen(rec, MAX_ERR))
    contours: list[list[tuple]] = []
    for op, pts in rec.value:
        if op == "moveTo":
            contours.append([("M", pts[0])])
        elif op == "lineTo":
            contours[-1].append(("L", pts[0]))
        elif op == "qCurveTo":
            contours[-1] += [("Q", c, e) for c, e in decomposeQuadraticSegment(pts)]
    return [c for c in contours if len(c) > 2]


def _flat(contour: list[tuple]) -> list[tuple[float, float]]:
    return [seg[-1] for seg in contour]


def _area(pts: list[tuple[float, float]]) -> float:
    return sum(pts[k][0] * pts[(k + 1) % len(pts)][1] - pts[(k + 1) % len(pts)][0] * pts[k][1] for k in range(len(pts))) / 2


def _inside(p: tuple[float, float], pts: list[tuple[float, float]]) -> bool:
    x, y = p
    hit = False
    for k in range(len(pts)):
        (x1, y1), (x2, y2) = pts[k], pts[(k + 1) % len(pts)]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


def _reverse(contour: list[tuple]) -> list[tuple]:
    out = [("M", contour[-1][-1])]
    for k in range(len(contour) - 1, 0, -1):
        seg, prev = contour[k], contour[k - 1][-1]
        out.append(("L", prev) if seg[0] != "Q" else ("Q", seg[1], prev))
    return out


def even_odd_to_nonzero(contours: list[list[tuple]]) -> list[list[tuple]]:
    """Orient contours by nesting depth so an even-odd drawing also renders under nonzero fill."""
    flats = [_flat(c) for c in contours]
    out = []
    for i, c in enumerate(contours):
        depth = sum(1 for j, other in enumerate(flats) if j != i and _inside(flats[i][0], other))
        want_positive = depth % 2 == 0
        out.append(c if (_area(flats[i]) > 0) == want_positive else _reverse(c))
    return out


def normalize(contours: list[list[tuple]]) -> str:
    pts = [p for c in contours for seg in c for p in seg[1:]]
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    k = BOX / max(x1 - x0, y1 - y0)
    f = lambda p: f"{icons._num(8 + (p[0] - (x0 + x1) / 2) * k)} {icons._num(8 + (p[1] - (y0 + y1) / 2) * k)}"  # noqa: E731
    parts = []
    for c in contours:
        if abs(_area(_flat(c))) * k * k < 0.01:
            continue
        for seg in c:
            parts.append(f"{seg[0]}{f(seg[1])}" if seg[0] != "Q" else f"Q{f(seg[1])} {f(seg[2])}")
        parts.append("Z")
    return "".join(parts)


def vendor(names: set[str], find, meta: dict[str, str], target: pathlib.Path) -> bool:
    glyphs: dict[str, str] = {}
    missing: list[str] = []
    for name in sorted(names):
        svg = find(name)
        if not svg.exists():
            missing.append(name)
            continue
        contours = outline(svg)
        if "evenodd" in svg.read_text(encoding="utf-8"):
            contours = even_odd_to_nonzero(contours)
        glyphs[name] = normalize(contours)
    if missing:
        print(f"Logos not found for {target.name}:", ", ".join(missing), file=sys.stderr)
        return False
    target.write_text(json.dumps({**meta, "glyphs": glyphs}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Vendored {len(glyphs)} logos into {target.name}.")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Vendor language logos for the icon generator.")
    parser.add_argument("--devicon", type=pathlib.Path, help="Extracted devicon npm package directory.")
    parser.add_argument("--developer-icons", type=pathlib.Path, help="Checkout of xandemon/developer-icons.")
    parser.add_argument("--material-icon-theme", type=pathlib.Path, help="Checkout (or installed copy) of Material Icon Theme.")
    args = parser.parse_args()
    if not (args.devicon or args.developer_icons or args.material_icon_theme):
        parser.error("give at least one of --devicon, --developer-icons, --material-icon-theme")

    ok = True
    if args.devicon:
        version = json.loads((args.devicon / "package.json").read_text(encoding="utf-8"))["version"]
        meta = {"source": "devicon", "version": version, "license": "MIT", "copyright": "Devicon, Copyright (c) 2015 konpa"}
        find = lambda n: args.devicon / "icons" / n.rsplit("-", 1)[0] / f"{n}.svg"  # noqa: E731
        ok &= vendor(set(icons.DEVICONS.values()), find, meta, icons.DEVICON_DATA_PATH)
    if args.developer_icons:
        meta = {
            "source": "xandemon/developer-icons",
            "license": "MIT",
            "copyright": "Developer Icons, Copyright (c) 2024 Sandesh Katwal aka xandemon",
        }
        find = lambda n: args.developer_icons / "icons" / f"{n}.svg"  # noqa: E731
        ok &= vendor(set(icons.DEVELOPER_ICONS.values()), find, meta, icons.DEVELOPER_ICONS_DATA_PATH)
    if args.material_icon_theme:
        version = json.loads((args.material_icon_theme / "package.json").read_text(encoding="utf-8"))["version"]
        meta = {
            "source": "material-extensions/vscode-material-icon-theme",
            "version": version,
            "license": "MIT",
            "copyright": "Material Icon Theme, Copyright (c) Material Extensions",
        }
        find = lambda n: args.material_icon_theme / "icons" / f"{n}.svg"  # noqa: E731
        ok &= vendor(set(icons.MATERIAL_ICON_THEME.values()), find, meta, icons.MATERIAL_ICON_THEME_DATA_PATH)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
