#!/usr/bin/env python3
"""Shared icon generator: file icon themes (VS Code & Zed) and the VS Code product icon theme.

Every icon lives on a 16x16 grid. Most glyphs are Material Symbols (Google, Apache-2.0) vendored
into material_symbols.json by vendor_material_symbols.py; language monograms and the glyphs
Material has no symbol for are drawn here from stroke/fill primitives. The same outlines are
written as SVG (file icons, coloured from palettes.json) and as font glyphs (product icons).
This file is identical in the DevmateBB and DevoraBB repositories; only palettes.json differs.
"""

from __future__ import annotations

import io
import json
import math
import pathlib
import re
from typing import Any, Iterable

FILE_STROKE = 1.15
PRODUCT_STROKE = 1.0
MATERIAL_DATA_PATH = pathlib.Path(__file__).with_name("material_symbols.json")
DEVICON_DATA_PATH = pathlib.Path(__file__).with_name("devicon.json")
DEVELOPER_ICONS_DATA_PATH = pathlib.Path(__file__).with_name("developer_icons.json")
MATERIAL_ICON_THEME_DATA_PATH = pathlib.Path(__file__).with_name("material_icon_theme.json")
FONT_UPM = 1000
FONT_FIRST_CODEPOINT = 0xE000
ZED_ICON_SCHEMA = "https://zed.dev/schema/icon_themes/v0.3.0.json"
# Zed refuses extensions that ship themes together with icon themes, so the icon theme is its own
# extension in this sub-directory. The SVG files live there too and VS Code reads them from it.
ZED_ICON_DIR = "icon-theme"
MIN_ICON_CONTRAST = 3.0
HALO_WIDTH = 1.3  # outline in the side bar colour; keeps icons legible on accent-coloured selections
FONT_TIMESTAMP = 3850070400  # fixed head.created/modified (2026-01-01, 1904 epoch) for reproducible builds

# ---------------------------------------------------------------------------
# Primitives (grid: 16x16, y grows downwards)
# ---------------------------------------------------------------------------


def _pairs(xy: tuple[float, ...]) -> list[tuple[float, float]]:
    return [(xy[i], xy[i + 1]) for i in range(0, len(xy), 2)]


def L(*xy: float, w: float | None = None):
    """Stroked open polyline."""
    return ("line", _pairs(xy), False, w)


def LC(*xy: float, w: float | None = None):
    """Stroked closed polyline."""
    return ("line", _pairs(xy), True, w)


def P(*xy: float):
    """Filled polygon."""
    return ("poly", _pairs(xy))


def A(cx: float, cy: float, r: float, a0: float, a1: float, w: float | None = None, ry: float | None = None):
    """Stroked arc from a0 to a1 degrees (clockwise on screen, 0 = right, 90 = down)."""
    return ("arc", cx, cy, r, r if ry is None else ry, a0, a1, w)


def C(cx: float, cy: float, r: float, w: float | None = None):
    """Stroked circle."""
    return ("arc", cx, cy, r, r, 0.0, 360.0, w)


def E(cx: float, cy: float, rx: float, ry: float, w: float | None = None):
    """Stroked ellipse."""
    return ("arc", cx, cy, rx, ry, 0.0, 360.0, w)


def D(cx: float, cy: float, r: float):
    """Filled disc."""
    return ("disc", cx, cy, r, r)


def SEC(cx: float, cy: float, r: float, a0: float, a1: float):
    """Filled pie sector."""
    return ("sector", cx, cy, r, r, a0, a1)


def R(x: float, y: float, w: float, h: float, r: float = 1.2, sw: float | None = None):
    """Stroked rounded rectangle."""
    return ("rect", x, y, w, h, r, sw)


def F(x: float, y: float, w: float, h: float, r: float = 0.0):
    """Filled rounded rectangle."""
    return ("frect", x, y, w, h, r)


def CUT(shape):
    """Knock a single-contour shape (disc, filled rect, polygon, one line segment) out of a fill."""
    return ("cut", shape)


def flat(shapes) -> Iterable[tuple]:
    if isinstance(shapes, tuple):
        yield shapes
        return
    for s in shapes:
        yield from flat(s)


def _remap(shapes, fp, scale: float, fang, swap: bool, w: float | None):
    out = []
    for s in flat(shapes):
        k = s[0]
        if k == "line":
            out.append(("line", [fp(p) for p in s[1]], s[2], w if w is not None else s[3]))
        elif k == "poly":
            out.append(("poly", [fp(p) for p in s[1]]))
        elif k in ("arc", "sector", "disc"):
            cx, cy = fp((s[1], s[2]))
            rx, ry = s[3] * scale, s[4] * scale
            if swap:
                rx, ry = ry, rx
            if k == "disc":
                out.append(("disc", cx, cy, rx, ry))
            else:
                a0, a1 = (s[5], s[6]) if s[6] - s[5] >= 360 else fang(s[5], s[6])
                if k == "arc":
                    out.append(("arc", cx, cy, rx, ry, a0, a1, w if w is not None else s[7]))
                else:
                    out.append(("sector", cx, cy, rx, ry, a0, a1))
        elif k in ("rect", "frect"):
            x0, y0 = fp((s[1], s[2]))
            x1, y1 = fp((s[1] + s[3], s[2] + s[4]))
            box = (min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0), s[5] * scale)
            out.append(("rect", *box, w if w is not None else s[6]) if k == "rect" else ("frect", *box))
        elif k == "cut":
            out.append(("cut", _remap(s[1], fp, scale, fang, swap, w)[0]))
        elif k == "path":
            out.append(("path", [[(seg[0], *(fp(q) for q in seg[1:])) for seg in c] for c in s[1]]))
    return out


def tf(shapes, s: float = 1.0, dx: float = 0.0, dy: float = 0.0, w: float | None = None):
    """Scale about the grid centre, then translate; optionally override the stroke width."""
    return _remap(shapes, lambda p: ((p[0] - 8) * s + 8 + dx, (p[1] - 8) * s + 8 + dy), s, lambda a, b: (a, b), False, w)


def mx(shapes):
    """Mirror horizontally."""
    return _remap(shapes, lambda p: (16 - p[0], p[1]), 1.0, lambda a, b: (180 - b, 180 - a), False, None)


def my(shapes):
    """Mirror vertically."""
    return _remap(shapes, lambda p: (p[0], 16 - p[1]), 1.0, lambda a, b: (-b, -a), False, None)


def rot(shapes, quarters: int):
    """Rotate clockwise by quarter turns about the grid centre."""
    out = shapes
    for _ in range(quarters % 4):
        out = _remap(out, lambda p: (16 - p[1], p[0]), 1.0, lambda a, b: (a + 90, b + 90), True, None)
    return out


def ngon(cx: float, cy: float, r: float, n: int, start: float = -90.0) -> list[float]:
    pts: list[float] = []
    for i in range(n):
        a = math.radians(start + 360.0 * i / n)
        pts += [cx + r * math.cos(a), cy + r * math.sin(a)]
    return pts


def star(cx: float, cy: float, r_out: float, r_in: float, n: int = 5) -> list[float]:
    pts: list[float] = []
    for i in range(n * 2):
        a = math.radians(-90 + 180.0 * i / n)
        r = r_out if i % 2 == 0 else r_in
        pts += [cx + r * math.cos(a), cy + r * math.sin(a)]
    return pts


def radial(cx: float, cy: float, r0: float, r1: float, n: int, start: float = 0.0, w: float | None = None):
    out = []
    for i in range(n):
        a = math.radians(start + 360.0 * i / n)
        out.append(L(cx + r0 * math.cos(a), cy + r0 * math.sin(a), cx + r1 * math.cos(a), cy + r1 * math.sin(a), w=w))
    return out


# ---------------------------------------------------------------------------
# Outline expansion: primitives -> closed quadratic contours
# A contour is [("M", p), ("L", p) | ("Q", ctrl, p), ...] and is implicitly closed.
# ---------------------------------------------------------------------------


def _pt(cx, cy, rx, ry, deg):
    a = math.radians(deg)
    return (cx + rx * math.cos(a), cy + ry * math.sin(a))


def _arc_to(c: list, cx, cy, rx, ry, a0, a1) -> None:
    n = max(1, math.ceil(abs(a1 - a0) / 45.0))
    step = (a1 - a0) / n
    k = 1.0 / math.cos(math.radians(step) / 2.0)
    a = a0
    for _ in range(n):
        c.append(("Q", _pt(cx, cy, rx * k, ry * k, a + step / 2.0), _pt(cx, cy, rx, ry, a + step)))
        a += step


def _disc(cx, cy, rx, ry) -> list:
    c = [("M", _pt(cx, cy, rx, ry, 0))]
    _arc_to(c, cx, cy, rx, ry, 0, 360)
    return c


def _reverse(c: list) -> list:
    out = [("M", c[-1][-1])]
    for i in range(len(c) - 1, 0, -1):
        seg, prev = c[i], c[i - 1][-1]
        out.append(("L", prev) if seg[0] == "L" else ("Q", seg[1], prev))
    return out


def _capsule(p, q, w) -> list:
    r = w / 2.0
    if p == q:
        return _disc(p[0], p[1], r, r)
    t = math.degrees(math.atan2(q[1] - p[1], q[0] - p[0]))
    c = [("M", _pt(q[0], q[1], r, r, t - 90))]
    _arc_to(c, q[0], q[1], r, r, t - 90, t + 90)
    c.append(("L", _pt(p[0], p[1], r, r, t + 90)))
    _arc_to(c, p[0], p[1], r, r, t + 90, t + 270)
    return c


def _polygon(pts) -> list:
    area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
    if area < 0:
        pts = list(reversed(pts))
    return [("M", pts[0])] + [("L", p) for p in pts[1:]]


def _rrect(x, y, w, h, r) -> list:
    r = max(0.0, min(r, w / 2.0, h / 2.0))
    if r == 0:
        return _polygon([(x, y), (x + w, y), (x + w, y + h), (x, y + h)])
    c = [("M", (x + r, y)), ("L", (x + w - r, y))]
    _arc_to(c, x + w - r, y + r, r, r, -90, 0)
    c.append(("L", (x + w, y + h - r)))
    _arc_to(c, x + w - r, y + h - r, r, r, 0, 90)
    c.append(("L", (x + r, y + h)))
    _arc_to(c, x + r, y + h - r, r, r, 90, 180)
    c.append(("L", (x, y + r)))
    _arc_to(c, x + r, y + r, r, r, 180, 270)
    return c


def contours(shapes, stroke: float) -> list[list]:
    out: list[list] = []
    for s in flat(shapes):
        k = s[0]
        if k == "line":
            pts, closed, w = s[1], s[2], s[3] or stroke
            segs = list(zip(pts, pts[1:])) + ([(pts[-1], pts[0])] if closed and len(pts) > 2 else [])
            if not segs:
                segs = [(pts[0], pts[0])]
            out += [_capsule(p, q, w) for p, q in segs]
        elif k == "poly":
            out.append(_polygon(s[1]))
        elif k == "disc":
            out.append(_disc(s[1], s[2], s[3], s[4]))
        elif k == "sector":
            c = [("M", (s[1], s[2])), ("L", _pt(s[1], s[2], s[3], s[4], s[5]))]
            _arc_to(c, s[1], s[2], s[3], s[4], s[5], s[6])
            out.append(c)
        elif k == "arc":
            cx, cy, rx, ry, a0, a1 = s[1:7]
            h = (s[7] or stroke) / 2.0
            if a1 - a0 >= 360:
                out.append(_disc(cx, cy, rx + h, ry + h))
                if rx > h and ry > h:
                    out.append(_reverse(_disc(cx, cy, rx - h, ry - h)))
                continue
            c = [("M", _pt(cx, cy, rx + h, ry + h, a0))]
            _arc_to(c, cx, cy, rx + h, ry + h, a0, a1)
            irx, iry = max(rx - h, 0.0), max(ry - h, 0.0)
            c.append(("L", _pt(cx, cy, irx, iry, a1)))
            _arc_to(c, cx, cy, irx, iry, a1, a0)
            out.append(c)
            for a in (a0, a1):
                ex, ey = _pt(cx, cy, rx, ry, a)
                out.append(_disc(ex, ey, h, h))
        elif k == "frect":
            out.append(_rrect(s[1], s[2], s[3], s[4], s[5]))
        elif k == "rect":
            x, y, w, hh, r = s[1:6]
            h = (s[6] or stroke) / 2.0
            out.append(_rrect(x - h, y - h, w + 2 * h, hh + 2 * h, r + h if r > 0 else h * 0.6))
            if w > 2 * h and hh > 2 * h:
                out.append(_reverse(_rrect(x + h, y + h, w - 2 * h, hh - 2 * h, max(r - h, 0.0))))
        elif k == "cut":
            out += [_reverse(c) for c in contours([s[1]], stroke)]
        elif k == "path":
            out += s[1]
        else:
            raise ValueError(f"Unknown primitive: {k}")
    return out


def _num(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".") or "0"


def svg_path(shapes, stroke: float) -> str:
    parts = []
    for c in contours(shapes, stroke):
        for seg in c:
            if seg[0] == "Q":
                parts.append(f"Q{_num(seg[1][0])} {_num(seg[1][1])} {_num(seg[2][0])} {_num(seg[2][1])}")
            else:
                parts.append(f"{seg[0]}{_num(seg[1][0])} {_num(seg[1][1])}")
        parts.append("Z")
    return "".join(parts)


# ---------------------------------------------------------------------------
# Monogram lettering (chamfered stroke letters on a 4x6 cell)
# ---------------------------------------------------------------------------

_O = (1, 0, 3, 0, 4, 1, 4, 5, 3, 6, 1, 6, 0, 5, 0, 1, 1, 0)
_PBOWL = (0, 6, 0, 0, 3, 0, 4, 1, 4, 2.4, 3, 3.4, 0, 3.4)
CHARS: dict[str, tuple[float, list[tuple[float, ...]]]] = {
    "A": (4, [(0, 6, 0, 2, 2, 0, 4, 2, 4, 6), (0, 4, 4, 4)]),
    "B": (4, [(0, 0, 3, 0, 4, 1, 4, 2, 3, 3, 0, 3), (3, 3, 4, 4, 4, 5, 3, 6, 0, 6, 0, 0)]),
    "C": (4, [(4, 1, 3, 0, 1, 0, 0, 1, 0, 5, 1, 6, 3, 6, 4, 5)]),
    "D": (4, [(0, 0, 2.5, 0, 4, 1.5, 4, 4.5, 2.5, 6, 0, 6, 0, 0)]),
    "E": (4, [(4, 0, 0, 0, 0, 6, 4, 6), (0, 3, 3, 3)]),
    "F": (4, [(4, 0, 0, 0, 0, 6), (0, 3, 3, 3)]),
    "G": (4, [(4, 1, 3, 0, 1, 0, 0, 1, 0, 5, 1, 6, 3, 6, 4, 5, 4, 3, 2.2, 3)]),
    "H": (4, [(0, 0, 0, 6), (4, 0, 4, 6), (0, 3, 4, 3)]),
    "I": (2.4, [(1.2, 0, 1.2, 6), (0, 0, 2.4, 0), (0, 6, 2.4, 6)]),
    "J": (4, [(4, 0, 4, 5, 3, 6, 1, 6, 0, 5)]),
    "K": (4, [(0, 0, 0, 6), (4, 0, 0.2, 3, 4, 6)]),
    "L": (3.6, [(0, 0, 0, 6, 3.6, 6)]),
    "M": (4.4, [(0, 6, 0, 0, 2.2, 2.8, 4.4, 0, 4.4, 6)]),
    "N": (4, [(0, 6, 0, 0, 4, 6, 4, 0)]),
    "O": (4, [_O]),
    "P": (4, [_PBOWL]),
    "Q": (4, [_O, (2.4, 4.2, 4.2, 6.2)]),
    "R": (4, [_PBOWL, (2, 3.4, 4, 6)]),
    "S": (4, [(4, 1, 3, 0, 1, 0, 0, 1, 0, 2, 1, 3, 3, 3, 4, 4, 4, 5, 3, 6, 1, 6, 0, 5)]),
    "T": (4, [(0, 0, 4, 0), (2, 0, 2, 6)]),
    "U": (4, [(0, 0, 0, 5, 1, 6, 3, 6, 4, 5, 4, 0)]),
    "V": (4, [(0, 0, 2, 6, 4, 0)]),
    "W": (4.8, [(0, 0, 1.2, 6, 2.4, 2.4, 3.6, 6, 4.8, 0)]),
    "X": (4, [(0, 0, 4, 6), (4, 0, 0, 6)]),
    "Y": (4, [(0, 0, 2, 3, 4, 0), (2, 3, 2, 6)]),
    "Z": (4, [(0, 0, 4, 0, 0, 6, 4, 6)]),
    "0": (4, [_O, (1.4, 4.4, 2.6, 1.6)]),
    "1": (3, [(0.3, 1.4, 1.7, 0, 1.7, 6), (0.2, 6, 3, 6)]),
    "2": (4, [(0, 1, 1, 0, 3, 0, 4, 1, 4, 2.2, 0, 6, 4, 6)]),
    "3": (4, [(0, 0, 4, 0, 2, 2.6, 3, 2.6, 4, 3.6, 4, 5, 3, 6, 1, 6, 0, 5)]),
    "4": (4, [(3, 6, 3, 0, 0, 4, 4, 4)]),
    "5": (4, [(4, 0, 0, 0, 0, 2.6, 3, 2.6, 4, 3.6, 4, 5, 3, 6, 1, 6, 0, 5)]),
    "6": (4, [(3.6, 0, 1.5, 0, 0, 1.5, 0, 5, 1, 6, 3, 6, 4, 5, 4, 3.8, 3, 2.8, 0, 2.8)]),
    "7": (4, [(0, 0, 4, 0, 1.5, 6)]),
    "8": (4, [(1, 0, 3, 0, 4, 1, 4, 2, 3, 3, 1, 3, 0, 2, 0, 1, 1, 0), (1, 3, 0, 4, 0, 5, 1, 6, 3, 6, 4, 5, 4, 4, 3, 3)]),
    "9": (4, [(0.4, 6, 2.5, 6, 4, 4.5, 4, 1, 3, 0, 1, 0, 0, 1, 0, 2.2, 1, 3.2, 4, 3.2)]),
    "#": (4, [(1.4, 0, 0.9, 6), (3.1, 0, 2.6, 6), (0, 2, 4, 2), (0, 4, 4, 4)]),
    "+": (3, [(1.5, 1.5, 1.5, 4.5), (0, 3, 3, 3)]),
    "-": (3, [(0, 3, 3, 3)]),
    ".": (0.6, [(0.3, 5.9)]),
    "/": (3, [(3, 0, 0, 6)]),
    "!": (0.6, [(0.3, 0, 0.3, 3.8), (0.3, 5.9)]),
    "*": (3.4, [(1.7, 0.6, 1.7, 4.4), (0, 1.5, 3.4, 3.5), (3.4, 1.5, 0, 3.5)]),
    "@": (4, [_O, (2.9, 2, 2.9, 4, 1.6, 4, 1.6, 2, 2.9, 2)]),
}
_MONO_LAYOUT = {1: (1.75, 0.0, 1.7), 2: (1.2, 2.0, 1.45), 3: (0.8, 1.45, 1.1), 4: (0.62, 1.1, 0.95)}


def mono(text: str, scale: float | None = None, cx: float = 8.0, cy: float = 8.0, w: float | None = None):
    s, gap, sw = _MONO_LAYOUT[len(text)]
    if scale is not None:
        gap, sw, s = gap * scale / s, sw * scale / s, scale
    if w is not None:
        sw = w
    total = sum(CHARS[ch][0] * s for ch in text) + gap * (len(text) - 1)
    x, y, out = cx - total / 2.0, cy - 3.0 * s, []
    for ch in text:
        width, strokes = CHARS[ch]
        for st in strokes:
            out.append(("line", [(x + px * s, y + py * s) for px, py in _pairs(st)], False, sw))
        x += width * s + gap
    return out


# ---------------------------------------------------------------------------
# Glyph library
# ---------------------------------------------------------------------------

G: dict[str, Any] = {}

