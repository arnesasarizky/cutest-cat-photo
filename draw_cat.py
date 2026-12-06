#!/usr/bin/env python3
"""MILO — the cutest cat photo, drawn from zero with pure stdlib.

A big-centred ginger tabby kitten face in the morning sun: huge amber eyes,
pink nose, whiskers, a butterfly on one ear, paws on the windowsill, a ball
of yarn and a potted plant. Warm palette, dense soft shading, typeset caption.
Writes a 1024x1024 PNG to the path in argv[1] (default /output/entry.png).
No network, no PIL — pure Python rasteriser + zlib PNG writer.
"""
import math
import random
import struct
import sys
import zlib

W = H = 1024
buf = bytearray(W * H * 3)
rng = random.Random(20261206)


def lerp(a, b, t):
    return int(a + (b - a) * t)


def lerp_col(c0, c1, t):
    return (lerp(c0[0], c1[0], t), lerp(c0[1], c1[1], t), lerp(c0[2], c1[2], t))


def _i(x, y):
    return (y * W + x) * 3


def set_px(x, y, r, g, b):
    if 0 <= x < W and 0 <= y < H:
        i = _i(x, y)
        buf[i] = r
        buf[i + 1] = g
        buf[i + 2] = b


def blend_px(x, y, r, g, b, a):
    if 0 <= x < W and 0 <= y < H:
        i = _i(x, y)
        buf[i] = int(buf[i] * (1 - a) + r * a)
        buf[i + 1] = int(buf[i + 1] * (1 - a) + g * a)
        buf[i + 2] = int(buf[i + 2] * (1 - a) + b * a)


def hline(y, x0, x1, col):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0))
    x1 = min(W - 1, int(x1))
    if x0 > x1:
        return
    r, g, b = col
    i = _i(x0, y)
    buf[i:i + (x1 - x0 + 1) * 3] = bytes((r, g, b)) * (x1 - x0 + 1)


def hgrad(y, x0, x1, c0, c1):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0))
    x1 = min(W - 1, int(x1))
    if x0 > x1:
        return
    n = x1 - x0
    for x in range(x0, x1 + 1):
        t = (x - x0) / n if n else 0.0
        i = _i(x, y)
        buf[i] = lerp(c0[0], c1[0], t)
        buf[i + 1] = lerp(c0[1], c1[1], t)
        buf[i + 2] = lerp(c0[2], c1[2], t)


def hblend(y, x0, x1, col, a):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0))
    x1 = min(W - 1, int(x1))
    if x0 > x1:
        return
    r, g, b = col
    for x in range(x0, x1 + 1):
        blend_px(x, y, r, g, b, a)


def ellipse(cx, cy, rx, ry, fn):
    """Call fn(y, x0, x1, t) for each scanline of the ellipse."""
    for y in range(max(0, cy - ry), min(H, cy + ry + 1)):
        t = (y - cy) / ry if ry else 0.0
        dx = rx * math.sqrt(max(0.0, 1.0 - t * t))
        fn(y, int(cx - dx), int(cx + dx), t)


def disc(cx, cy, r, col):
    ellipse(cx, cy, r, r, lambda y, x0, x1, t: hline(y, x0, x1, col))


def disc_blend(cx, cy, r, col, a):
    ellipse(cx, cy, r, r, lambda y, x0, x1, t: hblend(y, x0, x1, col, a))


def triangle(p1, p2, p3, col):
    pts = sorted([p1, p2, p3], key=lambda p: p[1])
    (x1, y1), (x2, y2), (x3, y3) = pts
    for y in range(max(0, y1), min(H, y3 + 1)):
        xs = []
        for (ax, ay), (bx, by) in (((x1, y1), (x2, y2)),
                                   ((x2, y2), (x3, y3)),
                                   ((x1, y1), (x3, y3))):
            if ay == by:
                continue
            if min(ay, by) <= y <= max(ay, by):
                xs.append(ax + (bx - ax) * (y - ay) / (by - ay))
        if len(xs) >= 2:
            hline(y, min(xs), max(xs), col)


def bez(p0, p1, p2, steps=24):
    pts = []
    for s in range(steps + 1):
        t = s / steps
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        pts.append((int(x), int(y)))
    return pts


