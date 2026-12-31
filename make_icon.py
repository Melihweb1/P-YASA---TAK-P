# -*- coding: utf-8 -*-
"""Saf Python ile özel Piyasa Takip uygulama ikonu (.ico + PWA .png) üretir."""
import math
import os
import struct
import zlib

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ICON_PATH = os.path.join(BASE_DIR, "piyasa_takip.ico")
WEB_DIR = os.path.join(BASE_DIR, "web")


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)


def _dist_to_segment(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    if l2 == 0:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def _render_png_bytes(size: int) -> bytes:
    raw_rows = bytearray()
    radius = size * 0.22
    pts = [
        (0.18 * size, 0.72 * size),
        (0.38 * size, 0.54 * size),
        (0.56 * size, 0.62 * size),
        (0.82 * size, 0.28 * size),
    ]
    bars = [
        (0.24, 0.58, 0.78, (59, 130, 246)),
        (0.41, 0.44, 0.74, (16, 185, 129)),
        (0.59, 0.50, 0.76, (239, 68, 68)),
        (0.76, 0.30, 0.68, (16, 185, 129)),
    ]

    for y in range(size):
        raw_rows.append(0)
        for x in range(size):
            cx = max(radius, min(size - 1 - radius, x))
            cy = max(radius, min(size - 1 - radius, y))
            d_corner = math.hypot(x - cx, y - cy)
            if d_corner > radius + 0.8:
                raw_rows.extend((0, 0, 0, 0))
                continue
            alpha = 255 if d_corner <= radius - 0.5 else int(255 * max(0.0, min(1.0, radius + 0.8 - d_corner)))
            t = (x + y) / (2.0 * size)
            r = int(10 + 14 * t)
            g = int(16 + 22 * t)
            b = int(28 + 34 * t)
            if abs(d_corner - (radius - 0.8)) < 1.2 or x in (1, size - 2) or y in (1, size - 2):
                r, g, b = min(255, r + 24), min(255, g + 34), min(255, b + 52)
            for bx, by1, by2, col in bars:
                if abs(x - bx * size) < size * 0.032 and by1 * size <= y <= by2 * size:
                    r = int(r * 0.45 + col[0] * 0.55)
                    g = int(g * 0.45 + col[1] * 0.55)
                    b = int(b * 0.45 + col[2] * 0.55)
            min_d = min(
                _dist_to_segment(x, y, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1])
                for i in range(len(pts) - 1)
            )
            if min_d < size * 0.042:
                mix = max(0.0, 1.0 - min_d / (size * 0.042))
                r = int(r * (1 - mix) + 16 * mix)
                g = int(g * (1 - mix) + 224 * mix)
                b = int(b * (1 - mix) + 152 * mix)
            elif min_d < size * 0.095:
                glow = (1.0 - min_d / (size * 0.095)) * 0.38
                r = int(min(255, r + 16 * glow))
                g = int(min(255, g + 185 * glow))
                b = int(min(255, b + 129 * glow))
            if math.hypot(x - pts[-1][0], y - pts[-1][1]) < size * 0.055:
                r, g, b = 110, 248, 198
            raw_rows.extend((r, g, b, alpha))

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", zlib.compress(bytes(raw_rows), 9))
        + _png_chunk(b"IEND", b"")
    )


def generate_all() -> None:
    os.makedirs(WEB_DIR, exist_ok=True)
    png128 = _render_png_bytes(128)
    ico_header = struct.pack("<HHH", 0, 1, 1)
    ico_entry = struct.pack("<BBBBHHII", 128, 128, 0, 0, 1, 32, len(png128), 22)
    with open(ICON_PATH, "wb") as f:
        f.write(ico_header + ico_entry + png128)

    for sz in (192, 512):
        with open(os.path.join(WEB_DIR, f"icon-{sz}.png"), "wb") as f:
            f.write(_render_png_bytes(sz))
    print("İkonlar oluşturuldu: piyasa_takip.ico, web/icon-192.png, web/icon-512.png")


if __name__ == "__main__":
    generate_all()