_DOC = [LC(3.5, 1.5, 9.5, 1.5, 12.5, 4.5, 12.5, 14.5, 3.5, 14.5), L(9.5, 1.5, 9.5, 4.5, 12.5, 4.5)]
_FRAME = R(1.5, 2.5, 13, 11, 1.2)
_FOLDER = LC(1.5, 3.5, 6, 3.5, 7.5, 5, 14.5, 5, 14.5, 12.5, 1.5, 12.5)
_FOLDER_OPEN = [L(13, 7, 13, 5, 7.5, 5, 6, 3.5, 1.5, 3.5, 1.5, 12.5), LC(1.5, 12.5, 3.5, 7, 15, 7, 13, 12.5)]
_RING = C(8, 8, 6.25)
_PLUS = [L(8, 3, 8, 13), L(3, 8, 13, 8)]
_CLOSE = [L(4, 4, 12, 12), L(12, 4, 4, 12)]
_CHECK = L(3, 8.5, 6.5, 12, 13, 4.5)
_ARROW_R = [L(2.5, 8, 13.5, 8), L(9, 3.5, 13.5, 8, 9, 12.5)]
_CHEV_R = L(6, 3.5, 10.5, 8, 6, 12.5)
_ARROW_SR = [L(4.5, 8, 11.5, 8), L(8.5, 5, 11.5, 8, 8.5, 11)]
_TRI_R = P(5.5, 3.5, 11.5, 8, 5.5, 12.5)
_PLAY = LC(4.5, 3, 12.5, 8, 4.5, 13)
_SEARCH = [C(7, 7, 4.25), L(10.2, 10.2, 14, 14)]
_ARROW_CR = [_RING, L(4.8, 8, 11, 8), L(8.4, 5.4, 11, 8, 8.4, 10.6)]
_BELL = [L(3, 11.5, 4.5, 10, 4.5, 7), A(8, 7, 3.5, 180, 360), L(11.5, 7, 11.5, 10, 13, 11.5, 3, 11.5), L(6.8, 13.6, 9.2, 13.6)]
_COMMENT = LC(2, 2.5, 14, 2.5, 14, 11, 7, 11, 4, 14, 4, 11, 2, 11)
_SHIELD = LC(8, 1.5, 13.5, 3.5, 13.5, 8, 11.5, 12, 8, 14.5, 4.5, 12, 2.5, 8, 2.5, 3.5)
_BUG = [
    R(5, 5, 6, 8.5, 3), L(8, 8, 8, 13.5), L(6, 5.2, 4.8, 2.8), L(10, 5.2, 11.2, 2.8),
    L(5, 7.5, 2.5, 6.5), L(5, 10, 2.2, 10), L(5, 12, 2.8, 13.5), L(11, 7.5, 13.5, 6.5), L(11, 10, 13.8, 10), L(11, 12, 13.2, 13.5),
]
_ACCOUNT = [C(8, 5.5, 2.75), A(8, 15.2, 6, 205, 335)]
_CLOUD = [L(5, 12.5, 11.5, 12.5), A(5, 9.7, 2.8, 90, 250), A(8, 7, 3.6, 190, 345), A(11.5, 9.8, 2.7, 285, 450)]
_REFRESH = [A(8, 8, 5.2, 20, 300), L(11, 1.3, 10.7, 3.6, 8.2, 3.3)]
_GIT = [C(4.5, 3.5, 1.6), C(4.5, 12.5, 1.6), C(11.5, 5.5, 1.6), L(4.5, 5.1, 4.5, 10.9), L(11.5, 7.1, 11.5, 8, 10, 9.5, 4.5, 9.5)]
_PR = [C(4, 3.5, 1.6), C(4, 12.5, 1.6), L(4, 5.1, 4, 10.9), C(12, 12.5, 1.6), L(12, 10.9, 12, 5.5, 10.5, 4, 8, 4), L(9.8, 2.2, 8, 4, 9.8, 5.8)]
_TERMINAL = [_FRAME, L(4.5, 6, 7, 8, 4.5, 10), L(8.5, 10.5, 11.5, 10.5)]
_GEAR = [C(8, 8, 2), C(8, 8, 4.4), radial(8, 8, 5, 6.4, 8, 22.5, w=1.9)]
_LOCK = [R(3.5, 7, 9, 7, 1.2), A(8, 5.5, 3, 180, 360), L(5, 5.5, 5, 7), L(11, 5.5, 11, 7), D(8, 10.5, 1)]
_STAR = star(8, 8.5, 6.6, 2.9)
_PIN = [L(8, 10.5, 8, 14.5), LC(5.5, 2, 10.5, 2, 10, 6.5, 12, 10.5, 4, 10.5, 6, 6.5)]
_DESKTOP = [R(1.5, 2.5, 13, 8.5, 1), L(8, 11, 8, 13.5), L(5, 13.5, 11, 13.5)]
_BEAKER = [L(5.5, 1.5, 10.5, 1.5), L(6.5, 1.5, 6.5, 6, 2.8, 13, 3.6, 14.5, 12.4, 14.5, 13.2, 13, 9.5, 6, 9.5, 1.5), L(4.6, 10, 11.4, 10)]
_SAVE = [LC(2.5, 2.5, 11, 2.5, 13.5, 5, 13.5, 13.5, 2.5, 13.5), L(5, 2.5, 5, 6, 10, 6, 10, 2.5), L(5, 13.5, 5, 9.5, 11, 9.5, 11, 13.5)]
_PENCIL = [LC(2.5, 13.5, 3.3, 10.2, 10.8, 2.7, 13.3, 5.2, 5.8, 12.7), L(9, 4.5, 11.5, 7)]
_TRASH = [L(2.5, 4.5, 13.5, 4.5), L(6, 4.5, 6, 2.5, 10, 2.5, 10, 4.5), L(4, 4.5, 4.7, 14, 11.3, 14, 12, 4.5), L(6.8, 7, 6.9, 11.5), L(9.2, 7, 9.1, 11.5)]
_EYE = [A(8, 12.5, 7.9, 214.7, 325.3), A(8, 3.5, 7.9, 34.7, 145.3)]
_BULB = [A(8, 6.5, 4.2, 130, 410), L(5.3, 9.7, 6.3, 11.6, 9.7, 11.6, 10.7, 9.7), L(6.5, 13.8, 9.5, 13.8)]
_SPARKLE = LC(7, 3.5, 8.2, 7.8, 12.5, 9, 8.2, 10.2, 7, 14.5, 5.8, 10.2, 1.5, 9, 5.8, 7.8)
_SPARK_S = LC(8, 3, 9.2, 6.8, 13, 8, 9.2, 9.2, 8, 13, 6.8, 9.2, 3, 8, 6.8, 6.8)
_PACKAGE = [LC(8, 1.5, 14, 4.5, 14, 11.5, 8, 14.5, 2, 11.5, 2, 4.5), L(2, 4.5, 8, 7.5, 14, 4.5), L(8, 7.5, 8, 14.5)]
_BRACES_L = L(6, 2.5, 4.8, 2.5, 4, 3.3, 4, 6.5, 2.5, 8, 4, 9.5, 4, 12.7, 4.8, 13.5, 6, 13.5)
_BRACKET_L = L(5.5, 2.5, 3, 2.5, 3, 13.5, 5.5, 13.5)
_ANGLE_L = L(5.5, 4, 1.5, 8, 5.5, 12)
_DB = [E(8, 4, 5.5, 2), L(2.5, 4, 2.5, 12), L(13.5, 4, 13.5, 12), A(8, 8, 5.5, 0, 180, ry=2), A(8, 12, 5.5, 0, 180, ry=2)]
_OCT = LC(*ngon(8, 8, 6.6, 8, -67.5))
_WRENCH = [A(11, 5, 2.9, -5, 250), L(8.9, 7.1, 3, 13, w=1.9)]
_SPEAKER = LC(2, 6, 5, 6, 8.5, 3, 8.5, 13, 5, 10, 2, 10)
_UNDO = [L(5.5, 3, 2.5, 6, 5.5, 9), L(2.5, 6, 10, 6), A(10, 9.5, 3.5, -90, 90), L(10, 13, 5, 13)]
_REPLY = [L(6, 4, 2.5, 7.5, 6, 11), L(2.5, 7.5, 9.5, 7.5, 13.5, 11.5, 13.5, 13)]
_STEP_OVER = [A(8, 8.5, 5, 200, 340), L(9.6, 6.3, 12.7, 6.9, 13.3, 3.8), D(8, 12, 1.4)]
_THUMB = [L(5.5, 7, 8, 2.5, 9.5, 3, 9.5, 6.5, 13.5, 6.5, 12.5, 13.5, 5.5, 13.5, 5.5, 7), R(2, 7, 3.5, 6.5, 0.5)]
_ROBOT = [R(3, 5, 10, 8, 1.5), D(6, 8.5, 1), D(10, 8.5, 1), L(8, 5, 8, 2.8), D(8, 2.3, 0.9), L(6.3, 11, 9.7, 11), L(1.4, 8, 1.4, 10), L(14.6, 8, 14.6, 10)]
_NODES = [C(4, 4, 1.8), C(12, 6, 1.8), C(6, 12, 1.8), L(5.7, 4.5, 10.3, 5.6), L(4.6, 5.7, 5.5, 10.3), L(7.3, 10.8, 10.8, 7.3)]
_CUP = [L(2.5, 6, 11.5, 6), L(2.5, 6, 2.5, 9.5), L(11.5, 6, 11.5, 9.5), A(7, 9.5, 4.5, 0, 180), A(12, 8.2, 2, -90, 90), L(5, 1.8, 5, 3.6), L(8.5, 1.8, 8.5, 3.6)]
_GEM = [LC(4.5, 2.5, 11.5, 2.5, 14.5, 6, 8, 14, 1.5, 6), L(1.5, 6, 14.5, 6), L(6, 6, 8, 14, 10, 6)]
_CONTAINER = [R(2, 8.5, 3.4, 3.4, 0.3), R(6.3, 8.5, 3.4, 3.4, 0.3), R(10.6, 8.5, 3.4, 3.4, 0.3), R(6.3, 4.2, 3.4, 3.4, 0.3), L(1.5, 14, 14.5, 14)]
_LAW = [L(8, 2, 8, 13.5), L(4.5, 13.5, 11.5, 13.5), L(3, 4.5, 13, 4.5), L(1.2, 9, 3, 4.5, 4.8, 9), A(3, 9, 1.8, 0, 180), L(11.2, 9, 13, 4.5, 14.8, 9), A(13, 9, 1.8, 0, 180)]
_GLOBE = [_RING, L(1.75, 8, 14.25, 8), A(12.5, 8, 7.7, 125.7, 234.3), A(3.5, 8, 7.7, -54.3, 54.3)]
_CLOCK = [_RING, L(8, 4.5, 8, 8, 10.5, 9.5)]
_ROCKET = [LC(8, 1.5, 11, 5, 11, 10.5, 5, 10.5, 5, 5), C(8, 6, 1.1), L(5, 8, 2.8, 11.5, 5, 10.5), L(11, 8, 13.2, 11.5, 11, 10.5), L(8, 12.2, 8, 14.5)]
_BOOK = [L(8, 4, 8, 14), L(8, 4, 6, 2.8, 2, 2.8, 2, 12.5, 6, 12.5, 8, 14, 10, 12.5, 14, 12.5, 14, 2.8, 10, 2.8, 8, 4)]
_IMAGE = [_FRAME, C(5.2, 6, 1.3), L(1.8, 12, 6, 8.2, 8.5, 10.7, 10.5, 8.8, 14.2, 12.3)]
_NOTE = LC(2.5, 2.5, 13.5, 2.5, 13.5, 10, 10, 13.5, 2.5, 13.5)
_HISTORY = [A(8, 8, 5.7, -60, 240), L(1.6, 5.6, 3.2, 7.9, 5.6, 6.4), L(8, 5, 8, 8, 10.2, 9.4)]
_LAYERS = [LC(8, 2, 14.5, 5.5, 8, 9, 1.5, 5.5), L(1.5, 8.5, 8, 12, 14.5, 8.5), L(1.5, 11.5, 8, 15, 14.5, 11.5)]
_MAIL = [R(1.5, 3, 13, 10, 1), L(1.5, 4, 8, 9, 14.5, 4)]
_KEY = [C(5.2, 10.8, 2.7), L(7.2, 8.8, 13.5, 2.5), L(10.8, 5.2, 12.6, 7), L(12.6, 3.4, 14, 4.8)]
_HEART = LC(8, 13.5, 2.5, 8, 2.5, 5.5, 4.5, 3.5, 6.5, 3.5, 8, 5.2, 9.5, 3.5, 11.5, 3.5, 13.5, 5.5, 13.5, 8)
_TAG = [LC(2.5, 2.5, 8, 2.5, 14, 8.5, 8.5, 14, 2.5, 8), D(5.5, 5.5, 1)]
_FILTER = LC(2, 3, 14, 3, 9.5, 8.5, 9.5, 13, 6.5, 11.5, 6.5, 8.5)
_ZAP = LC(9, 1.5, 3.5, 9, 7.5, 9, 7, 14.5, 12.5, 7, 8.5, 7)
_PLUG = [L(5.5, 1.5, 5.5, 5), L(10.5, 1.5, 10.5, 5), LC(3.5, 5, 12.5, 5, 12.5, 8, 10, 10.5, 6, 10.5, 3.5, 8), L(8, 10.5, 8, 14.5)]
_SERVER = [R(2, 2, 12, 5, 1), R(2, 9, 12, 5, 1), D(4.5, 4.5, 0.7), D(4.5, 11.5, 0.7)]
_BARS3 = [L(2.5, 4, 13.5, 4), L(2.5, 8, 13.5, 8), L(2.5, 12, 13.5, 12)]
_VIDEO = [R(1.5, 3.5, 9.5, 9, 1.2), LC(11, 7, 14.5, 4.8, 14.5, 11.2, 11, 9)]
_CHART = [L(2.5, 2, 2.5, 13.5, 14, 13.5), L(5.5, 11, 5.5, 8), L(8.5, 11, 8.5, 5), L(11.5, 11, 11.5, 7)]
_CHIP = [R(4, 4, 8, 8, 1), R(6.5, 6.5, 3, 3, 0.3), [L(x, 1.5, x, 4) for x in (6, 10)], [L(x, 12, x, 14.5) for x in (6, 10)], [L(1.5, y, 4, y) for y in (6, 10)], [L(12, y, 14.5, y) for y in (6, 10)]]
_SHAPES = [C(5.3, 10.7, 3.3), R(8.5, 2, 5.5, 5.5, 0.6), LC(11.3, 9.5, 14.5, 14.2, 8.1, 14.2)]
_TABLE = [R(1.5, 2.5, 13, 11, 1), L(1.5, 6, 14.5, 6), L(6, 2.5, 6, 13.5), L(1.5, 9.75, 14.5, 9.75)]
_HIER = [R(6, 1.5, 4, 3.5, 0.6), R(1.5, 11, 4, 3.5, 0.6), R(10.5, 11, 4, 3.5, 0.6), L(8, 5, 8, 8), L(3.5, 11, 3.5, 8, 12.5, 8, 12.5, 11)]
_COPY = [R(5.5, 5.5, 8.5, 8.5, 1.2), L(10.5, 5.5, 10.5, 2.5, 2.5, 2.5, 2.5, 10.5, 5.5, 10.5)]
_STACKFRAME = (2.5, 5, 9.5, 5, 13.5, 8, 9.5, 11, 2.5, 11)
_MIC = [R(5.5, 1.5, 5, 8, 2.5), A(8, 7.5, 4.5, 0, 180), L(8, 12, 8, 14.5), L(5.5, 14.5, 10.5, 14.5)]

