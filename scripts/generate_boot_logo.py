#!/usr/bin/env python3
"""Generate the Book Biscuit boot logo assets.

The firmware renderer expects the logo bitmap to be rotated 90 degrees
counterclockwise and packed as 1-bit pixels where white is 1 and black is 0.
This script keeps the preview SVG/PNG and compiled header in sync without
requiring Pillow, CairoSVG, or other host dependencies.
"""

from __future__ import annotations

import argparse
import struct
import zlib
from pathlib import Path
from typing import Iterable, List, Tuple


LOGICAL_WIDTH = 174
LOGICAL_HEIGHT = 24

ROOT = Path(__file__).resolve().parents[1]
SVG_PATH = ROOT / "src" / "images" / "logo.svg"
PNG_PATH = ROOT / "src" / "images" / "Logo.png"
HEADER_PATH = ROOT / "src" / "images" / "Logo.h"

Bitmap = List[List[bool]]


def new_bitmap() -> Bitmap:
    return [[False for _ in range(LOGICAL_WIDTH)] for _ in range(LOGICAL_HEIGHT)]


def set_pixel(bitmap: Bitmap, x: int, y: int) -> None:
    if 0 <= x < LOGICAL_WIDTH and 0 <= y < LOGICAL_HEIGHT:
        bitmap[y][x] = True


def clear_pixel(bitmap: Bitmap, x: int, y: int) -> None:
    if 0 <= x < LOGICAL_WIDTH and 0 <= y < LOGICAL_HEIGHT:
        bitmap[y][x] = False


def inside_ellipse(x: float, y: float, cx: float, cy: float, rx: float, ry: float) -> bool:
    return ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0


def draw_ellipse_outline(bitmap: Bitmap, cx: float, cy: float, rx: float, ry: float, thickness: float) -> None:
    inner_rx = max(0.1, rx - thickness)
    inner_ry = max(0.1, ry - thickness)
    for y in range(LOGICAL_HEIGHT):
        py = y + 0.5
        for x in range(LOGICAL_WIDTH):
            px = x + 0.5
            outer = inside_ellipse(px, py, cx, cy, rx, ry)
            inner = inside_ellipse(px, py, cx, cy, inner_rx, inner_ry)
            if outer and not inner:
                set_pixel(bitmap, x, y)


def draw_filled_circle(bitmap: Bitmap, cx: float, cy: float, radius: float) -> None:
    r2 = radius * radius
    for y in range(LOGICAL_HEIGHT):
        py = y + 0.5
        for x in range(LOGICAL_WIDTH):
            px = x + 0.5
            if (px - cx) ** 2 + (py - cy) ** 2 <= r2:
                set_pixel(bitmap, x, y)


def draw_line(bitmap: Bitmap, x0: int, y0: int, x1: int, y1: int) -> None:
    dx = abs(x1 - x0)
    dy = -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy

    while True:
        set_pixel(bitmap, x0, y0)
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy


def draw_chip(bitmap: Bitmap, x: float, y: float) -> None:
    draw_filled_circle(bitmap, x, y, 1.15)


def cookie_bites(cx: float, cy: float, bite_count: int) -> List[Tuple[float, float, float]]:
    if bite_count == 0:
        return []
    one_bite = [
        (cx + 10.8, cy - 4.4, 3.8),
        (cx + 14.0, cy, 5.2),
        (cx + 10.8, cy + 4.4, 3.8),
    ]
    if bite_count == 1:
        return one_bite
    return one_bite + [(cx + 8.4, cy + 8.0, 4.2)]


def clear_bite(bitmap: Bitmap, bites: Iterable[Tuple[float, float, float]]) -> None:
    bite_list = list(bites)
    for y in range(LOGICAL_HEIGHT):
        py = y + 0.5
        for x in range(LOGICAL_WIDTH):
            px = x + 0.5
            if any((px - cx) ** 2 + (py - cy) ** 2 <= radius * radius for cx, cy, radius in bite_list):
                clear_pixel(bitmap, x, y)


def draw_bite_edge(
    bitmap: Bitmap,
    biscuit: Tuple[float, float, float, float],
    bites: Iterable[Tuple[float, float, float]],
) -> None:
    cx, cy, rx, ry = biscuit
    bite_list = list(bites)
    for y in range(LOGICAL_HEIGHT):
        py = y + 0.5
        for x in range(LOGICAL_WIDTH):
            px = x + 0.5
            if not inside_ellipse(px, py, cx, cy, rx, ry):
                continue
            if any((px - bx) ** 2 + (py - by) ** 2 < (radius - 0.5) ** 2 for bx, by, radius in bite_list):
                continue
            if any(abs(((px - bx) ** 2 + (py - by) ** 2) ** 0.5 - radius) <= 0.8 for bx, by, radius in bite_list):
                set_pixel(bitmap, x, y)