def thick_curve(pts, w, col):
    for (x, y) in pts:
        disc(x, y, max(1, w // 2), col)


def thick_line(x0, y0, x1, y1, w, col):
    steps = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
    for s in range(steps + 1):
        t = s / steps
        disc(int(x0 + (x1 - x0) * t), int(y0 + (y1 - y0) * t), max(1, w // 2), col)


# ---------------------------------------------------------------- font (5x7)
FONT = {
    "M": ("10001", "11011", "10101", "10001", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "m": ("00000", "00000", "11010", "10101", "10101", "10101", "10101"),
    "i": ("00100", "00000", "01100", "00100", "00100", "00100", "01110"),
    "l": ("01100", "00100", "00100", "00100", "00100", "00100", "01110"),
    "o": ("00000", "00000", "01110", "10001", "10001", "10001", "01110"),
    "f": ("00110", "01001", "01000", "01110", "01000", "01000", "01000"),
    "r": ("00000", "00000", "10110", "11001", "10000", "10000", "10000"),
    "s": ("00000", "00000", "01111", "10000", "01110", "00001", "11110"),
    "t": ("00100", "00100", "01110", "00100", "00100", "00100", "00010"),
    "u": ("00000", "00000", "10001", "10001", "10001", "10011", "01101"),
    "n": ("00000", "00000", "10110", "11001", "10001", "10001", "10001"),
    "b": ("10000", "10000", "10110", "11001", "10001", "10001", "11110"),
    "e": ("00000", "00000", "01110", "10001", "11111", "10000", "01110"),
    "a": ("00000", "00000", "01110", "00001", "01111", "10001", "01111"),
    "h": ("10000", "10000", "10110", "11001", "10001", "10001", "10001"),
    "g": ("00000", "00000", "01111", "10001", "10001", "01111", "00001"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    "-": ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
}


def text_width(s, scale):
    return len(s) * 6 * scale - scale


def draw_text(x, y, s, scale, col):
    cx = x
    for ch in s:
        g = FONT.get(ch, FONT[" "])
        for row in range(7):
            for bit in range(5):
                if g[row][bit] == "1":
                    for dy in range(scale):
                        hline(y + row * scale + dy,
                              cx + bit * scale,
                              cx + bit * scale + scale - 1, col)
        cx += 6 * scale


def draw_text_centred(y, s, scale, col):
    draw_text((W - text_width(s, scale)) // 2, y, s, scale, col)

# ---------------------------------------------------------------- palette
CREAM = (255, 246, 220)
PEACH = (246, 201, 140)
SILL_TOP = (201, 138, 75)
SILL_BOT = (169, 111, 53)
FUR = (232, 155, 78)
FUR_LIGHT = (247, 192, 120)
FUR_DARK = (201, 122, 46)
STRIPE = (180, 100, 31)
INNER_EAR = (242, 160, 168)
NOSE = (232, 122, 138)
BLUSH = (240, 160, 168)
DARK = (107, 58, 20)
PUPIL = (20, 13, 5)
EYE_WHITE = (255, 248, 236)
IRIS_TOP = (138, 90, 16)
IRIS_BOT = (232, 165, 42)
LEAF = (90, 143, 74)
LEAF2 = (127, 176, 105)
POT = (201, 111, 63)
YARN = (224, 120, 86)
YARN_DARK = (180, 80, 47)
TITLE = (138, 90, 26)
SUBTITLE = (122, 74, 34)


def draw_background():
    for y in range(H):
        hline(y, 0, W - 1, lerp_col(CREAM, PEACH, y / (H - 1)))
    # two soft diagonal sunbeams
    for y in range(H):
        c = (500 - y) / 0.5
        d = (820 - y) / 0.5
        hblend(y, c, d, (255, 255, 240), 0.10)
        c2 = (860 - y) / 0.5
        d2 = (1020 - y) / 0.5
        hblend(y, c2, d2, (255, 255, 240), 0.05)
    # bokeh dust, warm and faint
    for _ in range(26):
        x = rng.randint(40, W - 40)
        y = rng.randint(40, 800)
        r = rng.randint(14, 52)
        disc_blend(x, y, r, (255, 244, 214), rng.uniform(0.05, 0.13))


def draw_sill():
    for y in range(880, H):
        hline(y, 0, W - 1, lerp_col(SILL_TOP, SILL_BOT, (y - 880) / 143))
    hline(880, 0, W - 1, (232, 180, 110))
    # wood grain strokes
    for gy in (905, 940, 975, 1005):
        for x in range(0, W, 7):
            wob = int(2 * math.sin(x / 90.0 + gy))
            blend_px(x, gy + wob, 120, 74, 30, 0.25)


def draw_plant():
    # leaves first (behind the pot)
    for (lx, ly, rx, ry, col) in (
            (852, 838, 15, 62, LEAF), (884, 812, 14, 70, LEAF2),
            (912, 818, 14, 66, LEAF), (940, 846, 13, 56, LEAF2),
            (898, 796, 13, 58, LEAF2)):
        ellipse(lx, ly, rx, ry, lambda y, x0, x1, t, c=col: hline(y, x0, x1, c))
    # pot: trapezoid + rim
    triangle((830, 908), (952, 908), (940, 988), POT)
    triangle((830, 908), (940, 988), (842, 988), POT)
    hline(900, 826, 956, (176, 92, 48))
    hline(901, 826, 956, (176, 92, 48))
    hline(902, 826, 956, (176, 92, 48))
    for y in range(903, 989):
        hline(y, 830, 952, POT)


def draw_yarn():
    disc(140, 935, 72, YARN)
    for (p0, p1, p2) in (
            ((78, 900), (140, 880), (202, 905)),
            ((72, 935), (140, 918), (208, 940)),
            ((80, 972), (140, 955), (200, 975)),
            ((100, 1000), (150, 975), (205, 990))):
        thick_curve(bez(p0, p1, p2, 28), 5, YARN_DARK)
    # loose thread curling away
    thick_curve(bez((206, 962), (260, 990), (310, 972), 28), 4, YARN_DARK)


def draw_cat():
    # shoulders, rising from below the frame (narrower than the head's
    # span so the yarn ball and the plant stay visible at the sides)
    ellipse(512, 1080, 360, 300,
            lambda y, x0, x1, t: hline(y, x0, x1, lerp_col(FUR_LIGHT, FUR_DARK, abs(t))))
    # ears (behind the head)
    triangle((300, 168), (212, 336), (398, 336), FUR)
    triangle((724, 168), (626, 336), (812, 336), FUR)
    triangle((300, 205), (248, 318), (352, 318), INNER_EAR)
    triangle((724, 205), (672, 318), (776, 318), INNER_EAR)
    # head with soft vertical shading, lighter in the middle
    ellipse(512, 520, 330, 300,
            lambda y, x0, x1, t: hline(
                y, x0, x1, lerp_col(FUR_LIGHT, FUR, min(1.0, abs(t) * 1.25))))
    # cheek fluff
    ellipse(360, 660, 130, 110,
            lambda y, x0, x1, t: hline(y, x0, x1, FUR_LIGHT))
    ellipse(664, 660, 130, 110,
            lambda y, x0, x1, t: hline(y, x0, x1, FUR_LIGHT))
    # soft centre glow
    ellipse(512, 500, 185, 165,
            lambda y, x0, x1, t: hblend(y, x0, x1, (255, 226, 170), 0.30))
    # forehead stripes
    thick_curve(bez((512, 258), (512, 290), (512, 322), 14), 15, STRIPE)
    thick_curve(bez((468, 262), (460, 292), (452, 326), 14), 14, STRIPE)
    thick_curve(bez((556, 262), (564, 292), (572, 326), 14), 14, STRIPE)
    # cheek stripes
    thick_line(238, 520, 292, 544, 12, STRIPE)
    thick_line(244, 572, 296, 586, 12, STRIPE)
    thick_line(786, 520, 732, 544, 12, STRIPE)
    thick_line(780, 572, 728, 586, 12, STRIPE)
    # blush
    disc_blend(330, 580, 34, BLUSH, 0.28)
    disc_blend(694, 580, 34, BLUSH, 0.28)
    # eyes
    for cx in (400, 624):
        disc(cx, 490, 88, DARK)
        ellipse(cx, 490, 80, 92,
                lambda y, x0, x1, t: hline(y, x0, x1, EYE_WHITE))
        ellipse(cx, 492, 56, 56,
                lambda y, x0, x1, t: hline(
                    y, x0, x1, lerp_col(IRIS_TOP, IRIS_BOT, (y - 436) / 112)))
        ellipse(cx, 492, 17, 48,
                lambda y, x0, x1, t: hline(y, x0, x1, PUPIL))
        disc(cx - 22, 466, 15, (255, 255, 255))
        disc_blend(cx + 20, 514, 6, (255, 255, 255), 0.8)
    # nose: rounded triangle + philtrum + mouth
    triangle((482, 592), (542, 592), (512, 628), NOSE)
    disc(482, 592, 8, NOSE)
    disc(542, 592, 8, NOSE)
    disc(512, 628, 8, NOSE)
    thick_line(512, 628, 512, 652, 5, (122, 59, 46))
    thick_curve(bez((512, 652), (492, 670), (468, 672), 14), 5, (122, 59, 46))
    thick_curve(bez((512, 652), (532, 670), (556, 672), 14), 5, (122, 59, 46))
    # tiny tongue peeking out — the detail that sells the portrait
    ellipse(512, 678, 13, 17,
            lambda y, x0, x1, t: hline(y, x0, x1, (240, 130, 150)))
    # whiskers
    for (sx, sy, ex, ey, bend) in (
            (330, 600, 150, 560, -30), (330, 630, 155, 630, 0),
            (330, 660, 160, 700, 30),
            (694, 600, 874, 560, -30), (694, 630, 869, 630, 0),
            (694, 660, 864, 700, 30)):
        mx, my = (sx + ex) // 2, (sy + ey) // 2 + bend
        for (x, y) in bez((sx, sy), (mx, my), (ex, ey), 30):
            blend_px(x, y, 255, 250, 240, 0.9)
            blend_px(x, y + 1, 255, 250, 240, 0.9)
    # butterfly resting on the right ear
    disc(678, 192, 29, DARK)
    disc(722, 192, 29, DARK)
    disc(682, 214, 21, DARK)
    disc(718, 214, 21, DARK)
    disc(678, 192, 25, (242, 165, 65))
    disc(722, 192, 25, (242, 165, 65))
    disc(682, 214, 17, (242, 165, 65))
    disc(718, 214, 17, (242, 165, 65))
    ellipse(700, 200, 4, 12, lambda y, x0, x1, t: hline(y, x0, x1, (60, 40, 20)))
    thick_line(700, 188, 688, 172, 3, (60, 40, 20))
    thick_line(700, 188, 712, 172, 3, (60, 40, 20))
    # front paws on the sill, with toe beans
    for px in (390, 634):
        ellipse(px, 945, 100, 58,
                lambda y, x0, x1, t: hline(y, x0, x1, FUR_DARK))
        for dx in (-30, 0, 30):
            disc(px + dx, 922, 12, NOSE)
        ellipse(px, 952, 26, 16,
                lambda y, x0, x1, t: hline(y, x0, x1, NOSE))


def draw_caption():
    draw_text_centred(34, "MILO", 5, TITLE)
    draw_text_centred(88, "milo - first sunbeam of the morning", 3, SUBTITLE)


def grain():
    # deterministic per-channel grain on every 2nd pixel: adds palette
    # variety without the incompressible per-pixel noise that broke the
    # 1 MiB gate (a full-pixel grain pass pushed the PNG to 1.6 MB)
    t1 = [rng.randint(-6, 6) for _ in range(256)]
    t2 = [rng.randint(-6, 6) for _ in range(256)]
    t3 = [rng.randint(-6, 6) for _ in range(256)]
    for y in range(0, H, 2):
        for x in range(0, W, 2):
            i = _i(x, y)
            buf[i] = max(0, min(255, buf[i] + t1[(x + y) & 255]))
            buf[i + 1] = max(0, min(255, buf[i + 1] + t2[(x * 7 + y * 3) & 255]))
            buf[i + 2] = max(0, min(255, buf[i + 2] + t3[(x * 3 + y * 11) & 255]))


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw += buf[y * W * 3:(y + 1) * W * 3]
    comp = zlib.compress(bytes(raw), 6)

    def chunk(typ, data):
        c = struct.pack(">I", len(data)) + typ + data
        c += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
        return c

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    draw_background()
    draw_sill()
    draw_plant()
    draw_yarn()
    draw_cat()
    draw_caption()
    grain()
    write_png(out)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