G.update({
    # documents and folders
    "file": _DOC,
    "file-text": [_DOC, L(6, 8, 10, 8), L(6, 10.5, 10, 10.5)],
    "file-code": [_DOC, L(7, 7.5, 5.5, 9.5, 7, 11.5), L(9, 7.5, 10.5, 9.5, 9, 11.5)],
    "file-binary": [_DOC, L(6.3, 8, 6.3, 12), R(8.2, 8, 2.3, 4, 1.1)],
    "file-media": [_DOC, C(6.8, 8, 1), L(5, 12.5, 7.5, 10, 9, 11.5, 11, 9.5)],
    "file-zip": [_DOC, L(7.2, 6.5, 8.8, 6.5), L(7.2, 8.5, 8.8, 8.5), L(7.2, 10.5, 8.8, 10.5)],
    "file-add": [L(8, 1.5, 3.5, 1.5, 3.5, 14.5, 12.5, 14.5, 12.5, 8.5), L(12, 1.5, 12, 6.5), L(9.5, 4, 14.5, 4)],
    "file-link": [_DOC, L(6, 12, 6, 10, 10, 10), L(8.5, 8.2, 10.3, 10, 8.5, 11.8)],
    "files": [LC(5.5, 5, 10, 5, 13, 8, 13, 14.5, 5.5, 14.5), L(5.5, 11.5, 2.5, 11.5, 2.5, 1.5, 7.5, 1.5, 10, 4, 10, 5)],
    "folder": _FOLDER,
    "folder-opened": _FOLDER_OPEN,
    "folder-add": [L(9, 5, 7.5, 5, 6, 3.5, 1.5, 3.5, 1.5, 12.5, 14.5, 12.5, 14.5, 8.5), L(12.5, 2, 12.5, 7), L(10, 4.5, 15, 4.5)],
    "folder-root": [_FOLDER, C(8, 8.8, 1.7)],
    "folder-root-opened": [_FOLDER_OPEN, C(8.2, 9.8, 1.5)],
    "folder-active": [_FOLDER, D(8, 8.8, 1.7)],
    "folder-link": [_FOLDER, L(5.5, 8.8, 10, 8.8), L(8.4, 7.2, 10.1, 8.8, 8.4, 10.4)],
    "folder-library": [_FOLDER, L(5.5, 7.5, 5.5, 10.5), L(8, 7.5, 8, 10.5), L(10.5, 7.5, 10.5, 10.5)],
    # arrows and chevrons
    "arrow-right": _ARROW_R, "arrow-down": rot(_ARROW_R, 1), "arrow-left": rot(_ARROW_R, 2), "arrow-up": rot(_ARROW_R, 3),
    "arrow-small-right": _ARROW_SR,
    "arrow-both": [L(2.5, 8, 13.5, 8), L(5.5, 5, 2.5, 8, 5.5, 11), L(10.5, 5, 13.5, 8, 10.5, 11)],
    "arrow-swap": [L(2.5, 5.5, 13, 5.5), L(10.5, 3, 13, 5.5, 10.5, 8), L(13.5, 10.5, 3, 10.5), L(5.5, 8, 3, 10.5, 5.5, 13)],
    "arrow-small-down": rot(_ARROW_SR, 1), "arrow-small-left": rot(_ARROW_SR, 2), "arrow-small-up": rot(_ARROW_SR, 3),
    "arrow-circle-right": _ARROW_CR, "arrow-circle-down": rot(_ARROW_CR, 1), "arrow-circle-left": rot(_ARROW_CR, 2), "arrow-circle-up": rot(_ARROW_CR, 3),
    "chevron-right": _CHEV_R, "chevron-down": rot(_CHEV_R, 1), "chevron-left": rot(_CHEV_R, 2), "chevron-up": rot(_CHEV_R, 3),
    "triangle-right": _TRI_R, "triangle-down": rot(_TRI_R, 1), "triangle-left": rot(_TRI_R, 2), "triangle-up": rot(_TRI_R, 3),
    "fold": [L(5, 2.5, 8, 5.5, 11, 2.5), L(5, 13.5, 8, 10.5, 11, 13.5), L(3, 8, 13, 8)],
    "unfold": [L(5, 5.5, 8, 2.5, 11, 5.5), L(5, 10.5, 8, 13.5, 11, 10.5), L(3, 8, 13, 8)],
    "fold-down": [L(3, 4, 13, 4), L(4.5, 8, 8, 11.5, 11.5, 8)],
    "fold-up": [L(3, 12, 13, 12), L(4.5, 8, 8, 4.5, 11.5, 8)],
    "move": [L(8, 2, 8, 14), L(2, 8, 14, 8), L(6.3, 3.7, 8, 2, 9.7, 3.7), L(6.3, 12.3, 8, 14, 9.7, 12.3), L(3.7, 6.3, 2, 8, 3.7, 9.7), L(12.3, 6.3, 14, 8, 12.3, 9.7)],
    "screen-full": [L(2.5, 6, 2.5, 2.5, 6, 2.5), L(10, 2.5, 13.5, 2.5, 13.5, 6), L(13.5, 10, 13.5, 13.5, 10, 13.5), L(6, 13.5, 2.5, 13.5, 2.5, 10)],
    "screen-normal": [L(6, 2.5, 6, 6, 2.5, 6), L(10, 2.5, 10, 6, 13.5, 6), L(13.5, 10, 10, 10, 10, 13.5), L(2.5, 10, 6, 10, 6, 13.5)],
    "export": [L(8, 10, 8, 2), L(5, 5, 8, 2, 11, 5), L(3, 8.5, 3, 13.5, 13, 13.5, 13, 8.5)],
    "download": [L(8, 2, 8, 10), L(5, 7, 8, 10, 11, 7), L(2.5, 11, 2.5, 13.5, 13.5, 13.5, 13.5, 11)],
    "sign-in": [L(2, 8, 9.5, 8), L(6.5, 5, 9.5, 8, 6.5, 11), L(9, 2.5, 13.5, 2.5, 13.5, 13.5, 9, 13.5)],
    "sign-out": [L(6.5, 2.5, 2.5, 2.5, 2.5, 13.5, 6.5, 13.5), L(6.5, 8, 14, 8), L(11, 5, 14, 8, 11, 11)],
    "reply": _REPLY, "forward": mx(_REPLY),
    "discard": _UNDO, "redo": mx(_UNDO),
    "newline": [L(13, 3.5, 13, 9, 3.5, 9), L(6.5, 6, 3.5, 9, 6.5, 12)],
    "no-newline": [L(13, 3.5, 13, 9, 3.5, 9), L(6.5, 6, 3.5, 9, 6.5, 12), L(3, 3, 13, 13)],
    "word-wrap": [L(2.5, 4, 13.5, 4), L(2.5, 8, 11, 8), A(11, 10, 2, -90, 90), L(11, 12, 8.5, 12), L(10, 10.5, 8.5, 12, 10, 13.5), L(2.5, 12, 6, 12)],
    "whitespace": [L(3, 10.5, 3, 13, 13, 13, 13, 10.5)],
    "indent": [L(2.5, 3.5, 13.5, 3.5), L(8, 8, 13.5, 8), L(2.5, 12.5, 13.5, 12.5), L(2.5, 6, 5, 8, 2.5, 10)],
    "keyboard-tab": [L(2.5, 8, 11, 8), L(8, 5, 11, 8, 8, 11), L(13.5, 4, 13.5, 12)],
    "call-incoming": [L(13, 3, 5, 11), L(5, 5.5, 5, 11, 10.5, 11)],
    "call-outgoing": [L(3, 13, 11, 5), L(5.5, 5, 11, 5, 11, 10.5)],
    "link-external": [L(9, 2.5, 13.5, 2.5, 13.5, 7), L(13.5, 2.5, 7.5, 8.5), L(6.5, 4, 2.5, 4, 2.5, 13.5, 12, 13.5, 12, 9.5)],
    "merge": [L(3, 3, 8, 8, 13, 3), L(8, 8, 8, 13.5)],
    # basic actions and status
    "add": _PLUS, "remove": L(3, 8, 13, 8), "close": _CLOSE, "check": _CHECK,
    "add-small": tf(_PLUS, 0.65), "remove-small": L(4.75, 8, 11.25, 8), "close-small": tf(_CLOSE, 0.7),
    "important": [L(8, 2.5, 8, 9.5, w=1.8), D(8, 12.8, 1.2)],
    "check-all": [L(1.5, 8.5, 4.5, 11.5, 10, 5), L(7.5, 11.5, 14.5, 4.5)],
    "circle-outline": C(8, 8, 5), "circle-filled": D(8, 8, 5), "circle-large-outline": _RING, "circle-large-filled": D(8, 8, 6.7),
    "circle-small": D(8, 8, 2.6), "primitive-square": F(4, 4, 8, 8, 1),
    "circle-slash": [_RING, L(3.7, 3.7, 12.3, 12.3)],
    "error": [_RING, L(5.7, 5.7, 10.3, 10.3), L(10.3, 5.7, 5.7, 10.3)],
    "info": [_RING, L(8, 7.5, 8, 11.5), D(8, 5, 0.9)],
    "issues": [_RING, L(8, 4.5, 8, 8.8), D(8, 11.2, 0.9)],
    "issue-opened": [_RING, D(8, 8, 1.6)],
    "question": [_RING, A(8, 6.6, 2, 190, 450), L(8, 8.6, 8, 9.4), D(8, 11.6, 0.85)],
    "pass": [_RING, L(5.2, 8.2, 7.2, 10.2, 10.8, 6)],
    "warning": [LC(8, 2, 14.5, 13.5, 1.5, 13.5), L(8, 6.5, 8, 9.8), D(8, 11.7, 0.8)],
    "report": [_OCT, L(8, 4.6, 8, 8.8), D(8, 11.2, 0.9)],
    "verified": [_OCT, L(5.2, 8.2, 7.2, 10.2, 10.8, 6)],
    "unverified": [_OCT, A(8, 6.6, 2, 190, 450), L(8, 8.6, 8, 9.4), D(8, 11.6, 0.85)],
    "stop": R(3.5, 3.5, 9, 9, 1),
    "stop-circle": [_RING, F(5.75, 5.75, 4.5, 4.5, 0.6)],
    "record": [_RING, D(8, 8, 3)],
    "play": _PLAY,
    "play-circle": [_RING, P(6.5, 5.2, 11, 8, 6.5, 10.8)],
    "run-all": [LC(2, 3.5, 8, 8, 2, 12.5), LC(8, 3.5, 14, 8, 8, 12.5)],
    "run-above": [L(2.5, 2.5, 13.5, 2.5), LC(5, 5.5, 12, 10, 5, 14.5)],
    "run-below": [L(2.5, 13.5, 13.5, 13.5), LC(5, 1.5, 12, 6, 5, 10.5)],
    "run-debug": [LC(2.5, 2.5, 9.5, 7, 2.5, 11.5), tf(_BUG, 0.5, 3.8, 3.6, w=1.0)],
    "search": _SEARCH,
    "zoom-in": [_SEARCH, L(7, 5, 7, 9), L(5, 7, 9, 7)],
    "zoom-out": [_SEARCH, L(5, 7, 9, 7)],
    "search-stop": [_SEARCH, F(5.4, 5.4, 3.2, 3.2, 0.4)],
    "search-sparkle": [tf(_SEARCH, 0.85, -1.2, 1.2), tf(_SPARK_S, 0.42, 4.3, -4.3, w=1.0)],
    "refresh": _REFRESH,
    "sync": [A(8, 8, 5.2, 200, 330), L(13.4, 2.6, 12.6, 5.5, 9.7, 4.9), A(8, 8, 5.2, 20, 150), L(2.6, 13.4, 3.4, 10.5, 6.3, 11.1)],
    "sync-ignored": [A(8, 8, 5.2, 200, 330), L(13.4, 2.6, 12.6, 5.5, 9.7, 4.9), A(8, 8, 5.2, 20, 150), L(2.6, 13.4, 3.4, 10.5, 6.3, 11.1), L(2.5, 2.5, 13.5, 13.5)],
    "loading": A(8, 8, 5.5, -90, 180),
    "history": _HISTORY, "clock": _CLOCK,
    "ellipsis": [D(3.5, 8, 1.2), D(8, 8, 1.2), D(12.5, 8, 1.2)],
    "kebab-vertical": [D(8, 3.5, 1.2), D(8, 8, 1.2), D(8, 12.5, 1.2)],
    "gripper": [D(6, 4, 1), D(10, 4, 1), D(6, 8, 1), D(10, 8, 1), D(6, 12, 1), D(10, 12, 1)],
    "grabber": [L(3, 6, 13, 6), L(3, 10, 13, 10)],
    "filter": _FILTER, "filter-filled": P(2, 3, 14, 3, 9.5, 8.5, 9.5, 13, 6.5, 11.5, 6.5, 8.5),
    "clear-all": [L(2.5, 3.5, 9.5, 3.5), L(2.5, 7.5, 7, 7.5), L(2.5, 11.5, 6, 11.5), L(9, 8.5, 13.5, 13), L(13.5, 8.5, 9, 13)],
    "close-all": [L(5, 5, 12.5, 12.5), L(12.5, 5, 5, 12.5), L(2.5, 10, 2.5, 2.5, 10, 2.5)],
    "collapse-all": [R(4.5, 4.5, 9, 9, 1), L(2.5, 11, 2.5, 2.5, 11, 2.5), L(6.8, 9, 11.2, 9)],
    "expand-all": [R(4.5, 4.5, 9, 9, 1), L(2.5, 11, 2.5, 2.5, 11, 2.5), L(6.8, 9, 11.2, 9), L(9, 6.8, 9, 11.2)],
    "save": _SAVE,
    "save-all": [tf(_SAVE, 0.82, 1.2, 1.2), L(2, 11, 2, 2, 11, 2)],
    "save-as": [L(13.5, 7, 13.5, 5, 11, 2.5, 2.5, 2.5, 2.5, 13.5, 6.5, 13.5), L(5, 2.5, 5, 6, 10, 6, 10, 2.5), LC(8.5, 14, 9, 12, 13, 8, 14.5, 9.5, 10.5, 13.5)],
    "edit": _PENCIL, "trash": _TRASH, "copy": _COPY,
    "edit-sparkle": [tf(_PENCIL, 0.85, -1.2, 1.2), tf(_SPARK_S, 0.42, 4.3, -4.3, w=1.0)],
    "clippy": [R(3, 3, 10, 11.5, 1.2), R(5.75, 1.5, 4.5, 3, 0.8)],
    "pin": _PIN,
    "pinned": [L(8, 10.5, 8, 14.5), P(5.5, 2, 10.5, 2, 10, 6.5, 12, 10.5, 4, 10.5, 6, 6.5), LC(5.5, 2, 10.5, 2, 10, 6.5, 12, 10.5, 4, 10.5, 6, 6.5)],
    "pinned-dirty": [tf(_PIN, 0.85, -1, 1), D(12.5, 3.5, 2)],
    "unpin": [_PIN, L(2.5, 2.5, 13.5, 13.5)],
    "lock": _LOCK,
    "unlock": [R(3.5, 7, 9, 7, 1.2), A(8, 5.5, 3, 180, 360), L(5, 5.5, 5, 7), D(8, 10.5, 1)],
    "key": _KEY,
    "shield": _SHIELD,
    "shield-check": [_SHIELD, L(5.5, 8, 7.3, 9.8, 10.6, 5.8)],
    "shield-x": [_SHIELD, L(6, 6, 10, 10), L(10, 6, 6, 10)],
    "shield-question": [_SHIELD, A(8, 6.4, 1.7, 190, 450), D(8, 10.8, 0.8)],
    "eye": [_EYE, D(8, 8, 2)],
    "eye-closed": [A(8, 3.5, 7.9, 34.7, 145.3), L(8, 11.4, 8, 13.5), L(4.6, 10.6, 3.6, 12.4), L(11.4, 10.6, 12.4, 12.4)],
    "lightbulb": _BULB,
    "lightbulb-sparkle": [tf(_BULB, 0.85, -1.2, 1), tf(_SPARK_S, 0.42, 4.2, -4.2, w=1.0)],
    "star-empty": LC(*_STAR), "star-full": P(*_STAR),
    "star-half": [LC(*_STAR), P(*(_STAR[:2] + _STAR[10:]))],
    "heart": _HEART, "heart-filled": P(8, 13.5, 2.5, 8, 2.5, 5.5, 4.5, 3.5, 6.5, 3.5, 8, 5.2, 9.5, 3.5, 11.5, 3.5, 13.5, 5.5, 13.5, 8),
    "tag": _TAG,
    "bookmark": LC(4, 2, 12, 2, 12, 14, 8, 10.5, 4, 14),
    "flag": [L(3.5, 2, 3.5, 14.5), LC(3.5, 2.5, 12.5, 2.5, 10.5, 5.75, 12.5, 9, 3.5, 9)],
    "milestone": [L(8, 1.5, 8, 14.5), LC(3, 3.5, 11.5, 3.5, 13.5, 5.75, 11.5, 8, 3, 8)],
    "location": [A(8, 6.5, 4.5, 150, 390), L(4.1, 8.75, 8, 14.5, 11.9, 8.75), D(8, 6.5, 1.5)],
    "target": [_RING, C(8, 8, 2.8), D(8, 8, 0.7)],
    "compass": [_RING, LC(10.5, 5.5, 9, 9, 5.5, 10.5, 7, 7)],
    "zap": _ZAP,
    "flame": LC(8, 1.5, 11.5, 6, 12.5, 9.5, 10.8, 13, 8, 14.5, 5.2, 13, 3.5, 9.5, 5.5, 6.5, 6.5, 8.5),
    "rocket": _ROCKET,
    "sparkle": [_SPARKLE, L(12.5, 1.5, 12.5, 5.5), L(10.5, 3.5, 14.5, 3.5)],
    "wand": [L(2.5, 13.5, 9.5, 6.5), tf(_SPARK_S, 0.5, 3.5, -3.5, w=1.1)],
    "send": [LC(2, 2.5, 14.5, 8, 2, 13.5, 4, 8), L(4, 8, 9, 8)],
    "percentage": [L(12.5, 3.5, 3.5, 12.5), C(4.5, 4.5, 1.6), C(11.5, 11.5, 1.6)],
    "cursor": LC(3.5, 2, 12.5, 8, 8.5, 9, 7, 13.5),
    # people, communication
    "account": _ACCOUNT,
    "person-add": [C(6.5, 5.5, 2.75), A(6.5, 15.2, 6, 205, 335), L(12.5, 3, 12.5, 8), L(10, 5.5, 15, 5.5)],
    "organization": [C(5.5, 5.5, 2.3), A(5.5, 14.5, 4.8, 200, 340), C(11.4, 6, 1.9), A(11.6, 13.8, 3.6, 235, 340)],
    "bell": _BELL,
    "bell-dot": [_BELL, D(12, 3.5, 2.1)],
    "bell-slash": [_BELL, L(2.5, 2.5, 13.5, 13.5)],
    "comment": _COMMENT,
    "comment-add": [_COMMENT, L(8, 4.5, 8, 9), L(5.75, 6.75, 10.25, 6.75)],
    "comment-dot": [_COMMENT, D(8, 6.75, 1.5)],
    "comment-sparkle": [_COMMENT, tf(_SPARK_S, 0.4, 0, -1.25, w=1.0)],
    "comment-discussion": [LC(1.5, 2, 10.5, 2, 10.5, 8, 5.5, 8, 3.5, 10, 3.5, 8, 1.5, 8), L(12.5, 6, 14.5, 6, 14.5, 12, 12.5, 12, 12.5, 14, 10.5, 12, 7, 12, 7, 10)],
    "mail": _MAIL,
    "mail-read": [LC(1.5, 6.5, 8, 2, 14.5, 6.5, 14.5, 13.5, 1.5, 13.5), L(1.5, 6.5, 8, 10.5, 14.5, 6.5)],
    "mention": [C(8, 8, 2.3), L(10.3, 5.5, 10.3, 9), A(12.15, 9, 1.85, 0, 180), L(14, 9, 14, 8), A(8, 8, 6, 45, 360)],
    "megaphone": [LC(2, 6.5, 5.5, 6.5, 12.5, 3, 12.5, 13, 5.5, 9.5, 2, 9.5), L(4.5, 9.5, 5.5, 13.5, 7.5, 13.5, 6.8, 9.8)],
    "broadcast": [D(8, 8, 1.3), A(8, 8, 3.6, -50, 50), A(8, 8, 3.6, 130, 230), A(8, 8, 6.3, -50, 50), A(8, 8, 6.3, 130, 230)],
    "rss": [D(3.5, 12.5, 1.4), A(3, 13, 5, 270, 360), A(3, 13, 9.5, 270, 360)],
    "smiley": [_RING, D(5.8, 6.3, 0.9), D(10.2, 6.3, 0.9), A(8, 8, 3.5, 30, 150)],
    "thumbsup": _THUMB, "thumbsdown": my(_THUMB),
    "mute": [_SPEAKER, L(10.5, 6, 14, 10), L(14, 6, 10.5, 10)],
    "unmute": [_SPEAKER, A(8.5, 8, 3, -45, 45), A(8.5, 8, 5.5, -45, 45)],
    "mic": _MIC,
    "mic-off": [_MIC, L(2.5, 2.5, 13.5, 13.5)],
    "robot": _ROBOT,
    # objects
    "gear": _GEAR,
    "settings": [L(2.5, 5, 13.5, 5), L(2.5, 11, 13.5, 11), D(5.5, 5, 1.9), D(10.5, 11, 1.9)],
    "wrench": _WRENCH,
    "tools": [tf(_WRENCH, 0.9, 0.8, 0), L(2.5, 2.5, 7, 7), L(2.5, 2.5, 4.5, 2.5)],
    "home": [L(2, 8, 8, 2.5, 14, 8), L(3.5, 7, 3.5, 13.5, 12.5, 13.5, 12.5, 7), L(6.5, 13.5, 6.5, 9.5, 9.5, 9.5, 9.5, 13.5)],
    "cloud": _CLOUD,
    "cloud-download": [tf(_CLOUD, 1, 0, -2.5), L(8, 8.5, 8, 14), L(5.8, 11.8, 8, 14, 10.2, 11.8)],
    "cloud-upload": [tf(_CLOUD, 1, 0, -2.5), L(8, 14.2, 8, 8.8), L(5.8, 11, 8, 8.8, 10.2, 11)],
    "globe": _GLOBE,
    "link": [R(1.5, 5.5, 7.5, 5, 2.5), R(7, 5.5, 7.5, 5, 2.5)],
    "book": _BOOK,
    "library": [L(3, 2.5, 3, 13.5), L(6.5, 2.5, 6.5, 13.5), L(9.5, 3, 13, 13.5)],
    "notebook": [R(3.5, 1.5, 10, 13, 1.2), L(6.5, 1.5, 6.5, 14.5), L(2, 5, 4.5, 5), L(2, 8, 4.5, 8), L(2, 11, 4.5, 11)],
    "note": [_NOTE, L(13.5, 10, 10, 10, 10, 13.5)],
    "calendar": [R(2, 3, 12, 11, 1.2), L(2, 6.5, 14, 6.5), L(5, 1.5, 5, 4), L(11, 1.5, 11, 4)],
    "inbox": [L(2, 9, 5.5, 9, 6.5, 11, 9.5, 11, 10.5, 9, 14, 9), LC(2, 9, 4, 3, 12, 3, 14, 9, 14, 13, 2, 13)],
    "archive": [R(1.5, 2.5, 13, 3.5, 0.6), L(2.5, 6, 2.5, 13.5, 13.5, 13.5, 13.5, 6), L(6.5, 9, 9.5, 9)],
    "briefcase": [R(1.5, 5, 13, 8.5, 1.2), L(5.5, 5, 5.5, 3, 10.5, 3, 10.5, 5), L(1.5, 9, 14.5, 9)],
    "gift": [R(2, 5.5, 12, 3, 0.5), L(3, 8.5, 3, 14, 13, 14, 13, 8.5), L(8, 5.5, 8, 14), C(6, 3.8, 1.5), C(10, 3.8, 1.5)],
    "credit-card": [R(1.5, 3.5, 13, 9, 1.2), L(1.5, 6.5, 14.5, 6.5), L(4, 10, 7, 10)],
    "keyboard": [R(1, 4, 14, 8.5, 1.2), D(4, 7, 0.65), D(6.7, 7, 0.65), D(9.3, 7, 0.65), D(12, 7, 0.65), L(5, 10, 11, 10)],
    "device-mobile": [R(4, 1.5, 8, 13, 1.5), L(7, 12, 9, 12)],
    "device-desktop": _DESKTOP,
    "vm-active": [_DESKTOP, D(8, 6.75, 2)],
    "vm-connect": [_DESKTOP, L(5, 6.75, 11, 6.75), L(9, 4.75, 11, 6.75, 9, 8.75)],
    "vm-running": [_DESKTOP, P(6.5, 4.5, 10.3, 6.75, 6.5, 9)],
    "device-camera": [R(1.5, 4.5, 13, 9, 1.2), C(8, 9, 2.5), L(5.5, 4.5, 6.5, 2.8, 9.5, 2.8, 10.5, 4.5)],
    "video": _VIDEO,
    "server": _SERVER,
    "chip": _CHIP,
    "circuit-board": [R(2, 2, 12, 12, 1.2), C(5.5, 5.5, 1.2), L(6.7, 5.5, 10.5, 5.5, 10.5, 9.3), C(10.5, 10.5, 1.2), L(5.5, 6.7, 5.5, 14)],
    "plug": _PLUG,
    "plug-off": [_PLUG, L(2.5, 2.5, 13.5, 13.5)],
    "magnet": [A(8, 8, 4.5, 180, 360), L(3.5, 8, 3.5, 13.5), L(12.5, 8, 12.5, 13.5), L(2, 11, 5, 11), L(11, 11, 14, 11)],
    "paintcan": [LC(3.5, 5, 12.5, 5, 11.5, 14, 4.5, 14), A(8, 5, 4.5, 180, 360), L(3.9, 8.5, 12.1, 8.5)],
    "color-mode": [_RING, SEC(8, 8, 6.25, -90, 90)],
    "palette": [_RING, D(5.3, 6.2, 1), D(8.4, 4.6, 1), D(11, 6.8, 1), D(5.6, 10, 1)],
    "package": _PACKAGE,
    "beaker": _BEAKER,
    "law": _LAW,
    "mortar-board": [LC(8, 3, 15, 6.5, 8, 10, 1, 6.5), L(4, 8.5, 4, 11.5, 8, 13.5, 12, 11.5, 12, 8.5), L(15, 6.5, 15, 10.5)],
    "ruby": _GEM,
    "coffee": _CUP,
    "map": [LC(1.5, 3.5, 5.5, 2, 10.5, 4, 14.5, 2.5, 14.5, 12.5, 10.5, 14, 5.5, 12, 1.5, 13.5), L(5.5, 2, 5.5, 12), L(10.5, 4, 10.5, 14)],
    "layers": _LAYERS,
    "music": [L(6, 12, 6, 3.5, 12.5, 2.2, 12.5, 10.5), D(4.3, 12, 1.9), D(10.8, 10.5, 1.9), L(6, 6, 12.5, 4.7)],
    "image": _IMAGE,
    "telescope": [L(2.5, 9, 11.5, 4.5), L(3.5, 11, 12.5, 6.5), L(11.5, 4.5, 12.5, 6.5), L(2.5, 9, 3.5, 11), L(8, 9, 5.5, 14.5), L(8, 9, 10.5, 14.5)],
    # git
    "git-branch": _GIT,
    "git-commit": [C(8, 8, 2.75), L(1.5, 8, 5.25, 8), L(10.75, 8, 14.5, 8)],
    "git-merge": [C(4.5, 3.5, 1.6), C(4.5, 12.5, 1.6), C(11.5, 9, 1.6), L(4.5, 5.1, 4.5, 10.9), L(4.8, 5.3, 7, 9, 9.9, 9)],
    "git-pull-request": _PR,
    "git-pull-request-create": [C(4, 3.5, 1.6), C(4, 12.5, 1.6), L(4, 5.1, 4, 10.9), L(11.5, 8.5, 11.5, 14), L(8.75, 11.25, 14.25, 11.25), L(11.5, 6, 11.5, 5.5, 10.5, 4, 8, 4)],
    "git-pull-request-closed": [C(4, 3.5, 1.6), C(4, 12.5, 1.6), L(4, 5.1, 4, 10.9), C(12, 12.5, 1.6), L(12, 10.9, 12, 7.5), L(10, 2, 14, 6), L(14, 2, 10, 6)],
    "repo-forked": [C(4.5, 3.5, 1.6), C(11.5, 3.5, 1.6), C(8, 12.5, 1.6), L(4.5, 5.1, 4.5, 6.5, 8, 9, 8, 10.9), L(11.5, 5.1, 11.5, 6.5, 8, 9)],
    "repo": [R(3, 1.5, 10, 13, 1.2), L(3, 10.5, 13, 10.5), L(6, 4.5, 6, 7.5)],
    "repo-push": [L(8, 14, 8, 5), L(4.5, 8.5, 8, 5, 11.5, 8.5), L(3, 2.5, 13, 2.5)],
    "repo-pull": [L(3, 2.5, 13, 2.5), L(8, 5, 8, 14), L(4.5, 10.5, 8, 14, 11.5, 10.5)],
    "repo-force-push": [L(3, 2.5, 13, 2.5), L(4.5, 8.5, 8, 5, 11.5, 8.5), L(4.5, 12.5, 8, 9, 11.5, 12.5)],
    "diff": [L(8, 2, 8, 8), L(5, 5, 11, 5), L(5, 12, 11, 12)],
    "diff-added": [R(2, 2, 12, 12, 1.5), L(8, 5, 8, 11), L(5, 8, 11, 8)],
    "diff-removed": [R(2, 2, 12, 12, 1.5), L(5, 8, 11, 8)],
    "diff-modified": [R(2, 2, 12, 12, 1.5), D(8, 8, 1.7)],
    "diff-renamed": [R(2, 2, 12, 12, 1.5), L(5, 8, 11, 8), L(8.6, 5.6, 11, 8, 8.6, 10.4)],
    "diff-ignored": [R(2, 2, 12, 12, 1.5), L(5.5, 10.5, 10.5, 5.5)],
    "remote": [L(2.5, 2.5, 6.5, 6.5, 2.5, 10.5), L(13.5, 5.5, 9.5, 9.5, 13.5, 13.5)],
    # debug
    "bug": _BUG,
    "debug-pause": [L(5.5, 3, 5.5, 13, w=1.7), L(10.5, 3, 10.5, 13, w=1.7)],
    "debug-continue": [L(3.5, 3, 3.5, 13), LC(6.5, 3, 13.5, 8, 6.5, 13)],
    "debug-reverse-continue": mx([L(3.5, 3, 3.5, 13), LC(6.5, 3, 13.5, 8, 6.5, 13)]),
    "debug-step-over": _STEP_OVER, "debug-step-back": mx(_STEP_OVER),
    "debug-step-into": [L(8, 2, 8, 9), L(5, 6, 8, 9, 11, 6), D(8, 12.5, 1.4)],
    "debug-step-out": [L(8, 9, 8, 2), L(5, 5, 8, 2, 11, 5), D(8, 12.5, 1.4)],
    "debug-restart": [_REFRESH, D(8, 8, 1.6)],
    "debug-console": [_FRAME, L(4.5, 6, 7, 8, 4.5, 10), D(10.3, 9.8, 1.2)],
    "breakpoint": D(8, 8, 4.6),
    "breakpoint-unverified": C(8, 8, 4.2),
    "breakpoint-conditional": [D(8, 8, 4.8), CUT(L(5.8, 6.9, 10.2, 6.9, w=1.1)), CUT(L(5.8, 9.1, 10.2, 9.1, w=1.1))],
    "breakpoint-conditional-unverified": [C(8, 8, 4.4), L(6, 7, 10, 7, w=1), L(6, 9, 10, 9, w=1)],
    "breakpoint-data": P(*ngon(8, 8, 5.2, 6, 0)),
    "breakpoint-data-unverified": LC(*ngon(8, 8, 4.8, 6, 0)),
    "breakpoint-function": P(8, 3, 13.5, 12.5, 2.5, 12.5),
    "breakpoint-function-unverified": LC(8, 3.5, 13, 12, 3, 12),
    "breakpoint-log": P(8, 2.5, 13.5, 8, 8, 13.5, 2.5, 8),
    "breakpoint-log-unverified": LC(8, 3, 13, 8, 8, 13, 3, 8),
    "breakpoint-unsupported": [D(8, 8, 4.8), CUT(L(8, 5.4, 8, 8.4, w=1.2)), CUT(D(8, 10.5, 0.75))],
    "breakpoints-activate": [D(5.5, 8, 3.6), L(9.5, 8.5, 11.3, 10.3, 14.5, 6.2)],
    "debug-stackframe": LC(*_STACKFRAME),
    "debug-stackframe-active": P(*_STACKFRAME),
    "debug-stackframe-dot": [LC(*_STACKFRAME), D(7.2, 8, 1.3)],
    # layout
    "window": [_FRAME, L(1.5, 5.5, 14.5, 5.5)],
    "window-active": [_FRAME, L(1.5, 5.5, 14.5, 5.5), D(8, 9.5, 1.7)],
    "browser": [_FRAME, L(1.5, 5.5, 14.5, 5.5), D(3.6, 4, 0.6), D(5.5, 4, 0.6)],
    "split-horizontal": [_FRAME, L(8, 2.5, 8, 13.5)],
    "split-vertical": [_FRAME, L(1.5, 8, 14.5, 8)],
    "layout": [_FRAME, L(8, 2.5, 8, 13.5), L(8, 8, 14.5, 8)],
    "layout-sidebar-left": [_FRAME, L(5.5, 2.5, 5.5, 13.5)],
    "layout-sidebar-right": [_FRAME, L(10.5, 2.5, 10.5, 13.5)],
    "layout-sidebar-left-off": [_FRAME, L(5.5, 2.5, 5.5, 13.5, w=0.7)],
    "layout-sidebar-right-off": [_FRAME, L(10.5, 2.5, 10.5, 13.5, w=0.7)],
    "layout-panel": [_FRAME, L(1.5, 9.5, 14.5, 9.5)],
    "layout-panel-off": [_FRAME, L(1.5, 9.5, 14.5, 9.5, w=0.7)],
    "layout-activitybar-left": [_FRAME, L(4.5, 2.5, 4.5, 13.5), D(3, 5, 0.6), D(3, 7.2, 0.6)],
    "layout-activitybar-right": mx([_FRAME, L(4.5, 2.5, 4.5, 13.5), D(3, 5, 0.6), D(3, 7.2, 0.6)]),
    "layout-statusbar": [_FRAME, L(1.5, 11, 14.5, 11)],
    "layout-menubar": [_FRAME, L(1.5, 5, 14.5, 5), L(3.5, 8, 9, 8)],
    "layout-centered": [_FRAME, L(5, 2.5, 5, 13.5), L(11, 2.5, 11, 13.5)],
    "multiple-windows": [R(4.5, 2.5, 10, 8, 1), L(11.5, 10.5, 11.5, 13.5, 1.5, 13.5, 1.5, 5.5, 4.5, 5.5)],
    "chrome-maximize": R(3, 3, 10, 10, 0.6),
    "chrome-restore": [R(3, 5, 8, 8, 0.5), L(5.5, 5, 5.5, 3, 13, 3, 13, 10.5, 11, 10.5)],
    "open-preview": [_FRAME, L(8, 2.5, 8, 13.5), C(11.2, 7.6, 1.5), L(12.3, 8.7, 13.2, 9.8, w=1.0)],
    "dashboard": [R(2, 2, 5, 7, 0.8), R(9, 2, 5, 4, 0.8), R(2, 11, 5, 3, 0.8), R(9, 8, 5, 6, 0.8)],
    "table": _TABLE,
    "output": [_FRAME, L(4, 6, 12, 6), L(4, 8.5, 10, 8.5), L(4, 11, 11, 11)],
    "project": [_FRAME, L(5, 5.5, 5, 10.5), L(8, 5.5, 8, 8.5), L(11, 5.5, 11, 9.5)],
    "terminal": _TERMINAL,
    "prompt": [L(2.5, 4, 7.5, 8, 2.5, 12), L(8.5, 12.5, 13.5, 12.5)],
    "extensions": [LC(2, 8, 7.5, 8, 7.5, 13.5, 2, 13.5), LC(7.5, 8, 13, 8, 13, 13.5, 7.5, 13.5), LC(2, 2.5, 7.5, 2.5, 7.5, 8, 2, 8), LC(11.3, 1.7, 14.3, 4.7, 11.3, 7.7, 8.3, 4.7)],
    "versions": [R(6, 3, 8.5, 10, 1), L(3.8, 4.5, 3.8, 11.5), L(1.6, 6, 1.6, 10)],
    # lists and text
    "three-bars": _BARS3,
    "list-unordered": [[D(3, y, 1.05) for y in (4, 8, 12)], [L(6, y, 13.5, y) for y in (4, 8, 12)]],
    "list-ordered": [[L(2.2, y, 3.8, y, w=1.0) for y in (4, 8, 12)], [L(6, y, 13.5, y) for y in (4, 8, 12)]],
    "list-tree": [L(2.5, 3.5, 13.5, 3.5), L(3, 6, 3, 12.5, 5, 12.5), L(3, 8, 5, 8), L(7, 8, 13.5, 8), L(7, 12.5, 13.5, 12.5)],
    "list-selection": [L(2.5, 4, 13.5, 4), L(2.5, 8, 8, 8), L(2.5, 12, 6.5, 12), L(9, 11.5, 10.8, 13.3, 14, 9.5)],
    "list-filter": [L(2, 4.5, 14, 4.5), L(4, 8, 12, 8), L(6, 11.5, 10, 11.5)],
    "sort-precedence": [L(2.5, 4, 9, 4), L(2.5, 8, 7, 8), L(2.5, 12, 5, 12), L(12, 3, 12, 13), L(9.8, 10.8, 12, 13, 14.2, 10.8)],
    "checklist": [L(2, 4, 3.2, 5.2, 5.3, 2.8), L(7.5, 4, 13.5, 4), L(2, 10.5, 3.2, 11.7, 5.3, 9.3), L(7.5, 10.5, 13.5, 10.5)],
    "references": [L(9.5, 4.5, 13.5, 4.5), L(9.5, 8, 13.5, 8), L(9.5, 11.5, 13.5, 11.5), L(2.5, 8, 6.5, 8), L(4.5, 6, 6.5, 8, 4.5, 10)],
    "type-hierarchy": _HIER,
    "type-hierarchy-sub": [R(6, 1.5, 4, 3.5, 0.6), R(6, 11, 4, 3.5, 0.6), L(8, 5, 8, 11), L(6.3, 8.8, 8, 10.6, 9.7, 8.8)],
    "type-hierarchy-super": [R(6, 1.5, 4, 3.5, 0.6), R(6, 11, 4, 3.5, 0.6), L(8, 5.4, 8, 11), L(6.3, 7.2, 8, 5.4, 9.7, 7.2)],
    "graph": _CHART,
    "graph-line": [L(2.5, 2, 2.5, 13.5, 14, 13.5), L(4.5, 10.5, 7, 7.5, 9, 9.5, 13, 4.5)],
    "graph-scatter": [L(2.5, 2, 2.5, 13.5, 14, 13.5), D(5.5, 10, 1), D(8, 6.5, 1), D(10.5, 9, 1), D(12.5, 4, 1)],
    "pie-chart": [_RING, L(8, 1.75, 8, 8, 13.4, 11.1)],
    "pulse": L(1.5, 8, 4.5, 8, 6.5, 3, 9.5, 13, 11.5, 8, 14.5, 8),
    "regex": [D(4, 12, 1.3), L(10, 2.5, 10, 9.5), L(7, 4.2, 13, 7.8), L(13, 4.2, 7, 7.8)],
    "case-sensitive": [mono("A", 1.45, 5, 8.3, 1.3), C(11.6, 10.3, 2), L(13.6, 8.2, 13.6, 12.4)],
    "whole-word": [mono("AB", 0.95, 8, 6.6, 1.2), L(1.5, 11.5, 1.5, 13.8, 14.5, 13.8, 14.5, 11.5)],
    "preserve-case": mono("AB"),
    "replace": [R(1.5, 5.5, 4.5, 5, 0.6), L(7.1, 8, 9.7, 8, w=1.0), L(8.6, 6.8, 9.8, 8, 8.6, 9.2, w=1.0), F(10.5, 5, 4.5, 6, 0.8)],
    "replace-all": [R(1.5, 2.5, 4, 4, 0.6), F(10.5, 2, 4.5, 5, 0.8), L(7, 4.5, 9.5, 4.5, w=1.0), R(1.5, 9.5, 4, 4, 0.6), F(10.5, 9, 4.5, 5, 0.8), L(7, 11.5, 9.5, 11.5, w=1.0)],
    "text-size": [mono("A", 1.6, 5.4, 8, 1.4), mono("A", 0.85, 12, 10.4, 1.1)],
    "bold": mono("B", 1.7, w=2.0),
    "italic": [L(9.5, 3, 6.5, 13), L(7.5, 3, 11.5, 3), L(4.5, 13, 8.5, 13)],
    "strikethrough": [mono("S", 1.6), L(2, 8, 14, 8, w=1.0)],
    "quote": [F(2.5, 8, 3.8, 3.8, 0.6), L(2.9, 8.5, 2.9, 6.5, 5, 4.4), F(9, 8, 3.8, 3.8, 0.6), L(9.4, 8.5, 9.4, 6.5, 11.5, 4.4)],
    "horizontal-rule": [L(2, 8, 14, 8), L(5, 4.5, 11, 4.5, w=0.9), L(5, 11.5, 11, 11.5, w=0.9)],
    "symbol-number": mono("#", 1.7, w=1.4),
    "symbol-string": mono("ABC"),
    "symbol-key": mono("AB", 1.05, 8, 6.4, 1.2) + [L(2, 12.8, 14, 12.8)],
    # code symbols
    "braces": [_BRACES_L, mx(_BRACES_L)],
    "brackets": [_BRACKET_L, mx(_BRACKET_L)],
    "angle": [_ANGLE_L, mx(_ANGLE_L)],
    "code": [_ANGLE_L, mx(_ANGLE_L), L(9.3, 3, 6.7, 13)],
    "variable": [_BRACKET_L, mx(_BRACKET_L), D(8, 8, 1.7)],
    "variable-group": [_BRACKET_L, mx(_BRACKET_L), D(8, 5.6, 1.2), D(8, 10.4, 1.2)],
    "symbol-class": [LC(8, 1.8, 14.2, 8, 8, 14.2, 1.8, 8), D(8, 8, 1.6)],
    "symbol-interface": [C(11, 8, 3), L(2, 8, 8, 8)],
    "symbol-struct": [R(2.5, 2.5, 11, 4, 0.8), R(2.5, 9.5, 4.5, 4, 0.8), R(9, 9.5, 4.5, 4, 0.8)],
    "symbol-enum": [R(2, 3, 12, 10, 1.2), L(5, 6.5, 11, 6.5), L(5, 9.5, 9, 9.5)],
    "symbol-enum-member": [R(2, 3, 12, 10, 1.2), L(5, 8, 11, 8)],
    "symbol-constant": [R(2, 4.5, 12, 7, 1.2), L(5, 7, 11, 7), L(5, 9, 11, 9)],
    "symbol-field": [LC(8, 3.5, 13, 6, 13, 10.5, 8, 13, 3, 10.5, 3, 6), L(3, 6, 8, 8.5, 13, 6)],
    "symbol-boolean": [R(1.5, 4.5, 13, 7, 3.5), D(5.2, 8, 1.8)],
    "symbol-operator": [L(2.5, 5, 6.5, 5), L(4.5, 3, 4.5, 7), L(9.5, 5, 13.5, 5), L(3, 10, 6, 13), L(6, 10, 3, 13), L(9.5, 10.4, 13.5, 10.4), L(9.5, 12.8, 13.5, 12.8)],
    "symbol-parameter": [A(10.5, 8, 7, 140, 220), A(5.5, 8, 7, -40, 40), D(8, 8, 1.4)],
    "symbol-type-parameter": [L(4.5, 4.5, 1.5, 8, 4.5, 11.5), L(11.5, 4.5, 14.5, 8, 11.5, 11.5), L(6, 6, 10, 6), L(8, 6, 8, 10.5)],
    "symbol-keyword": [R(1.5, 4, 13, 8, 1.2), L(4.5, 8, 11.5, 8)],
    "symbol-ruler": [R(1.5, 5.5, 13, 5, 0.8), L(4.5, 5.5, 4.5, 7.5, w=1), L(8, 5.5, 8, 8.2, w=1), L(11.5, 5.5, 11.5, 7.5, w=1)],
    "symbol-misc": [LC(8, 3, 13, 8, 8, 13, 3, 8)],
    "selection": [L(2.5, 5.5, 2.5, 2.5, 5.5, 2.5), L(10.5, 2.5, 13.5, 2.5, 13.5, 5.5), L(13.5, 10.5, 13.5, 13.5, 10.5, 13.5), L(5.5, 13.5, 2.5, 13.5, 2.5, 10.5), L(7, 2.5, 9, 2.5), L(7, 13.5, 9, 13.5), L(2.5, 7, 2.5, 9), L(13.5, 7, 13.5, 9)],
    # file-icon specific
    "markdown": [R(1, 3.5, 14, 9, 1.2), L(3.5, 10.3, 3.5, 5.8, 5.5, 8.2, 7.5, 5.8, 7.5, 10.3, w=1.1), L(11, 5.8, 11, 10.2, w=1.1), L(9.3, 8.6, 11, 10.3, 12.7, 8.6, w=1.1)],
    "yaml": [L(2.5, 3.5, 8.5, 3.5), L(5.5, 8, 13.5, 8), L(5.5, 12.5, 11, 12.5), D(3, 8, 1), D(3, 12.5, 1)],
    "toml": [_BRACKET_L, mx(_BRACKET_L), L(6, 5.5, 10, 5.5), L(8, 5.5, 8, 10.8)],
    "hash": mono("#", 1.75, w=1.5),
    "database": _DB,
    "font": [mono("A", 1.6, 6.2, 7.4, 1.5), L(2, 14, 14, 14, w=1.0), L(11.2, 5, 14.2, 5, w=1.1), L(12.7, 5, 12.7, 11.5, w=1.1)],
    "zip": [R(2.5, 1.5, 11, 13, 1.2), L(7, 3.5, 9, 3.5), L(7, 5.7, 9, 5.7), L(7, 7.9, 9, 7.9), R(6.8, 9.8, 2.4, 2.6, 0.4)],
    "disc": [_RING, C(8, 8, 1.7)],
    "certificate": [C(8, 6.3, 4.2), D(8, 6.3, 1.3), L(5.6, 9.8, 4.8, 14.5, 8, 12.8, 11.2, 14.5, 10.4, 9.8)],
    "container": _CONTAINER,
    "shapes": _SHAPES,
    "slides": [R(1.5, 2.5, 13, 8, 0.8), L(8, 10.5, 8, 12), L(5, 14.5, 8, 12, 11, 14.5), L(5, 8, 7, 6, 9, 7.5, 11.5, 5)],
    "hexagon": LC(*ngon(8, 8, 6.4, 6, -90)),
    "nodes": _NODES,
    "subtitles": [_FRAME, L(4, 8, 7, 8), L(9, 8, 12, 8), L(4, 10.8, 10, 10.8)],
    "app": [R(2, 2, 5, 5, 1), R(9, 2, 5, 5, 1), R(2, 9, 5, 5, 1), R(9, 9, 5, 5, 1)],
    "plist": [L(2.5, 3.5, 6, 3.5), L(8, 3.5, 13.5, 3.5), L(2.5, 8, 6, 8), L(8, 8, 13.5, 8), L(2.5, 12.5, 6, 12.5), L(8, 12.5, 13.5, 12.5)],
})