def draw_cookie(bitmap: Bitmap, cx: float, bite_count: int) -> None:
    cy = 12.0
    rx = 13.0
    ry = 10.5
    biscuit = (cx, cy, rx, ry)
    bites = cookie_bites(cx, cy, bite_count)

    draw_ellipse_outline(bitmap, *biscuit, thickness=2.0)
    for dx, dy in ((-6.5, 1.0), (-3.5, -4.0), (1.5, 5.0), (4.5, -1.0), (7.5, 3.0)):
        draw_chip(bitmap, cx + dx, cy + dy)

    if not bites:
        return

    clear_bite(bitmap, bites)
    draw_bite_edge(bitmap, biscuit, bites)


def build_logo() -> Bitmap:
    bitmap = new_bitmap()

    draw_cookie(bitmap, 22.5, 0)
    draw_cookie(bitmap, 65.5, 1)
    draw_cookie(bitmap, 108.5, 2)

    # Crumbs drifting away from the bitten biscuits.
    for crumb in (
        (135.0, 14.0, 1.9),
        (143.0, 8.0, 1.4),
        (151.0, 16.0, 1.7),
        (158.0, 10.0, 1.2),
        (165.0, 17.0, 1.35),
        (170.0, 7.0, 0.9),
    ):
        draw_filled_circle(bitmap, *crumb)
    draw_line(bitmap, 141, 19, 145, 18)
    draw_line(bitmap, 160, 6, 163, 5)

    return bitmap


def iter_runs(bitmap: Bitmap) -> Iterable[Tuple[int, int, int]]:
    for y, row in enumerate(bitmap):
        x = 0
        while x < LOGICAL_WIDTH:
            if not row[x]:
                x += 1
                continue
            start = x
            while x < LOGICAL_WIDTH and row[x]:
                x += 1
            yield start, y, x - start


def write_svg(bitmap: Bitmap) -> None:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {LOGICAL_WIDTH} {LOGICAL_HEIGHT}" '
            f'width="{LOGICAL_WIDTH}" height="{LOGICAL_HEIGHT}" shape-rendering="crispEdges">'
        ),
        "  <title>Book Biscuit boot logo</title>",
        '  <g fill="#000000">',
    ]
    for x, y, width in iter_runs(bitmap):
        lines.append(f'    <rect x="{x}" y="{y}" width="{width}" height="1"/>')
    lines.extend(["  </g>", "</svg>", ""])
    SVG_PATH.write_text("\n".join(lines), encoding="utf-8")


def png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    return (
        struct.pack(">I", len(data))
        + chunk_type
        + data
        + struct.pack(">I", zlib.crc32(chunk_type + data) & 0xFFFFFFFF)
    )


def write_png(bitmap: Bitmap) -> None:
    raw = bytearray()
    for row in bitmap:
        raw.append(0)
        for black in row:
            if black:
                raw.extend((0, 0, 0, 255))
            else:
                raw.extend((255, 255, 255, 0))

    png = bytearray(b"\x89PNG\r\n\x1a\n")
    png.extend(png_chunk(b"IHDR", struct.pack(">IIBBBBB", LOGICAL_WIDTH, LOGICAL_HEIGHT, 8, 6, 0, 0, 0)))
    png.extend(png_chunk(b"IDAT", zlib.compress(bytes(raw), 9)))
    png.extend(png_chunk(b"IEND", b""))
    PNG_PATH.write_bytes(bytes(png))


def rotated_black(bitmap: Bitmap, x: int, y: int) -> bool:
    return bitmap[x][LOGICAL_WIDTH - 1 - y]


def write_header(bitmap: Bitmap) -> None:
    packed = []
    for y in range(LOGICAL_WIDTH):
        for x in range(0, LOGICAL_HEIGHT, 8):
            byte = 0
            for bit in range(8):
                px = x + bit
                if px < LOGICAL_HEIGHT and not rotated_black(bitmap, px, y):
                    byte |= 1 << (7 - bit)
            packed.append(byte)

    lines = [
        "#pragma once",
        "#include <cstdint>",
        "",
        "// Logo bitmap: 24x174, rotated for portrait display via drawIcon()",
        "static const uint8_t Logo[] = {",
    ]
    for index in range(0, len(packed), 16):
        chunk = ", ".join(f"0x{value:02x}" for value in packed[index : index + 16])
        lines.append(f"    {chunk},")
    lines.extend(["};", ""])
    HEADER_PATH.write_text("\n".join(lines), encoding="utf-8")


def print_preview(bitmap: Bitmap) -> None:
    for row in bitmap:
        print("".join("#" if black else "." for black in row))


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Book Biscuit boot logo assets.")
    parser.add_argument("--preview", action="store_true", help="print an ASCII preview after writing assets")
    args = parser.parse_args()

    bitmap = build_logo()
    write_svg(bitmap)
    write_png(bitmap)
    write_header(bitmap)

    if args.preview:
        print_preview(bitmap)


if __name__ == "__main__":
    main()