# ---------------------------------------------------------------------------
# File icons: name -> (glyph key or "=MONOGRAM", colour role)
# ---------------------------------------------------------------------------

FILE_ICONS: dict[str, tuple[str, str]] = {
    "file": ("file", "neutral"), "text": ("file-text", "neutral"), "document": ("file-text", "blue"),
    "log": ("output", "neutral"), "binary": ("file-binary", "neutral"), "library": ("chip", "blue"),
    # languages
    "swift": ("=SW", "orange"), "swift-package": ("package", "orange"), "dart": ("=DT", "cyan"), "dart-misc": ("=DT", "blue"),
    "kotlin": ("=KT", "magenta"), "python": ("=PY", "blue"), "python-misc": ("=PY", "yellow"),
    "javascript": ("=JS", "yellow"), "typescript": ("=TS", "blue"), "typescript-def": ("=TS", "cyan"),
    "react": ("=JSX", "cyan"), "react-ts": ("=TSX", "blue"), "c": ("=C", "blue"), "cpp": ("=C++", "blue"),
    "header": ("=H", "magenta"), "hpp": ("=H+", "magenta"), "csharp": ("=C#", "green"), "objc": ("=OC", "orange"),
    "objcpp": ("=MM", "orange"), "java": ("coffee", "red"), "java-class": ("coffee", "neutral"), "jar": ("coffee", "orange"),
    "go": ("=GO", "cyan"), "go-misc": ("=GO", "pink"), "rust": ("=RS", "orange"), "rust-misc": ("package", "red"),
    "ruby": ("ruby", "red"), "php": ("=PHP", "magenta"), "php-misc": ("package", "magenta"), "lua": ("=LUA", "blue"),
    "r": ("=R", "blue"), "perl": ("=PL", "cyan"), "scala": ("=SC", "red"), "haskell": ("=HS", "magenta"),
    "elixir": ("=EX", "magenta"), "erlang": ("=ERL", "red"), "clojure": ("=CLJ", "green"), "fsharp": ("=F#", "cyan"),
    "vb": ("=VB", "blue"), "groovy": ("=GV", "cyan"), "julia": ("=JL", "magenta"), "zig": ("=ZIG", "orange"),
    "nim": ("=NIM", "yellow"), "ocaml": ("=ML", "orange"), "dlang": ("=D", "red"), "pascal": ("=PAS", "blue"),
    "fortran": ("=F", "magenta"), "cobol": ("=COB", "blue"), "asm": ("=ASM", "red"), "matlab": ("=MAT", "orange"),
    "vue": ("=VUE", "green"), "svelte": ("=SV", "orange"), "astro": ("=AST", "magenta"), "solidity": ("=SOL", "neutral"),
    "arkts": ("=ETS", "red"), "wasm": ("=WA", "magenta"), "tex": ("=TEX", "green"), "typst": ("=TYP", "cyan"),
    "elm": ("=ELM", "cyan"), "crystal": ("=CR", "neutral"), "lisp": ("symbol-parameter", "magenta"), "gdscript": ("=GD", "blue"),
    "applescript": ("=AS", "neutral"), "qsharp": ("=Q#", "magenta"), "hdl": ("circuit-board", "green"), "cuda": ("=CU", "green"),
    "shell": ("prompt", "green"), "powershell": ("prompt", "blue"), "batch": ("prompt", "cyan"), "console": ("terminal", "neutral"),
    # web and markup
    "html": ("angle", "orange"), "css": ("hash", "blue"), "sass": ("hash", "pink"), "less": ("hash", "magenta"),
    "stylus": ("hash", "green"), "xml": ("code", "green"), "xaml": ("code", "blue"), "svg": ("shapes", "yellow"),
    "template": ("code", "orange"), "razor": ("mention", "magenta"), "graphql": ("hexagon", "pink"),
    "proto": ("=PB", "cyan"), "http": ("send", "blue"),
    # data and config
    "json": ("braces", "yellow"), "tsconfig": ("braces", "blue"), "yaml": ("yaml", "magenta"), "toml": ("toml", "orange"),
    "settings": ("settings", "neutral"), "env": ("settings", "yellow"), "editorconfig": ("gear", "neutral"),
    "plist": ("plist", "blue"), "markdown": ("markdown", "blue"), "mdx": ("markdown", "yellow"),
    "pdf": ("=PDF", "red"), "word": ("file-text", "blue"), "table": ("table", "green"), "slides": ("slides", "orange"),
    "notebook": ("notebook", "orange"), "database": ("database", "yellow"), "sql": ("database", "pink"),
    "data": ("database", "cyan"), "diff": ("diff", "green"),
    # media
    "image": ("image", "cyan"), "design": ("shapes", "pink"), "audio": ("music", "pink"), "video": ("video", "orange"),
    "subtitles": ("subtitles", "neutral"), "font": ("font", "red"), "3d": ("package", "blue"), "shader": ("layers", "magenta"),
    # archives and binaries
    "archive": ("zip", "yellow"), "package": ("package", "orange"), "mobile-app": ("device-mobile", "green"),
    "disc": ("disc", "cyan"),
    # security
    "lock": ("lock", "yellow"), "key": ("key", "yellow"), "certificate": ("certificate", "green"),
    "signature": ("verified", "cyan"), "checksum": ("pass", "green"), "shield": ("shield", "blue"),
    # tooling
    "git": ("git-branch", "red"), "docker": ("container", "blue"), "makefile": ("tools", "orange"),
    "gradle": ("tools", "cyan"), "nodejs": ("hexagon", "green"), "lint": ("check-all", "magenta"),
    "format": ("indent", "pink"), "ci": ("play-circle", "orange"), "cloud": ("cloud", "blue"),
    "terraform": ("=TF", "magenta"), "nix": ("=NIX", "blue"), "kubernetes": ("=K8S", "blue"),
    "xcode": ("=XC", "blue"), "visualstudio": ("=VS", "magenta"), "idea": ("=IJ", "pink"), "vscode": ("code", "blue"),
    "ui": ("window", "orange"), "i18n": ("globe", "cyan"), "android": ("device-mobile", "green"),
    "test": ("beaker", "green"), "release": ("rocket", "orange"), "version": ("tag", "cyan"),
    "brew": ("coffee", "yellow"), "palette": ("palette", "accent"),
    # project documents
    "readme": ("book", "blue"), "license": ("law", "yellow"), "notice": ("info", "orange"),
    "changelog": ("history", "green"), "todo": ("checklist", "blue"), "roadmap": ("map", "green"),
    "contributing": ("heart", "pink"), "authors": ("organization", "cyan"), "security": ("shield-check", "red"),
    # agents
    "agent": ("robot", "accent"), "skill": ("zap", "yellow"), "mcp": ("plug", "accent"),
    "spec": ("checklist", "accent"), "memory": ("chip", "accent"), "graphify": ("nodes", "cyan"),
    # misc
    "link": ("link", "blue"), "torrent": ("magnet", "red"), "calendar": ("calendar", "red"),
    "contact": ("account", "blue"), "mail": ("mail", "blue"), "location": ("location", "red"),
    "temp": ("clock", "neutral"), "backup": ("history", "neutral"), "system": ("eye-closed", "neutral"),
    "robots": ("robot", "neutral"), "sitemap": ("type-hierarchy", "green"), "favicon": ("star-empty", "yellow"),
}

FILE_EXTENSIONS: dict[str, str] = {
    "swift": "swift swiftinterface", "dart": "dart", "kotlin": "kt kts ktm",
    "python": "py pyi pyw pyx pxd pyz", "javascript": "js mjs cjs", "typescript": "ts mts cts",
    "typescript-def": "d.ts d.mts d.cts", "react": "jsx", "react-ts": "tsx", "c": "c i",
    "cpp": "cpp cc cxx c++ cp ino ixx cppm", "header": "h", "hpp": "hpp hh hxx h++ tcc inl ipp",
    "csharp": "cs csx", "objc": "m", "objcpp": "mm", "java": "java jsp jav", "java-class": "class",
    "jar": "jar war ear", "go": "go", "rust": "rs", "ruby": "rb erb gemspec rake",
    "php": "php phtml php3 php4 php5 phps", "lua": "lua luau", "r": "r rmd rdata rds", "perl": "pl pm pod t",
    "scala": "scala sc sbt", "haskell": "hs lhs cabal", "elixir": "ex exs eex heex leex", "erlang": "erl hrl",
    "clojure": "clj cljs cljc edn", "fsharp": "fs fsx fsi fsproj", "vb": "vb vbs vbproj bas",
    "groovy": "groovy gvy", "julia": "jl", "zig": "zig zon", "nim": "nim nims nimble", "ocaml": "ml mli",
    "dlang": "d di", "pascal": "pas pp dpr lpr", "fortran": "f f90 f95 f03 f08 for", "cobol": "cob cbl cpy",
    "asm": "asm s nasm", "matlab": "mat mlx", "vue": "vue", "svelte": "svelte", "astro": "astro",
    "solidity": "sol", "arkts": "ets", "wasm": "wasm wat", "tex": "tex sty cls bib ltx dtx", "typst": "typ",
    "elm": "elm", "crystal": "cr", "lisp": "lisp lsp el scm ss rkt", "gdscript": "gd",
    "applescript": "applescript scpt scptd", "qsharp": "qs", "hdl": "sv svh vhdl", "cuda": "cu cuh",
    "shell": "sh bash zsh fish ksh csh tcsh command tool awk sed bashrc zshrc zprofile bash_profile profile zshenv",
    "powershell": "ps1 psm1 psd1 ps1xml", "batch": "bat cmd", "console": "terminal",
    "html": "html htm xhtml shtml hta", "css": "css pcss postcss", "sass": "scss sass", "less": "less",
    "stylus": "styl", "xml": "xml xsd xsl xslt dtd rss atom opml wsdl manifest appxmanifest", "xaml": "xaml axaml", "svg": "svg svgz",
    "template": "tmpl tpl template mustache hbs handlebars ejs njk jinja jinja2 j2 liquid twig pug jade haml slim blade.php",
    "razor": "razor cshtml vbhtml", "graphql": "graphql gql", "proto": "proto", "http": "http rest",
    "json": "json jsonc json5 jsonl ndjson hjson webmanifest har map", "yaml": "yaml yml", "toml": "toml",
    "settings": "ini cfg conf config properties prefs cnf inf reg desktop service htaccess ppd rc", "env": "env envrc",
    "editorconfig": "editorconfig", "plist": "plist",
    "markdown": "md markdown mdown mkd", "mdx": "mdx", "text": "txt text", "document": "rst adoc asciidoc org rtf",
    "log": "log out err", "pdf": "pdf", "word": "doc docx docm dot dotx odt pages",
    "table": "csv tsv psv xls xlsx xlsm xlsb ods numbers", "slides": "ppt pptx pps ppsx odp", "notebook": "ipynb",
    "image": "png jpg jpeg jpe jfif gif bmp tif tiff webp avif heic heif ico icns cur psd psb xcf raw cr2 nef arw dng tga exr hdr jxl pcx ppm pgm pbm eps ai",
    "design": "fig sketch xd afdesign afphoto drawio excalidraw",
    "audio": "mp3 wav flac ogg oga opus m4a aac wma aiff aif mid midi caf amr m4b m4r weba ape alac",
    "video": "mp4 m4v mov mkv avi webm wmv flv mpg mpeg 3gp ogv m2ts vob",
    "subtitles": "srt vtt sub ass ssa lrc", "font": "ttf otf woff woff2 eot ttc pfb pfm fon",
    "3d": "obj fbx stl gltf glb blend dae 3ds usd usda usdc usdz ply step stp iges",
    "shader": "glsl vert frag geom comp tesc tese hlsl fx metal wgsl shader cg",
    "archive": "zip 7z rar tar gz tgz bz2 tbz tbz2 xz txz zst lz lz4 lzma lzh z cab arj cpio xar wim squashfs split br",
    "package": "deb rpm pkg msi msix appx nupkg nuspec snap flatpak appimage whl egg gem crate vsix xpi crx",
    "mobile-app": "apk aab ipa xapk", "disc": "iso dmg img vhd vhdx vmdk qcow2 udf toast",
    "binary": "bin dat o a lib exe app elf pdb swiftmodule swiftdoc pyc pyo pyd dex hex rom nib car dsym",
    "library": "dll so dylib jnilib framework",
    "database": "db sqlite sqlite3 db3 mdb accdb realm mdf ldf frm ibd dbf",
    "sql": "sql psql pgsql mysql plsql ddl dml prisma", "data": "parquet avro arrow feather orc h5 hdf5 npy npz pkl pickle sav joblib",
    "git": "gitignore gitattributes gitmodules gitkeep gitconfig mailmap", "diff": "diff patch rej",
    "docker": "dockerfile dockerignore containerfile", "lock": "lock lockb",
    "key": "key pem pub ppk asc gpg pgp keystore jks p8 credentials",
    "certificate": "cer crt der p12 pfx p7b csr mobileprovision provisionprofile cert",
    "signature": "sig sign minisig", "checksum": "sha1 sha256 sha512 md5 sum checksum",
    "shield": "entitlements xcprivacy mobileconfig", "license": "lic", "tsconfig": "tsbuildinfo",
    "i18n": "strings stringsdict xcstrings xliff xlf po pot mo arb resx resw ftl l10n.php",
    "xcode": "xcconfig xcscheme pbxproj xcworkspacedata xcuserstate xcsettings xctestplan xcbkptlist xcfilelist",
    "ui": "storyboard xib ui glade qml fxml",
    "visualstudio": "sln slnx csproj props targets pubxml vcxproj vcproj suo dotsettings ruleset",
    "gradle": "gradle", "idea": "iml ipr iws", "terraform": "tf tfvars tfstate hcl", "nix": "nix",
    "test": "test.js test.ts test.jsx test.tsx test.mjs test.cjs spec.js spec.ts spec.jsx spec.tsx spec.mjs test.dart test.py",
    "link": "url webloc lnk", "torrent": "torrent", "calendar": "ics", "contact": "vcf", "mail": "eml msg mbox",
    "location": "gpx kml kmz geojson", "temp": "tmp temp cache swp swo", "backup": "bak old orig backup",
    "graphify": "graphifyrc graphifyignore graphify_root graphify_version",
    "vscode": "code-workspace code-snippets vscodeignore", "makefile": "mk mak cmake ninja",
    "nodejs": "npmrc nvmrc npmignore node-version",
    "lint": "eslintrc eslintignore pylintrc flake8 stylelintrc hintrc", "format": "prettierrc prettierignore clang-format swiftformat",
    "version": "tool-versions swift-version ruby-version java-version python-version xcode-version",
}

FILE_NAMES: dict[str, str] = {
    "readme": "README README.md README.txt README.rst",
    "license": "LICENSE LICENSE.txt LICENSE.md LICENCE LICENCE.txt LICENCE.md COPYING COPYING.txt LICENSE-MIT LICENSE-APACHE UNLICENSE COPYRIGHT EULA.txt PATENTS",
    "notice": "NOTICE NOTICE.txt NOTICE.md THIRD_PARTY_NOTICES THIRD-PARTY-NOTICES.txt ThirdPartyNotices.txt",
    "changelog": "CHANGELOG CHANGELOG.md CHANGELOG.txt CHANGES CHANGES.md HISTORY.md RELEASES.md RELEASE_NOTES.md NEWS NEWS.md",
    "todo": "TODO TODO.md TODO.txt tasks.md",
    "roadmap": "ROADMAP.md roadmap.md",
    "contributing": "CONTRIBUTING CONTRIBUTING.md CODE_OF_CONDUCT.md GOVERNANCE.md SUPPORT.md",
    "authors": "AUTHORS AUTHORS.md AUTHORS.txt CONTRIBUTORS CONTRIBUTORS.md MAINTAINERS CODEOWNERS humans.txt CREDITS CREDITS.md",
    "security": "SECURITY SECURITY.md SECURITY.txt",
    "agent": "AGENTS.md AGENT.md CLAUDE.md CLAUDE.local.md GEMINI.md .cursorrules .windsurfrules .clinerules copilot-instructions.md llms.txt llms-full.txt .claudeignore .cursorignore .geminiignore",
    "skill": "SKILL.md",
    "mcp": ".mcp.json mcp.json",
    "spec": "spec.md plan.md constitution.md checklist.md user_rejected_spec.md",
    "memory": "MEMORY.md reflexion_memory_log.md symbolic_memory_graph.md",
    "graphify": "GRAPH_REPORT.md code_graph_wiki.md",
    "docker": "Dockerfile Containerfile docker-compose.yml docker-compose.yaml docker-compose.override.yml compose.yml compose.yaml",
    "makefile": "Makefile GNUmakefile CMakeLists.txt Justfile Taskfile.yml Rakefile meson.build BUILD BUILD.bazel WORKSPACE SConstruct",
    "nodejs": "package.json",
    "lock": "package-lock.json yarn.lock pnpm-lock.yaml Package.resolved Podfile.lock Gemfile.lock composer.lock Cargo.lock poetry.lock Pipfile.lock uv.lock pubspec.lock flake.lock packages.lock.json gradle.lockfile go.sum mix.lock Brewfile.lock.json",
    "tsconfig": "tsconfig.json jsconfig.json tsconfig.base.json tsconfig.build.json tsconfig.app.json tsconfig.node.json",
    "lint": ".eslintrc.js .eslintrc.cjs .eslintrc.json .eslintrc.yml eslint.config.js eslint.config.mjs eslint.config.ts .swiftlint.yml .markdownlint.json .markdownlint.yaml ruff.toml .rubocop.yml analysis_options.yaml detekt.yml biome.json .clang-tidy phpstan.neon phpcs.xml",
    "format": ".prettierrc.json .prettierrc.js .prettierrc.yml prettier.config.js .swift-format rustfmt.toml .rustfmt.toml .style.yapf",
    "env": ".env.local .env.development .env.production .env.test .env.example .env.sample .env.staging",
    "swift-package": "Package.swift",
    "python-misc": "requirements.txt requirements-dev.txt pyproject.toml Pipfile setup.py setup.cfg tox.ini MANIFEST.in conftest.py pytest.ini environment.yml",
    "dart-misc": "pubspec.yaml pubspec_overrides.yaml .metadata .flutter-plugins .flutter-plugins-dependencies l10n.yaml",
    "gradle": "build.gradle.kts settings.gradle.kts gradle.properties gradlew gradlew.bat gradle-wrapper.properties gradle-wrapper.jar libs.versions.toml local.properties pom.xml mvnw mvnw.cmd",
    "rust-misc": "Cargo.toml rust-toolchain rust-toolchain.toml",
    "go-misc": "go.mod go.work",
    "ruby": "Gemfile Podfile Fastfile Appfile Vagrantfile Guardfile Dangerfile",
    "php-misc": "composer.json phpunit.xml phpunit.xml.dist",
    "android": "AndroidManifest.xml proguard-rules.pro",
    "visualstudio": "Directory.Build.props Directory.Packages.props nuget.config global.json",
    "settings": "launchSettings.json appsettings.json appsettings.Development.json Procfile .tmux.conf .vimrc .wgetrc .curlrc .inputrc",
    "vscode": "settings.json launch.json tasks.json extensions.json keybindings.json",
    "ci": ".gitlab-ci.yml Jenkinsfile azure-pipelines.yml .travis.yml bitbucket-pipelines.yml .drone.yml appveyor.yml codemagic.yaml cloudbuild.yaml dependabot.yml renovate.json",
    "cloud": "vercel.json netlify.toml firebase.json .firebaserc wrangler.toml fly.toml render.yaml app.yaml serverless.yml",
    "robots": "robots.txt", "sitemap": "sitemap.xml", "favicon": "favicon.ico favicon.png favicon.svg",
    "system": ".DS_Store Thumbs.db desktop.ini .localized",
    "key": "known_hosts authorized_keys id_rsa id_ed25519 id_rsa.pub id_ed25519.pub",
    "release": "release.sh package.sh build_app.sh deploy.sh publish.sh install.sh Yayimla.command Paketle.command",
    "version": "VERSION version.txt .version",
    "brew": "Brewfile",
    "shell": "postinstall preinstall postflight preflight",
    "signature": "CodeResources",
    "checksum": "SHA256SUMS SHA512SUMS MD5SUMS",
    "palette": "palettes.json theme.json",
    "git": ".git-blame-ignore-revs",
    "plist": "Info.plist",
}

LANGUAGE_IDS: dict[str, str] = {
    "swift": "swift", "dart": "dart", "kotlin": "kotlin", "python": "python", "javascript": "javascript",
    "typescript": "typescript", "react": "javascriptreact", "react-ts": "typescriptreact", "c": "c",
    "cpp": "cpp cuda-cpp", "csharp": "csharp", "objc": "objective-c", "objcpp": "objective-cpp", "java": "java",
    "go": "go", "rust": "rust", "ruby": "ruby", "php": "php", "lua": "lua", "r": "r", "perl": "perl perl6 raku",
    "shell": "shellscript", "batch": "bat", "powershell": "powershell", "html": "html", "css": "css",
    "sass": "scss sass", "less": "less", "xml": "xml xsl", "json": "json jsonc jsonl", "yaml": "yaml",
    "toml": "toml", "settings": "ini properties", "env": "dotenv", "markdown": "markdown", "text": "plaintext",
    "log": "log", "sql": "sql", "docker": "dockerfile dockercompose", "makefile": "makefile",
    "git": "git-commit git-rebase ignore", "diff": "diff", "tex": "latex tex bibtex", "vue": "vue",
    "svelte": "svelte", "astro": "astro", "graphql": "graphql", "proto": "proto3", "terraform": "terraform",
    "groovy": "groovy", "fsharp": "fsharp", "vb": "vb", "clojure": "clojure", "haskell": "haskell",
    "elixir": "elixir", "erlang": "erlang", "julia": "julia", "scala": "scala", "razor": "razor aspnetcorerazor",
    "notebook": "jupyter", "arkts": "ets", "applescript": "applescript", "agent": "instructions",
    "skill": "skill", "template": "jinja handlebars pug twig",
}

# Folder icons: name -> (emblem glyph, colour role, folder names)
FOLDER_ICONS: dict[str, tuple[str, str, str]] = {
    "src": ("code", "green", "src source sources srcs"),
    "lib": ("library", "yellow", "lib libs library libraries vendor vendors third_party thirdparty external deps dependencies"),
    "packages": ("package", "orange", "packages pkg package node_modules bower_components .pub-cache pods carthage"),
    "test": ("beaker", "cyan", "test tests __tests__ spec specs uitests unittests e2e integration testing testdata"),
    "docs": ("book", "blue", "docs doc documentation wiki guides manual references"),
    "scripts": ("prompt", "green", "scripts script bin tools tool tooling cmd cli commands"),
    "build": ("gear", "orange", "build dist out output target obj .build deriveddata artifacts publish .next .nuxt .output"),
    "config": ("settings", "cyan", "config configs configuration settings conf .config etc preferences properties"),
    "assets": ("shapes", "yellow", "assets resources res static public media assets.xcassets"),
    "images": ("image", "magenta", "images img imgs icons icon screenshots pictures photos art logos documenticons appicon.appiconset drawable drawable-mdpi drawable-hdpi drawable-xhdpi drawable-xxhdpi drawable-xxxhdpi mipmap-mdpi mipmap-hdpi mipmap-xhdpi mipmap-xxhdpi mipmap-xxxhdpi mipmap-anydpi-v26"),
    "fonts": ("font", "red", "fonts font"),
    "audio": ("music", "pink", "audio sounds sound music sfx"),
    "video": ("video", "orange", "video videos movies"),
    "git": ("git-branch", "red", ".git"),
    "github": ("git-pull-request", "neutral", ".github .gitlab .gitea .forgejo"),
    "workflows": ("play-circle", "orange", "workflows ci .circleci .buildkite pipelines"),
    "vscode": ("code", "blue", ".vscode .vscode-test .idea .zed .fleet"),
    "agents": ("robot", "accent", ".agents agents .claude .gemini .cursor .codex .copilot .windsurf .cline .opencode .aider"),
    "skills": ("zap", "yellow", "skills skill"),
    "rules": ("law", "yellow", "rules policies policy"),
    "context": ("layers", "accent", "context contexts"),
    "prompts": ("comment", "accent", "prompts prompt instructions"),
    "specs": ("checklist", "accent", ".specify specifications plans"),
    "memory": ("chip", "accent", "memory memories"),
    "templates": ("note", "orange", "templates template presets scaffolds snippets"),
    "graphify": ("nodes", "cyan", "graphify-out graphify graph graphs"),
    "cache": ("clock", "neutral", "cache .cache __pycache__ .pytest_cache .mypy_cache .ruff_cache .gradle .kotlin .dart_tool tmp temp .tmp .temp"),
    "venv": ("package", "blue", ".venv venv env .env virtualenv site-packages"),
    "views": ("window", "orange", "views view screens screen pages page layouts layout ui"),
    "components": ("app", "orange", "components component widgets widget controls elements"),
    "models": ("symbol-struct", "blue", "models model entities entity domain types schemas schema dto"),
    "services": ("cloud", "blue", "services service api apis network networking providers repositories"),
    "controllers": ("gear", "cyan", "controllers controller handlers viewmodels viewmodel managers presenters"),
    "utils": ("wrench", "neutral", "utils util utilities helpers helper common shared support core extensions"),
    "hooks": ("link", "magenta", "hooks hook .husky middleware middlewares interceptors"),
    "routes": ("compass", "green", "routes router routing navigation"),
    "store": ("layers", "magenta", "store stores state redux bloc blocs"),
    "data": ("database", "yellow", "data database db migrations sql storage fixtures seeds seeders"),
    "i18n": ("globe", "cyan", "localization localizations l10n i18n locales locale lang languages translations en.lproj tr.lproj ro.lproj de.lproj fr.lproj es.lproj it.lproj base.lproj da.lproj sv.lproj ko.lproj no.lproj fi.lproj nl.lproj pt.lproj ja.lproj ru.lproj pl.lproj ar.lproj el.lproj hu.lproj cs.lproj uk.lproj zh_cn.lproj zh_tw.lproj zh-hans.lproj zh-hant.lproj pt-br.lproj en-us tr-tr values-tr values-ro values-de values-en"),
    "mobile": ("device-mobile", "green", "android ios mobile harmonyos ohos flutter runner"),
    "desktop": ("device-desktop", "blue", "macos windows linux desktop apple darwin"),
    "web": ("globe", "blue", "web www site public_html wwwroot website wp-content wp-admin wp-includes"),
    "secure": ("lock", "red", "secrets .secrets keys certs certificates private .ssh security auth credentials"),
    "logs": ("output", "neutral", "logs log"),
    "examples": ("lightbulb", "yellow", "examples example samples sample demo demos showcase"),
    "release": ("rocket", "orange", "packaging installer deploy deployment release releases distribution"),
    "docker": ("container", "blue", "docker .docker containers .devcontainer k8s kubernetes helm charts"),
    "infra": ("server", "magenta", "terraform infra infrastructure server servers backend"),
    "client": ("browser", "cyan", "client clients frontend front app apps application"),
    "download": ("download", "green", "download downloads"),
    "archive": ("archive", "neutral", "backup backups archive archived old legacy deprecated attic"),
    "include": ("file-code", "magenta", "include includes inc headers"),
    "plugins": ("plug", "green", "plugins plugin addons modules mods"),
    "themes": ("palette", "pink", "themes theme styles style css scss sass stylesheets vscode-themes icon_themes"),
    "tasks": ("check-all", "blue", "tasks jobs cron schedules queue queues"),
    "mocks": ("copy", "neutral", "mock mocks __mocks__ stubs fakes"),
    "benchmark": ("pulse", "red", "benchmark benchmarks perf performance profiling"),
    "reports": ("graph", "green", "reports report analytics metrics stats coverage"),
    "notebooks": ("notebook", "orange", "notebooks notebook"),
    "drivers": ("circuit-board", "green", "drivers driver firmware hardware kernel"),
    "patches": ("diff", "green", "patch patches diffs upstream-check"),
    "sessions": ("history", "neutral", "sessions history"),
    "users": ("account", "blue", "admin user users account accounts profile profiles members people team"),
    "mail": ("mail", "blue", "mail email emails messages notifications"),
    "debug": ("bug", "red", "dev development debug"),
    "experimental": ("beaker", "magenta", "experimental experiments sandbox lab labs research poc prototypes scratch playground"),
    "home": ("home", "green", "main home root"),
    "gradle": ("tools", "cyan", "gradle wrapper buildsrc"),
    "xcode": ("tools", "blue", "xcshareddata xcschemes xcuserdata project.xcworkspace .swiftpm swiftpm xcode"),
    "languages": ("file-code", "cyan", "java kotlin swift js ts python php dart go rust csharp cpp"),
    "update": ("sync", "green", "update updates updater"),
}

# ---------------------------------------------------------------------------
# Material Symbols: glyph key -> symbol name ("-fill" selects the filled variant).
# Glyphs listed here replace the primitive drawings above whenever the vendored data has them.
# ---------------------------------------------------------------------------

MATERIAL_SYMBOLS: dict[str, str] = {
    "file": "draft", "file-text": "description", "file-media": "perm_media", "file-zip": "folder_zip",
    "file-add": "note_add", "file-link": "file_open", "files": "file_copy",
    "folder": "folder", "folder-opened": "folder_open", "folder-add": "create_new_folder",
    "folder-root": "folder_special", "folder-active": "folder_check", "folder-link": "drive_file_move",
    "folder-library": "folder_copy",
    "arrow-right": "arrow_forward", "arrow-down": "arrow_downward", "arrow-left": "arrow_back", "arrow-up": "arrow_upward",
    "arrow-swap": "swap_horiz", "arrow-circle-right": "arrow_circle_right", "arrow-circle-down": "arrow_circle_down",
    "arrow-circle-left": "arrow_circle_left", "arrow-circle-up": "arrow_circle_up",
    "chevron-right": "chevron_right", "chevron-down": "keyboard_arrow_down", "chevron-left": "chevron_left",
    "chevron-up": "keyboard_arrow_up", "triangle-right": "arrow_right", "triangle-down": "arrow_drop_down",
    "triangle-left": "arrow_left", "triangle-up": "arrow_drop_up",
    "fold": "unfold_less", "unfold": "unfold_more",
    "move": "open_with", "screen-full": "fullscreen", "screen-normal": "fullscreen_exit", "export": "ios_share",
    "download": "download", "sign-in": "login", "sign-out": "logout", "reply": "reply", "forward": "forward",
    "discard": "undo", "redo": "redo", "newline": "keyboard_return", "word-wrap": "wrap_text", "whitespace": "space_bar",
    "indent": "format_indent_increase", "keyboard-tab": "keyboard_tab", "call-incoming": "call_received",
    "call-outgoing": "call_made", "link-external": "open_in_new", "merge": "merge",
    "add": "add", "remove": "remove", "close": "close", "check": "check", "check-all": "done_all",
    "circle-slash": "block", "error": "cancel", "info": "info", "issues": "error", "issue-opened": "adjust",
    "question": "help", "pass": "check_circle", "warning": "warning", "report": "report", "verified": "verified",
    "stop": "stop", "stop-circle": "stop_circle", "record": "radio_button_checked", "play": "play_arrow",
    "play-circle": "play_circle", "search": "search", "zoom-in": "zoom_in",
    "zoom-out": "zoom_out", "search-stop": "search_off", "refresh": "refresh", "sync": "sync",
    "sync-ignored": "sync_disabled", "loading": "progress_activity", "history": "history", "clock": "schedule",
    "ellipsis": "more_horiz", "kebab-vertical": "more_vert", "gripper": "drag_indicator", "grabber": "drag_handle",
    "filter": "filter_alt", "filter-filled": "filter_alt-fill", "clear-all": "clear_all", "close-all": "tab_close",
    "save": "save", "save-as": "save_as",
    "edit": "edit", "trash": "delete", "copy": "content_copy", "clippy": "content_paste",
    "pin": "keep", "pinned": "keep-fill", "unpin": "keep_off", "lock": "lock", "unlock": "lock_open", "key": "key",
    "shield": "shield", "shield-check": "verified_user", "shield-x": "gpp_bad", "shield-question": "shield_question",
    "eye": "visibility", "eye-closed": "visibility_off", "lightbulb": "lightbulb", "lightbulb-sparkle": "emoji_objects",
    "star-empty": "star", "star-full": "star-fill", "star-half": "star_half", "heart": "favorite",
    "heart-filled": "favorite-fill", "tag": "sell", "bookmark": "bookmark", "flag": "flag", "milestone": "signpost",
    "location": "location_on", "target": "target", "compass": "explore", "zap": "bolt",
    "flame": "local_fire_department", "rocket": "rocket_launch", "sparkle": "star_shine", "wand": "wand_stars",
    "send": "send", "percentage": "percent", "cursor": "arrow_selector_tool",
    "account": "account_circle", "person-add": "person_add", "organization": "group", "bell": "notifications",
    "bell-dot": "notifications_unread", "bell-slash": "notifications_off", "comment": "chat_bubble",
    "comment-add": "add_comment", "comment-dot": "mark_chat_unread", "comment-discussion": "forum",
    "mail": "mail", "mail-read": "drafts", "mention": "alternate_email", "megaphone": "campaign",
    "broadcast": "sensors", "rss": "rss_feed", "smiley": "mood", "thumbsup": "thumb_up", "thumbsdown": "thumb_down",
    "mute": "volume_off", "unmute": "volume_up", "mic": "mic", "mic-off": "mic_off", "robot": "smart_toy",
    "gear": "settings", "settings": "tune", "wrench": "build", "tools": "construction", "home": "home",
    "cloud": "cloud", "cloud-download": "cloud_download", "cloud-upload": "cloud_upload", "globe": "language",
    "link": "link", "book": "menu_book", "library": "library_books", "notebook": "book_2", "note": "sticky_note_2",
    "calendar": "calendar_month", "inbox": "inbox", "archive": "inventory_2", "briefcase": "work", "gift": "redeem",
    "credit-card": "credit_card", "keyboard": "keyboard", "device-mobile": "mobile", "device-desktop": "desktop_windows",
    "device-camera": "photo_camera", "video": "videocam", "server": "dns", "chip": "memory",
    "circuit-board": "developer_board", "plug": "power", "plug-off": "power_off", "paintcan": "format_color_fill",
    "color-mode": "contrast", "palette": "palette", "package": "package_2", "beaker": "science", "law": "balance",
    "mortar-board": "school", "ruby": "diamond", "coffee": "coffee", "map": "map", "layers": "layers",
    "music": "music_note", "image": "image", "git-commit": "commit", "diff": "difference", "diff-added": "add_box",
    "diff-removed": "indeterminate_check_box", "repo-push": "publish", "bug": "bug_report", "debug-pause": "pause",
    "debug-continue": "resume", "debug-step-over": "step_over", "debug-step-into": "step_into",
    "debug-step-out": "step_out", "debug-restart": "restart_alt",
    "window": "web_asset",
    "dashboard": "dashboard", "table": "table", "output": "article", "project": "view_kanban", "terminal": "terminal",
    "extensions": "extension", "three-bars": "menu", "list-unordered": "format_list_bulleted",
    "list-ordered": "format_list_numbered", "list-filter": "filter_list", "sort-precedence": "sort",
    "checklist": "checklist", "type-hierarchy": "account_tree", "graph": "bar_chart", "graph-line": "show_chart",
    "graph-scatter": "scatter_plot", "pie-chart": "pie_chart", "pulse": "vital_signs", "regex": "regular_expression",
    "case-sensitive": "match_case", "whole-word": "match_word", "replace": "find_replace", "text-size": "format_size",
    "bold": "format_bold", "italic": "format_italic", "strikethrough": "format_strikethrough", "quote": "format_quote",
    "horizontal-rule": "horizontal_rule", "braces": "data_object", "brackets": "data_array", "angle": "code",
    "selection": "select_all", "markdown": "markdown", "database": "database", "hash": "tag", "font": "text_fields",
    "zip": "folder_zip", "disc": "album", "certificate": "workspace_premium", "shapes": "category",
    "slides": "slideshow", "hexagon": "hexagon", "nodes": "hub", "subtitles": "subtitles", "app": "apps",
    "folder-opened-soft": "folder_open-fill", "folder-soft": "folder-fill",
}


def _parse_material(d: str) -> list[list[tuple]]:
    """Read the normalised absolute M/L/Q paths written by vendor_material_symbols.py."""
    out: list[list[tuple]] = []
    for part in d.split("Z"):
        contour: list[tuple] = []
        pos = 0
        while pos < len(part):
            end = pos + 1
            while end < len(part) and part[end] not in "MLQ":
                end += 1
            n = [float(v) for v in part[pos + 1:end].split()]
            contour.append((part[pos], (n[0], n[1])) if part[pos] != "Q" else ("Q", (n[0], n[1]), (n[2], n[3])))
            pos = end
        if contour:
            out.append(contour)
    return out


def _load_vendored(path: pathlib.Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))["glyphs"]
    return {name: ("path", _parse_material(d)) for name, d in data.items()}


MATERIAL = _load_vendored(MATERIAL_DATA_PATH)

# ---------------------------------------------------------------------------
# Devicon, Developer Icons and Material Icon Theme (all MIT): file icon -> language logo, vendored
# by vendor_logos.py.
# The Q# mark is redrawn from the MIT-licensed artwork of microsoft/qdk. These replace the
# monogram of the same file icon; the logos remain trademarks of their respective owners. A logo
# that is unreadable at 16 px in one source is taken from another or keeps its monogram.
# ---------------------------------------------------------------------------

DEVICONS: dict[str, str] = {
    "swift": "swift-plain", "dart": "dart-plain", "dart-misc": "dart-plain", "kotlin": "kotlin-plain",
    "python": "python-plain", "python-misc": "python-plain", "javascript": "javascript-plain",
    "typescript": "typescript-plain", "typescript-def": "typescript-plain", "react": "react-original",
    "react-ts": "react-original", "c": "c-original", "cpp": "cplusplus-plain", "csharp": "csharp-plain",
    "go": "go-plain", "go-misc": "go-plain", "rust": "rust-original", "php": "php-plain", "lua": "lua-plain",
    "r": "r-plain", "perl": "perl-plain", "scala": "scala-plain", "haskell": "haskell-plain",
    "erlang": "erlang-plain", "fsharp": "fsharp-plain", "vb": "visualbasic-plain", "julia": "julia-plain",
    "zig": "zig-original", "nim": "nim-plain", "ocaml": "ocaml-plain", "fortran": "fortran-original",
    "matlab": "matlab-plain", "vue": "vuejs-plain", "svelte": "svelte-plain", "astro": "astro-plain",
    "solidity": "solidity-plain", "wasm": "wasm-original", "elm": "elm-plain", "crystal": "crystal-original",
    "gdscript": "godot-plain", "terraform": "terraform-plain", "nix": "nixos-plain",
    "kubernetes": "kubernetes-plain", "xcode": "xcode-plain", "visualstudio": "visualstudio-plain",
    "idea": "intellij-plain", "java": "java-plain", "ruby": "ruby-plain",
}

DEVELOPER_ICONS: dict[str, str] = {"clojure": "clojure", "dlang": "dlang", "elixir": "elixir"}

MATERIAL_ICON_THEME: dict[str, str] = {
    "objc": "objective-c", "objcpp": "objective-cpp", "cobol": "cobol", "groovy": "groovy", "tex": "tex",
    "proto": "proto", "applescript": "applescript", "asm": "assembly", "cuda": "cuda", "pascal": "pascal",
    "typst": "typst",
}

# prefix -> (mapping, vendored data file); vendor_logos.py fills the files, validate() checks them.
LOGO_SOURCES: dict[str, tuple[dict[str, str], pathlib.Path]] = {
    "devicon": (DEVICONS, DEVICON_DATA_PATH),
    "developer-icons": (DEVELOPER_ICONS, DEVELOPER_ICONS_DATA_PATH),
    "material-icon-theme": (MATERIAL_ICON_THEME, MATERIAL_ICON_THEME_DATA_PATH),
}
LOGOS = {prefix: _load_vendored(path) for prefix, (_m, path) in LOGO_SOURCES.items()}
for _prefix, (_mapping, _path) in LOGO_SOURCES.items():
    _data = LOGOS[_prefix]
    for _name, _logo in _mapping.items():
        if _logo in _data:
            G[f"{_prefix}-{_logo}"] = _data[_logo]
            FILE_ICONS[_name] = (f"{_prefix}-{_logo}", FILE_ICONS[_name][1])

G["qsharp"] = [
    LC(8, 1.25, 13.5, 4.44, 13.5, 10.77, 8, 13.96, 2.5, 10.77, 2.5, 4.44, w=1.3),
    P(7.96, 12.35, 12.12, 14.77, 13.48, 13.96, 13.48, 12.37, 9.31, 9.93, 7.96, 10.92),
]
FILE_ICONS["qsharp"] = ("qsharp", FILE_ICONS["qsharp"][1])


def _filled(key: str) -> str:
    symbol = MATERIAL_SYMBOLS[key]
    return symbol if symbol.endswith("-fill") else f"{symbol}-fill"


def material_symbol_names() -> set[str]:
    """Every symbol the build needs: the mapped ones plus filled variants for folder emblems."""
    names = set(MATERIAL_SYMBOLS.values())
    names |= {_filled(key) for key, _c, _n in FOLDER_ICONS.values() if key in MATERIAL_SYMBOLS}
    return names


for _key, _symbol in MATERIAL_SYMBOLS.items():
    if _symbol in MATERIAL:
        G[_key] = MATERIAL[_symbol]
if "debug-step-over" in MATERIAL_SYMBOLS and MATERIAL_SYMBOLS["debug-step-over"] in MATERIAL:
    G["debug-step-back"] = mx(G["debug-step-over"])
    G["debug-reverse-continue"] = mx(G["debug-continue"])
    G["save-all"] = [tf(G["save"], 0.82, 1.2, 1.2), L(2, 11, 2, 2, 11, 2)]
    G["search-sparkle"] = [tf(G["search"], 0.85, -1.2, 1.2), tf(_SPARK_S, 0.42, 4.3, -4.3, w=1.0)]
    G["edit-sparkle"] = [tf(G["edit"], 0.85, -1.2, 1.2), tf(_SPARK_S, 0.42, 4.3, -4.3, w=1.0)]
    G["comment-sparkle"] = [G["comment"], tf(_SPARK_S, 0.4, 0, -1.4, w=1.0)]
    G["folder-root-opened"] = [G["folder-opened"], D(8.4, 9.9, 1.3)]

_FOLDER_SOFT = P(1, 3, 6.3, 3, 7.8, 4.5, 15, 4.5, 15, 13, 1, 13)
_FOLDER_OPEN_BACK = P(1, 3, 6.3, 3, 7.8, 4.5, 13.5, 4.5, 13.5, 13, 1, 13)
_FOLDER_OPEN_FRONT = P(1, 13, 3.1, 6.6, 15.7, 6.6, 13.5, 13)

# ---------------------------------------------------------------------------
# Product icons: glyph key -> VS Code product icon ids
# ---------------------------------------------------------------------------

PRODUCT_ICONS: dict[str, str] = {
    "file": "file symbol-file",
    "file-text": "file-text file-pdf",
    "file-code": "file-code gist loaded-scripts-view-icon notebook-open-as-text",
    "file-binary": "file-binary", "file-media": "file-media notebook-mimetype", "file-zip": "file-zip",
    "file-add": "new-file file-add search-new-editor gist-new",
    "file-link": "file-symlink-file go-to-file preferences-open-settings",
    "files": "files explorer-view-icon",
    "folder": "folder file-directory symbol-folder",
    "folder-opened": "folder-opened",
    "folder-add": "new-folder file-directory-create",
    "folder-root": "root-folder", "folder-root-opened": "root-folder-opened", "folder-active": "folder-active",
    "folder-link": "file-symlink-directory file-submodule", "folder-library": "folder-library",
    "arrow-right": "arrow-right", "arrow-left": "arrow-left quick-input-back",
    "arrow-down": "arrow-down find-next-match marker-navigation-next diff-editor-next-change goto-next-location notebook-move-down",
    "arrow-up": "arrow-up find-previous-match marker-navigation-previous diff-editor-previous-change goto-previous-location notebook-move-up",
    "arrow-small-right": "arrow-small-right",
    "arrow-both": "arrow-both", "arrow-swap": "arrow-swap compare-changes git-compare compare",
    "arrow-circle-right": "arrow-circle-right",
    "chevron-right": "chevron-right breadcrumb-separator folding-collapsed find-collapsed settings-group-collapsed markers-view-multi-line-collapsed notebook-collapsed view-pane-container-collapsed search-show-replace suggest-more-info",
    "chevron-down": "chevron-down folding-expanded find-expanded settings-group-expanded markers-view-multi-line-expanded notebook-expanded view-pane-container-expanded tree-item-expanded drop-down-button notifications-collapse notifications-hide panel-restore parameter-hints-next search-hide-replace",
    "chevron-left": "chevron-left",
    "chevron-up": "chevron-up notifications-expand panel-maximize parameter-hints-previous review-comment-collapse",
    "triangle-right": "triangle-right scrollbar-button-right", "triangle-left": "triangle-left scrollbar-button-left",
    "triangle-down": "triangle-down scrollbar-button-down settings-folder-dropdown", "triangle-up": "triangle-up scrollbar-button-up",
    "fold": "fold", "unfold": "unfold notebook-unfold", "fold-down": "fold-down", "fold-up": "fold-up",
    "move": "move", "screen-full": "screen-full", "screen-normal": "screen-normal",
    "export": "export share", "download": "download desktop-download git-fetch repo-fetch",
    "sign-in": "sign-in log-in", "sign-out": "sign-out log-out",
    "reply": "reply mail-reply", "forward": "forward live-share ports-forward-icon",
    "discard": "discard settings-discard notebook-revert", "redo": "redo",
    "newline": "newline", "word-wrap": "word-wrap", "whitespace": "whitespace diff-editor-toggle-whitespace",
    "indent": "indent", "keyboard-tab": "keyboard-tab",
    "call-incoming": "call-incoming callhierarchy-incoming", "call-outgoing": "call-outgoing callhierarchy-outgoing",
    "link-external": "link-external", "merge": "merge combine gather merge-into",
    "add": "add plus diff-insert diff-review-insert settings-add keybindings-add watch-expressions-add watch-expressions-add-function-breakpoint terminal-new",
    "remove": "remove dash diff-remove diff-review-remove chrome-minimize",
    "close": "close x chrome-close widget-close dialog-close diff-review-close panel-close notifications-clear search-remove settings-remove tree-filter-clear remove-close testing-cancel-icon ports-stop-forward-icon",
    "check": "check notebook-state-success notebook-stop-edit workspace-trust-editor-check",
    "check-all": "check-all",
    "circle-outline": "circle-outline testing-unset-icon getting-started-step-unchecked",
    "circle-filled": "circle-filled primitive-dot close-dirty", "circle-large-outline": "circle-large-outline circle-large circle",
    "circle-large-filled": "circle-large-filled", "circle-small": "circle-small-filled debug-stackframe-focused",
    "primitive-square": "primitive-square",
    "circle-slash": "circle-slash exclude symbol-null",
    "error": "error dialog-error testing-error-icon testing-failed-icon notebook-state-error workspace-trust-editor-cross",
    "info": "info dialog-info extensions-info-message", "issues": "issues", "issue-opened": "issue-opened issue-reopened issue-draft",
    "question": "question", "pass": "pass pass-filled issue-closed testing-passed-icon getting-started-step-checked",
    "warning": "warning alert dialog-warning extensions-warning-message markers-view-icon",
    "report": "report", "verified": "verified verified-filled extensions-verified-publisher", "unverified": "unverified",
    "stop": "stop debug-stop notebook-stop", "stop-circle": "stop-circle", "record": "record",
    "play": "play run debug-start notebook-execute testing-run-icon",
    "play-circle": "play-circle github-action",
    "run-all": "run-all notebook-execute-all testing-run-all-icon", "run-above": "run-above", "run-below": "run-below",
    "run-debug": "debug-alt debug-alt-small run-view-icon testing-debug-icon",
    "search": "search search-view-icon search-fuzzy search-large", "zoom-in": "zoom-in", "zoom-out": "zoom-out",
    "search-stop": "search-stop",
    "refresh": "refresh extensions-refresh search-refresh timeline-refresh debug-rerun debug-restart-frame",
    "sync": "sync extensions-sync-enabled settings-sync-view-icon repo-sync", "sync-ignored": "sync-ignored extensions-sync-ignored",
    "loading": "loading tree-item-loading",
    "history": "history timeline-view-icon timeline-open", "clock": "clock watch testing-queued-icon",
    "ellipsis": "ellipsis toolbar-more more search-details kebab-horizontal",
    "kebab-vertical": "kebab-vertical", "gripper": "gripper debug-gripper", "grabber": "grabber",
    "filter": "filter extensions-filter markers-view-filter testing-filter tree-filter-on-type-off",
    "filter-filled": "filter-filled tree-filter-on-type-on",
    "clear-all": "clear-all notifications-clear-all search-clear-results extensions-clear-search-results preferences-clear-input notebook-clear debug-console-clear-all",
    "close-all": "close-all breakpoints-remove-all watch-expressions-remove-all",
    "collapse-all": "collapse-all debug-collapse-all search-collapse-results",
    "expand-all": "expand-all search-expand-results",
    "save": "save search-save", "save-all": "save-all", "save-as": "save-as",
    "edit": "edit pencil settings-edit keybindings-edit notebook-edit rename terminal-rename extensions-configure-recommended",
    "trash": "trash trashcan notebook-delete-cell terminal-kill tasks-remove",
    "copy": "copy clone repo-clone", "clippy": "clippy ports-copy-address-icon",
    "pin": "pin timeline-pin", "pinned": "pinned timeline-unpin repo-pinned", "pinned-dirty": "pinned-dirty", "unpin": "unpin",
    "lock": "lock gist-private gist-secret git-fork-private mirror-private lock-small", "unlock": "unlock",
    "key": "key",
    "shield": "shield extension-workspace-trust workspace-trust-banner workspace-unspecified",
    "shield-check": "workspace-trusted", "shield-x": "workspace-untrusted", "shield-question": "workspace-unknown",
    "eye": "eye eye-watch watch-view-icon", "eye-closed": "eye-closed eye-unwatch",
    "lightbulb": "lightbulb light-bulb lightbulb-empty getting-started-beginner",
    "lightbulb-sparkle": "lightbulb-autofix lightbulb-sparkle lightbulb-sparkle-autofix",
    "star-empty": "star-empty star extensions-star-empty star-add star-delete",
    "star-full": "star-full extensions-star-full extensions-rating", "star-half": "star-half extensions-star-half",
    "heart": "heart extensions-sponsor", "heart-filled": "heart-filled",
    "tag": "tag tag-add tag-remove", "bookmark": "bookmark", "flag": "flag", "milestone": "milestone",
    "location": "location", "target": "target", "compass": "compass", "zap": "zap symbol-event getting-started-setup",
    "flame": "flame", "rocket": "rocket", "sparkle": "sparkle sparkle-filled", "wand": "wand",
    "send": "send", "percentage": "percentage", "cursor": "cursor inspect",
    "account": "account accounts-view-bar-icon person person-filled person-outline",
    "person-add": "person-add person-follow",
    "organization": "organization organization-filled organization-outline",
    "bell": "bell", "bell-dot": "bell-dot", "bell-slash": "bell-slash bell-slash-dot notifications-do-not-disturb",
    "comment": "comment comments-view-icon feedback", "comment-add": "comment-add", "comment-dot": "comment-unresolved comment-draft",
    "comment-sparkle": "chat-sparkle comment-discussion-sparkle",
    "comment-discussion": "comment-discussion",
    "mail": "mail", "mail-read": "mail-read", "mention": "mention", "megaphone": "megaphone",
    "broadcast": "broadcast radio-tower", "rss": "rss", "smiley": "smiley reactions",
    "thumbsup": "thumbsup thumbsup-filled", "thumbsdown": "thumbsdown thumbsdown-filled",
    "mute": "mute", "unmute": "unmute", "mic": "mic mic-filled", "robot": "robot hubot agent",
    "gear": "gear settings-gear settings-view-bar-icon extensions-manage debug-configure notifications-configure settings-more-action theme-selection-manage-extension testing-update-profiles notebook-kernel-configure tasks-list-configure",
    "settings": "settings",
    "wrench": "wrench wrench-subaction symbol-property", "tools": "tools build",
    "home": "home", "cloud": "cloud",
    "cloud-download": "cloud-download extensions-install-count extensions-install-local-in-remote extensions-install-workspace-recommended",
    "cloud-upload": "cloud-upload",
    "globe": "globe ports-open-browser-icon", "link": "link attach", "book": "book",
    "library": "library", "notebook": "notebook notebook-template", "note": "note symbol-snippet",
    "calendar": "calendar", "inbox": "inbox", "archive": "archive git-stash unarchive", "briefcase": "briefcase",
    "gift": "gift", "credit-card": "credit-card",
    "keyboard": "keyboard record-keys keybindings-record-keys",
    "device-mobile": "device-mobile", "device-desktop": "device-desktop vm vm-outline remote-explorer remote-explorer-view-icon",
    "vm-active": "vm-active", "vm-connect": "vm-connect", "vm-running": "vm-running",
    "device-camera": "device-camera", "video": "device-camera-video",
    "server": "server server-process server-environment notebook-kernel-select", "chip": "chip",
    "circuit-board": "circuit-board", "plug": "plug ports-view-icon", "plug-off": "debug-disconnect",
    "magnet": "magnet", "paintcan": "paintcan", "color-mode": "color-mode", "palette": "symbol-color",
    "package": "package symbol-method symbol-function symbol-constructor symbol-package",
    "beaker": "beaker test-view-icon", "law": "law", "mortar-board": "mortar-board getting-started-intermediate",
    "ruby": "ruby", "coffee": "coffee", "map": "map", "layers": "layers callstack-view-icon", "music": "music",
    "telescope": "telescope",
    "git-branch": "git-branch source-control source-control-view-icon git-branch-create git-branch-delete",
    "git-commit": "git-commit", "git-merge": "git-merge",
    "git-pull-request": "git-pull-request", "git-pull-request-create": "git-pull-request-create",
    "git-pull-request-closed": "git-pull-request-closed git-pull-request-abandoned",
    "repo-forked": "repo-forked gist-fork", "repo": "repo repo-create repo-delete",
    "repo-push": "repo-push", "repo-pull": "repo-pull", "repo-force-push": "repo-force-push",
    "diff": "diff request-changes", "diff-added": "diff-added", "diff-removed": "diff-removed",
    "diff-modified": "diff-modified", "diff-renamed": "diff-renamed", "diff-ignored": "diff-ignored",
    "remote": "remote extensions-remote",
    "bug": "bug debug debug-all",
    "debug-pause": "debug-pause", "debug-continue": "debug-continue", "debug-reverse-continue": "debug-reverse-continue",
    "debug-step-over": "debug-step-over testing-skipped-icon", "debug-step-back": "debug-step-back",
    "debug-step-into": "debug-step-into", "debug-step-out": "debug-step-out", "debug-restart": "debug-restart",
    "debug-console": "debug-console debug-console-view-icon",
    "breakpoint": "debug-breakpoint debug-breakpoint-disabled breakpoints-view-icon debug-hint",
    "breakpoint-unverified": "debug-breakpoint-unverified",
    "breakpoint-conditional": "debug-breakpoint-conditional debug-breakpoint-conditional-disabled",
    "breakpoint-conditional-unverified": "debug-breakpoint-conditional-unverified",
    "breakpoint-data": "debug-breakpoint-data debug-breakpoint-data-disabled",
    "breakpoint-data-unverified": "debug-breakpoint-data-unverified",
    "breakpoint-function": "debug-breakpoint-function debug-breakpoint-function-disabled",
    "breakpoint-function-unverified": "debug-breakpoint-function-unverified",
    "breakpoint-log": "debug-breakpoint-log debug-breakpoint-log-disabled",
    "breakpoint-log-unverified": "debug-breakpoint-log-unverified",
    "breakpoint-unsupported": "debug-breakpoint-unsupported",
    "breakpoints-activate": "breakpoints-activate activate-breakpoints",
    "debug-stackframe": "debug-stackframe", "debug-stackframe-active": "debug-stackframe-active",
    "debug-stackframe-dot": "debug-stackframe-dot",
    "window": "window default-view-icon empty-window", "browser": "browser",
    "split-horizontal": "split-horizontal", "split-vertical": "split-vertical notebook-split-cell",
    "layout": "layout editor-layout configure-layout-icon",
    "layout-sidebar-left": "layout-sidebar-left", "layout-sidebar-right": "layout-sidebar-right",
    "layout-sidebar-left-off": "layout-sidebar-left-off", "layout-sidebar-right-off": "layout-sidebar-right-off",
    "layout-panel": "layout-panel", "layout-panel-off": "layout-panel-off",
    "layout-activitybar-left": "layout-activitybar-left activity-bar-left",
    "layout-activitybar-right": "layout-activitybar-right activity-bar-right",
    "layout-statusbar": "layout-statusbar", "layout-menubar": "layout-menubar", "layout-centered": "layout-centered",
    "multiple-windows": "multiple-windows", "chrome-maximize": "chrome-maximize", "chrome-restore": "chrome-restore",
    "open-preview": "open-preview preview notebook-render-output ports-open-preview-icon",
    "dashboard": "dashboard", "table": "table",
    "output": "output output-view-icon", "project": "project github-project",
    "terminal": "terminal console terminal-view-icon repl terminal-bash terminal-cmd terminal-powershell",
    "extensions": "extensions extensions-view-icon extensions-large", "versions": "versions",
    "three-bars": "three-bars menu list-flat ungroup-by-ref-type",
    "list-unordered": "list-unordered", "list-ordered": "list-ordered",
    "list-tree": "list-tree group-by-ref-type testing-show-as-list-icon",
    "list-selection": "list-selection find-selection search-show-context", "list-filter": "list-filter",
    "sort-precedence": "sort-precedence keybindings-sort",
    "checklist": "checklist tasklist", "references": "references symbol-reference",
    "type-hierarchy": "type-hierarchy", "type-hierarchy-sub": "type-hierarchy-sub", "type-hierarchy-super": "type-hierarchy-super",
    "graph": "graph graph-left", "graph-line": "graph-line", "graph-scatter": "graph-scatter", "pie-chart": "pie-chart",
    "pulse": "pulse", "regex": "regex", "case-sensitive": "case-sensitive", "whole-word": "whole-word",
    "preserve-case": "preserve-case", "replace": "replace search-replace find-replace",
    "replace-all": "replace-all search-replace-all find-replace-all",
    "text-size": "text-size", "bold": "bold", "italic": "italic", "strikethrough": "strikethrough",
    "quote": "quote quotes", "horizontal-rule": "horizontal-rule",
    "symbol-number": "symbol-number symbol-numeric", "symbol-string": "symbol-string symbol-text", "symbol-key": "symbol-key",
    "braces": "json symbol-namespace symbol-module symbol-object", "brackets": "array symbol-array bracket",
    "code": "code", "variable": "variable symbol-variable variables-view-icon", "variable-group": "variable-group",
    "symbol-class": "symbol-class", "symbol-interface": "symbol-interface",
    "symbol-struct": "symbol-struct symbol-structure", "symbol-enum": "symbol-enum", "symbol-enum-member": "symbol-enum-member",
    "symbol-constant": "symbol-constant symbol-value", "symbol-field": "symbol-field", "symbol-boolean": "symbol-boolean",
    "symbol-operator": "symbol-operator", "symbol-parameter": "symbol-parameter",
    "symbol-type-parameter": "symbol-type-parameter", "symbol-keyword": "symbol-keyword",
    "symbol-ruler": "symbol-ruler symbol-unit", "symbol-misc": "symbol-misc", "selection": "selection",
    "markdown": "markdown", "database": "database",
}

# Further ids that reuse an existing glyph (compact variants, newer codicons).
_PRODUCT_ALIASES: dict[str, str] = {
    "add": "add-compact", "add-small": "add-small", "remove-small": "remove-small", "close-small": "close-small",
    "close": "close-compact workspace-trust-editor-remove-folder", "check": "check-compact", "important": "important important-compact",
    "arrow-small-down": "arrow-small-down", "arrow-small-left": "arrow-small-left", "arrow-small-up": "arrow-small-up",
    "arrow-circle-down": "arrow-circle-down", "arrow-circle-left": "arrow-circle-left", "arrow-circle-up": "arrow-circle-up",
    "arrow-up": "arrow-up-compact", "chevron-right": "chevron-right-compact", "chevron-down": "chevron-down-compact",
    "chevron-left": "chevron-left-compact", "chevron-up": "chevron-up-compact",
    "circle-filled": "circle-filled-compact", "circle-small": "circle-small circle-small-filled-compact record-small",
    "circle-slash": "circle-slash-compact", "error": "error-compact error-small", "pass": "pass-compact pass-filled-compact",
    "warning": "warning-compact", "play": "run-compact run-coverage debug-coverage debug-line-by-line",
    "run-all": "run-all-coverage", "debug-continue": "debug-continue-small", "bug": "callstack-view-session",
    "plug": "debug-connected debug-connected-compact", "plug-off": "debug-disconnect-compact",
    "search": "search-compact go-to-search", "search-sparkle": "search-sparkle",
    "refresh": "refresh-compact", "sync": "sync-compact", "loading": "loading-compact", "clock": "clockface",
    "collapse-all": "collapse-all-compact", "edit": "edit-compact edit-code edit-session workspace-trust-editor-edit-folder",
    "edit-sparkle": "edit-sparkle", "lock": "private-ports-view-icon", "shield": "shield-compact coverage",
    "lightbulb": "lightbulb-compact", "sparkle": "sparkle-compact", "rocket": "rocket-compact", "send": "send-to-remote-agent",
    "comment": "comment-compact remote-explorer-feedback remote-explorer-report-issues", "comment-dot": "comment-unresolved-compact",
    "robot": "agent-compact", "mic": "mic-compact", "mic-off": "mic-off mic-off-compact",
    "gear": "gear-compact", "settings": "settings-compact", "tools": "tools-compact developer-tools",
    "cloud": "cloud-compact cloud-small", "cloud-download": "cloud-download-compact", "cloud-upload": "cloud-upload-compact",
    "link": "attach-compact", "book": "book-compact remote-explorer-documentation", "library": "library-compact",
    "star-empty": "remote-explorer-get-started", "issues": "remote-explorer-review-issues",
    "archive": "git-stash-apply git-stash-pop", "device-desktop": "vm-compact vm-small vm-pending",
    "beaker": "beaker-compact beaker-stop", "palette": "symbol-color-compact symbol-customcolor",
    "git-branch": "git-branch-compact git-branch-changes git-branch-staged-changes git-branch-conflicts git-branch-checkout",
    "git-pull-request": "git-pull-request-draft git-pull-request-done git-pull-request-new-changes git-pull-request-go-to-changes",
    "repo": "repo-compact repo-selected", "repo-forked": "repo-forked-compact",
    "file-media": "file-media-compact", "folder": "folder-compact workspace-trust-editor-folder-picker",
    "folder-opened": "folder-opened-compact", "brackets": "bracket-dot bracket-error",
    "window": "window-compact", "window-active": "window-active", "split-horizontal": "diff-sidebyside",
    "layout-sidebar-left": "layout-sidebar-left-dock layout-panel-left", "layout-sidebar-right": "layout-sidebar-right-dock layout-panel-right right-panel-show",
    "layout-sidebar-right-off": "right-panel-hide", "layout-panel": "layout-panel-center layout-panel-justify layout-panel-dock",
    "terminal": "terminal-compact terminal-linux terminal-ubuntu terminal-debian terminal-tmux terminal-git-bash",
    "project": "project-compact", "keyboard": "record-keys-compact", "checklist": "checklist-compact",
    "remote": "remote-compact", "no-newline": "no-newline", "compass": "compass-active compass-dot", "layers": "layers-active layers-dot",
}
for _glyph_name, _ids in _PRODUCT_ALIASES.items():
    PRODUCT_ICONS[_glyph_name] = (PRODUCT_ICONS.get(_glyph_name, "") + " " + _ids).strip()

# ---------------------------------------------------------------------------
# Colours
# ---------------------------------------------------------------------------


def _mix(a: str, b: str) -> str:
    ra, rb = a.lstrip("#"), b.lstrip("#")
    return "#" + "".join(f"{round((int(ra[i:i + 2], 16) + int(rb[i:i + 2], 16)) / 2):02x}" for i in (0, 2, 4))


def icon_colors(v: dict[str, Any]) -> dict[str, str]:
    tm, ui = v["terminal"], v["ui"]
    return {
        "red": tm["red"], "green": tm["green"], "yellow": tm["yellow"], "blue": tm["blue"],
        "magenta": tm["magenta"], "cyan": tm["cyan"], "orange": _mix(tm["red"], tm["yellow"]),
        "pink": _mix(tm["red"], tm["magenta"]), "accent": ui["accent"], "neutral": ui["iconForeground"],
    }


def _luminance(color: str) -> float:
    h = color.lstrip("#")
    ch = []
    for i in (0, 2, 4):
        s = int(h[i:i + 2], 16) / 255.0
        ch.append(s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4)
    return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2]


def _contrast(a: str, b: str) -> float:
    la, lb = _luminance(a), _luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def appearances(spec: dict[str, Any]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for v in spec["variants"]:
        out.setdefault(v["type"], v)
    return out


# ---------------------------------------------------------------------------
# File icon set
# ---------------------------------------------------------------------------


def _glyph(key: str):
    return mono(key[1:]) if key.startswith("=") else G[key]


def file_icon_layers() -> dict[str, tuple[list[tuple[Any, float]], str]]:
    """svg name -> ([(shapes, opacity)], colour role)"""
    icons: dict[str, tuple[list[tuple[Any, float]], str]] = {}
    for name, (key, role) in FILE_ICONS.items():
        icons[name] = ([(_glyph(key), 1.0)], role)
    soft = G.get("folder-soft", _FOLDER_SOFT)
    if "folder-opened-soft" in G:
        open_soft = [(G["folder-opened-soft"], 0.3)]
    else:
        open_soft = [(_FOLDER_OPEN_BACK, 0.16), (_FOLDER_OPEN_FRONT, 0.3)]
    icons["folder"] = ([(soft, 0.22), (G["folder"], 1.0)], "accent")
    icons["folder-open"] = ([(open_soft[-1][0], 0.22), (G["folder-opened"], 1.0)], "accent")
    icons["folder-root"] = ([(soft, 0.22), (G["folder-root"], 1.0)], "accent")
    icons["folder-root-open"] = ([(open_soft[-1][0], 0.22), (G["folder-root-opened"], 1.0)], "accent")
    for name, (key, role, _names) in FOLDER_ICONS.items():
        # Filled symbols stay readable at emblem size; primitive glyphs are re-stroked instead.
        emblem = MATERIAL.get(_filled(key)) if key in MATERIAL_SYMBOLS else None
        emblem = emblem or _glyph(key)
        icons[f"folder-{name}"] = ([(soft, 0.3), (tf(emblem, 0.52, 0, 0.85, w=1.15), 1.0)], role)
        icons[f"folder-{name}-open"] = (open_soft + [(tf(emblem, 0.47, 0.5, 1.7, w=1.1), 1.0)], role)
    icons["chevron-right"] = ([(G["chevron-right"], 1.0)], "neutral")
    icons["chevron-down"] = ([(G["chevron-down"], 1.0)], "neutral")
    return icons


def render_svg(layers: list[tuple[Any, float]], color: str, halo: str) -> str:
    defs, back, front = [], [], []
    for i, (shapes, opacity) in enumerate(layers):
        op = "" if opacity >= 1 else f' fill-opacity="{_num(opacity)}"'
        defs.append(f'<path id="l{i}" d="{svg_path(shapes, FILE_STROKE)}"/>')
        back.append(f'<use href="#l{i}"/>')
        front.append(f'<use href="#l{i}"{op}/>')
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">'
        f'<defs>{"".join(defs)}</defs>'
        f'<g fill="{halo}" stroke="{halo}" stroke-width="{_num(HALO_WIDTH)}" stroke-linejoin="round">{"".join(back)}</g>'
        f'<g fill="{color}">{"".join(front)}</g></svg>\n'
    )


def _split(table: dict[str, str]) -> list[tuple[str, str]]:
    return [(item, icon) for icon, items in table.items() for item in items.split()]


def _folder_names() -> list[tuple[str, str]]:
    return [(n, f"folder-{icon}") for icon, (_g, _c, names) in FOLDER_ICONS.items() for n in names.split()]


def vscode_icon_theme(svgs: list[str]) -> dict[str, Any]:
    def section(suffix: str) -> dict[str, Any]:
        d = lambda n: f"_{n}{suffix}"  # noqa: E731
        return {
            "file": d("file"),
            "folder": d("folder"),
            "folderExpanded": d("folder-open"),
            "rootFolder": d("folder-root"),
            "rootFolderExpanded": d("folder-root-open"),
            "fileExtensions": {e.lower(): d(i) for e, i in _split(FILE_EXTENSIONS)},
            "fileNames": {n.lower(): d(i) for n, i in _split(FILE_NAMES)},
            "folderNames": {n.lower(): d(i) for n, i in _folder_names()},
            "folderNamesExpanded": {n.lower(): d(f"{i}-open") for n, i in _folder_names()},
            "languageIds": {lang: d(i) for lang, i in _split(LANGUAGE_IDS)},
        }

    defs: dict[str, Any] = {}
    for mode, suffix in (("dark", ""), ("light", "_light")):
        for name in svgs:
            defs[f"_{name}{suffix}"] = {"iconPath": f"../{ZED_ICON_DIR}/icons/{mode}/{name}.svg"}
    theme: dict[str, Any] = {"hidesExplorerArrows": False, "iconDefinitions": defs}
    theme.update(section(""))
    theme["light"] = section("_light")
    return theme


def zed_icon_theme(spec: dict[str, Any], svgs: list[str]) -> dict[str, Any]:
    stems: dict[str, str] = {}
    for name, icon in _split(FILE_NAMES):
        stems[name] = icon
        stems.setdefault(name.lower(), icon)
    dirs: dict[str, str] = {}
    for name, icon in _folder_names():
        dirs[name] = icon
        dirs.setdefault(name.capitalize(), icon)
    file_types = sorted(n for n in svgs if not n.startswith(("folder", "chevron")))

    def theme(label: str, mode: str) -> dict[str, Any]:
        p = lambda n: f"./icons/{mode}/{n}.svg"  # noqa: E731
        return {
            "name": label,
            "appearance": mode,
            "directory_icons": {"collapsed": p("folder"), "expanded": p("folder-open")},
            "named_directory_icons": {n: {"collapsed": p(i), "expanded": p(f"{i}-open")} for n, i in dirs.items()},
            "chevron_icons": {"collapsed": p("chevron-right"), "expanded": p("chevron-down")},
            "file_stems": stems,
            "file_suffixes": {e.lower(): i for e, i in _split(FILE_EXTENSIONS)},
            "file_icons": {**{n: {"path": p(n)} for n in file_types}, "default": {"path": p("file")}},
        }

    fam = spec["family"]
    return {
        "$schema": ZED_ICON_SCHEMA,
        "name": f"{fam} Icons",
        "author": spec["author"],
        "themes": [theme(f"{fam} Icons", "dark"), theme(f"{fam} Icons Light", "light")],
    }


# ---------------------------------------------------------------------------
# Product icon font
# ---------------------------------------------------------------------------


def product_glyphs() -> list[str]:
    return list(PRODUCT_ICONS)


def product_icon_theme(spec: dict[str, Any]) -> dict[str, Any]:
    fam = spec["family"]
    defs: dict[str, Any] = {}
    for i, glyph in enumerate(product_glyphs()):
        for icon_id in PRODUCT_ICONS[glyph].split():
            defs[icon_id] = {"fontCharacter": f"\\{FONT_FIRST_CODEPOINT + i:04X}"}
    return {
        "fonts": [
            {
                "id": f"{fam.lower()}-product-icons",
                "src": [{"path": f"./{fam}-product-icons.woff", "format": "woff"}],
                "weight": "normal",
                "style": "normal",
            }
        ],
        "iconDefinitions": dict(sorted(defs.items())),
    }


def build_font(spec: dict[str, Any]) -> bytes:
    """Build the product icon WOFF. Requires fontTools (pip install fonttools)."""
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.ttGlyphPen import TTGlyphPen

    k = FONT_UPM / 16.0
    pt = lambda p: (round(p[0] * k), round((16 - p[1]) * k))  # noqa: E731
    names = product_glyphs()
    order = [".notdef"] + [f"icon-{n}" for n in names]
    glyphs = {".notdef": TTGlyphPen(None).glyph()}
    for n in names:
        pen = TTGlyphPen(None)
        for c in contours(G[n], PRODUCT_STROKE):
            for seg in c:
                if seg[0] == "M":
                    pen.moveTo(pt(seg[1]))
                elif seg[0] == "L":
                    pen.lineTo(pt(seg[1]))
                else:
                    pen.qCurveTo(pt(seg[1]), pt(seg[2]))
            pen.closePath()
        glyphs[f"icon-{n}"] = pen.glyph()
    fb = FontBuilder(FONT_UPM, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap({FONT_FIRST_CODEPOINT + i: f"icon-{n}" for i, n in enumerate(names)})
    fb.setupGlyf(glyphs)
    glyf = fb.font["glyf"]
    fb.setupHorizontalMetrics({g: (FONT_UPM, getattr(glyf[g], "xMin", 0) or 0) for g in order})
    fb.setupHorizontalHeader(ascent=FONT_UPM, descent=0)
    fb.setupNameTable({"familyName": f"{spec['family']} Product Icons", "styleName": "Regular"})
    fb.setupOS2(sTypoAscender=FONT_UPM, sTypoDescender=0, usWinAscent=FONT_UPM, usWinDescent=0)
    fb.setupPost(keepGlyphNames=False)
    font = fb.font
    font["head"].created = font["head"].modified = FONT_TIMESTAMP
    font.recalcTimestamp = False
    font.flavor = "woff"
    buf = io.BytesIO()
    font.save(buf)
    return buf.getvalue()


def font_signature(data: bytes) -> tuple:
    """Version-independent fingerprint of a font: character map plus glyph outlines."""
    from fontTools.ttLib import TTFont

    font = TTFont(io.BytesIO(data))
    glyf, order = font["glyf"], font.getGlyphOrder()
    outlines = []
    for name in order:
        g = glyf[name]
        if g.numberOfContours > 0:
            outlines.append((list(g.coordinates), list(g.flags), list(g.endPtsOfContours)))
        else:
            outlines.append(None)
    cmap = {cp: order.index(n) for cp, n in font.getBestCmap().items()}
    return (font["head"].unitsPerEm, font["hhea"].ascent, font["hhea"].descent, cmap, outlines)


# ---------------------------------------------------------------------------
# Outputs and validation
# ---------------------------------------------------------------------------


def paths(spec: dict[str, Any], root: pathlib.Path) -> dict[str, pathlib.Path]:
    fam = spec["family"]
    return {
        "vscode_icons": root / "vscode-themes" / f"{fam}-icon-theme.json",
        "vscode_product": root / "vscode-themes" / f"{fam}-product-icon-theme.json",
        "font": root / "vscode-themes" / f"{fam}-product-icons.woff",
        "zed_icons": root / ZED_ICON_DIR / "icon_themes" / f"{fam.lower()}-icons.json",
        "zed_manifest": root / ZED_ICON_DIR / "extension.toml",
        "svg_dir": root / ZED_ICON_DIR / "icons",
    }


def zed_icon_manifest(spec: dict[str, Any], root: pathlib.Path) -> str:
    """Manifest of the Zed icon extension; version, authors and repository follow the theme's."""
    theme = (root / "extension.toml").read_text(encoding="utf-8")
    field = lambda key: re.search(rf"^{key} = .*$", theme, re.M).group(0)  # noqa: E731
    fam = spec["family"]
    return "\n".join([
        f'id = "{fam.lower()}-icons"',
        f'name = "{fam} Icons"',
        field("version"),
        "schema_version = 1",
        field("authors"),
        f'description = "File and folder icons for the {fam} theme: Material Symbols and language monograms in dark and light sets."',
        field("repository"),
    ]) + "\n"


def text_outputs(spec: dict[str, Any], root: pathlib.Path) -> list[tuple[pathlib.Path, str]]:
    p = paths(spec, root)
    layers = file_icon_layers()
    svgs = sorted(layers)
    dump = lambda doc: json.dumps(doc, indent=2, ensure_ascii=False) + "\n"  # noqa: E731
    out: list[tuple[pathlib.Path, str]] = []
    for mode, variant in appearances(spec).items():
        colors = icon_colors(variant)
        for name in svgs:
            shapes, role = layers[name]
            out.append((p["svg_dir"] / mode / f"{name}.svg", render_svg(shapes, colors[role], variant["ui"]["sideBarBg"])))
    out.append((p["vscode_icons"], dump(vscode_icon_theme(svgs))))
    out.append((p["zed_icons"], dump(zed_icon_theme(spec, svgs))))
    out.append((p["zed_manifest"], zed_icon_manifest(spec, root)))
    for name in ("LICENSE.txt", "NOTICE"):  # the Zed icon extension is packaged from its own directory
        out.append((root / ZED_ICON_DIR / name, (root / name).read_text(encoding="utf-8")))
    out.append((p["vscode_product"], dump(product_icon_theme(spec))))
    return out


def stale_svgs(spec: dict[str, Any], root: pathlib.Path, expected: Iterable[pathlib.Path]) -> list[pathlib.Path]:
    keep = set(expected)
    svg_dir = paths(spec, root)["svg_dir"]
    return sorted(f for f in svg_dir.glob("*/*.svg") if f not in keep) if svg_dir.exists() else []


def _duplicates(pairs: list[tuple[str, str]], label: str) -> list[str]:
    seen: dict[str, str] = {}
    errors = []
    for item, icon in pairs:
        key = item.lower()
        if key in seen and seen[key] != icon:
            errors.append(f"[icons] {label} '{item}' is mapped to both '{seen[key]}' and '{icon}'")
        seen[key] = icon
    return errors


def validate(spec: dict[str, Any], root: pathlib.Path) -> list[str]:
    errors: list[str] = []
    modes = appearances(spec)
    for mode in ("dark", "light"):
        if mode not in modes:
            errors.append(f"[icons] palettes.json has no {mode} variant to colour the icons from")
    for name, (key, role) in FILE_ICONS.items():
        if not key.startswith("=") and key not in G:
            errors.append(f"[icons] file icon '{name}' uses unknown glyph '{key}'")
        if key.startswith("=") and any(ch not in CHARS for ch in key[1:]):
            errors.append(f"[icons] file icon '{name}' uses an unsupported monogram '{key[1:]}'")
    for name, (key, _role, _names) in FOLDER_ICONS.items():
        if key not in G:
            errors.append(f"[icons] folder icon '{name}' uses unknown glyph '{key}'")
    for table, label in ((FILE_EXTENSIONS, "extension"), (FILE_NAMES, "file name"), (LANGUAGE_IDS, "language")):
        for icon in table:
            if icon not in FILE_ICONS:
                errors.append(f"[icons] {label} table references unknown file icon '{icon}'")
        errors += _duplicates(_split(table), label)
    errors += _duplicates(_folder_names(), "folder name")
    for glyph in PRODUCT_ICONS:
        if glyph not in G:
            errors.append(f"[icons] product icon uses unknown glyph '{glyph}'")
    errors += _duplicates([(i, g) for g, ids in PRODUCT_ICONS.items() for i in ids.split()], "product icon id")
    for key in MATERIAL_SYMBOLS:
        if key not in G and not key.endswith("-soft"):
            errors.append(f"[icons] Material mapping targets unknown glyph '{key}'")
    for prefix, (mapping, path) in LOGO_SOURCES.items():
        data = LOGOS[prefix]
        for name in mapping:
            if name not in FILE_ICONS:
                errors.append(f"[icons] Logo mapping targets unknown file icon '{name}'")
        lacking = sorted(set(mapping.values()) - set(data))
        if lacking:
            errors.append(f"[icons] {path.name} lacks {len(lacking)} logo(s) ({', '.join(lacking[:8])}); run scripts/vendor_logos.py")
    absent = sorted(material_symbol_names() - set(MATERIAL))
    if absent:
        errors.append(f"[icons] material_symbols.json lacks {len(absent)} symbol(s) ({', '.join(absent[:8])}); run scripts/vendor_material_symbols.py")
    if errors:
        return errors

    roles = {role for _k, role in FILE_ICONS.values()} | {c for _g, c, _n in FOLDER_ICONS.values()} | {"accent", "neutral"}
    # Icons are shown next to every colour theme of the matching appearance: the icon colour must
    # stand out on the resting surfaces, and the icon or its halo on the selected ones.
    for v in spec["variants"]:
        variant = modes[v["type"]]
        colors, halo = icon_colors(variant), variant["ui"]["sideBarBg"]
        resting = {"sideBarBg": v["ui"]["sideBarBg"], "editor.background": v["editor"]["background"]}
        selected = {"listActiveBg": v["ui"]["listActiveBg"], "tabActiveBg": v["ui"]["tabActiveBg"]}
        for role in sorted(roles):
            for label, bg in resting.items():
                ratio = _contrast(colors[role], bg)
                if ratio < MIN_ICON_CONTRAST:
                    errors.append(f"[icons] [{v['name']}] icon colour '{role}' ({colors[role]}) on {label} ({bg}) = {ratio:.2f}:1 (< {MIN_ICON_CONTRAST})")
            for label, bg in selected.items():
                ratio = max(_contrast(colors[role], bg), _contrast(halo, bg))
                if ratio < MIN_ICON_CONTRAST:
                    errors.append(f"[icons] [{v['name']}] icon colour '{role}' and halo ({halo}) on {label} ({bg}) = {ratio:.2f}:1 (< {MIN_ICON_CONTRAST})")

    p = paths(spec, root)
    pkg = json.loads((root / "package.json").read_text(encoding="utf-8")).get("contributes", {})
    for key, target in (("iconThemes", p["vscode_icons"]), ("productIconThemes", p["vscode_product"])):
        declared = [(root / e["path"]).resolve() for e in pkg.get(key, [])]
        if target.resolve() not in declared:
            errors.append(f"[icons] package.json contributes.{key} does not reference {target.relative_to(root)}")
    return errors
