#!/usr/bin/env python3
"""Sofa Fluff Denial: a golden retriever, proudly innocent, amid exploded
sofa-cushion fluff. Pure-stdlib editorial-cartoon renderer: supersampled
scanline rasterisation of polygons/ellipses, box downsample, hand-rolled
PNG encoder (zlib + struct). Deterministic (fixed seed)."""
import math
import os
import random
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024
CW, CH = W * S, H * S
rng = random.Random(20261216)

# palette -----------------------------------------------------------------
INK      = (74, 44, 28)
WALL_TOP = (250, 226, 190)
WALL_BOT = (243, 200, 152)
FLOOR    = (176, 116, 72)
FLOOR_D  = (146, 90, 52)
RUG      = (178, 74, 58)
RUG_IN   = (205, 108, 76)
SOFA     = (62, 118, 128)
SOFA_D   = (44, 90, 100)
SOFA_L   = (92, 148, 156)
TEAR     = (238, 230, 214)
FLUFF    = (255, 252, 246)
FLUFF_SH = (226, 214, 196)
GOLD     = (232, 168, 76)
GOLD_D   = (196, 128, 48)
GOLD_L   = (248, 202, 122)
CREAM    = (253, 238, 206)
NOSE     = (52, 36, 34)
PINK     = (240, 140, 140)

buf = bytearray(CW * CH * 3)


def put_span(y, x0, x1, col):
    if y < 0 or y >= CH:
        return
    x0 = max(0, x0); x1 = min(CW - 1, x1)
    if x1 < x0:
        return
    i = (y * CW + x0) * 3
    n = x1 - x0 + 1
    buf[i:i + n * 3] = bytes(col) * n


def blend_span(y, x0, x1, col, a):
    if y < 0 or y >= CH:
        return
    x0 = max(0, x0); x1 = min(CW - 1, x1)
    ia = 1.0 - a
    for x in range(x0, x1 + 1):
        i = (y * CW + x) * 3
        buf[i]     = int(buf[i] * ia + col[0] * a)
        buf[i + 1] = int(buf[i + 1] * ia + col[1] * a)
        buf[i + 2] = int(buf[i + 2] * ia + col[2] * a)


def poly(pts, col, alpha=1.0):
    """Scanline polygon fill. pts in 1024-space."""
    p = [(x * S, y * S) for x, y in pts]
    ys = [q[1] for q in p]
    y0, y1 = int(min(ys)), int(max(ys))
    n = len(p)
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            ax, ay = p[i]; bx, by = p[(i + 1) % n]
            if (ay <= yc < by) or (by <= yc < ay):
                xs.append(ax + (yc - ay) * (bx - ax) / (by - ay))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            if alpha >= 1.0:
                put_span(y, int(xs[i]), int(xs[i + 1]), col)
            else:
                blend_span(y, int(xs[i]), int(xs[i + 1]), col, alpha)


def ellipse(cx, cy, rx, ry, col, rot=0.0, alpha=1.0):
    pts = []
    steps = 64
    cr, sr = math.cos(rot), math.sin(rot)
    for i in range(steps):
        t = 2 * math.pi * i / steps
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
    poly(pts, col, alpha)


def circle(cx, cy, r, col, alpha=1.0):
    ellipse(cx, cy, r, r, col, 0.0, alpha)


def line(pts, width, col, alpha=1.0):
    """Thick polyline with round joints (disc at each vertex)."""
    hw = width / 2.0
    for i in range(len(pts) - 1):
        ax, ay = pts[i]; bx, by = pts[i + 1]
        dx, dy = bx - ax, by - ay
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln * hw, dx / ln * hw
        poly([(ax + nx, ay + ny), (bx + nx, by + ny),
              (bx - nx, by - ny), (ax - nx, ay - ny)], col, alpha)
    for x, y in pts:
        circle(x, y, hw, col, alpha)


def outline(pts, width, col=INK, alpha=1.0):
    line(list(pts) + [pts[0]], width, col, alpha)


def bez(p0, p1, p2, p3, steps=28):
    out = []
    for i in range(steps + 1):
        t = i / steps; u = 1 - t
        out.append((u**3 * p0[0] + 3 * u * u * t * p1[0] +
                    3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] +
                    3 * u * t * t * p2[1] + t**3 * p3[1]))
    return out


def blob(cx, cy, rx, ry, wobble=0.16, seed=0, phase=0.0):
    r = random.Random(seed)
    pts = []
    steps = 40
    w1, w2 = r.uniform(2, 4), r.uniform(5, 8)
    for i in range(steps):
        t = 2 * math.pi * i / steps
        k = 1 + wobble * math.sin(w1 * t + phase) + wobble * 0.6 * math.sin(w2 * t + phase * 2)
        pts.append((cx + rx * k * math.cos(t), cy + ry * k * math.sin(t)))
    return pts


def rrect(x, y, w, h, r):
    pts = []
    for cx, cy, a0 in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0),
                       (x + r, y + h - r, 90), (x + r, y + r, 180)):
        for i in range(9):
            t = math.radians(a0 + i * 11.25)
            pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
    return pts


# tiny 5x7 bitmap font (only the glyphs the speech bubble needs) ---------
FONT = {
    'I': ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    't': ["00100", "00100", "01110", "00100", "00100", "00101", "00010"],
    'w': ["00000", "00000", "10001", "10001", "10101", "10101", "01010"],
    'a': ["00000", "00000", "01110", "00001", "01111", "10001", "01111"],
    's': ["00000", "00000", "01111", "10000", "01110", "00001", "11110"],
    'l': ["01100", "00100", "00100", "00100", "00100", "00100", "01110"],
    'i': ["00100", "00000", "01100", "00100", "00100", "00100", "01110"],
    'k': ["10000", "10000", "10010", "10100", "11000", "10100", "10010"],
    'e': ["00000", "00000", "01110", "10001", "11111", "10000", "01110"],
    'h': ["10000", "10000", "10110", "11001", "10001", "10001", "10001"],
    'n': ["00000", "00000", "10110", "11001", "10001", "10001", "10001"],
    'g': ["00000", "01111", "10001", "10001", "01111", "00001", "01110"],
    'o': ["00000", "00000", "01110", "10001", "10001", "10001", "01110"],
    'r': ["00000", "00000", "10110", "11001", "10000", "10000", "10000"],
    '.': ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    ' ': ["00000"] * 7,
}


def text(x, y, s, scale, col=INK):
    cx = x
    for ch in s:
        glyph = FONT[ch]
        for row in range(7):
            for c in range(5):
                if glyph[row][c] == '1':
                    poly(rrect(cx + c * scale, y + row * scale,
                               scale * 1.06, scale * 1.06, scale * 0.32), col)
        cx += scale * 6.2
    return cx - x


def text_width(s, scale):
    return len(s) * scale * 6.2 - scale * 1.2


def fluff_puff(cx, cy, r, seed, shadow=True):
    """One cottony puff: shaded base, white lobes, soft ink flecks."""
    if shadow:
        ellipse(cx + r * 0.10, cy + r * 0.34, r * 0.95, r * 0.62, FLUFF_SH)
    rr = random.Random(seed)
    lobes = [(0, 0, 0.78), (-0.55, 0.16, 0.55), (0.55, 0.14, 0.58),
             (-0.28, -0.38, 0.52), (0.30, -0.36, 0.50), (0, 0.30, 0.60)]
    for dx, dy, k in lobes:
        jx = rr.uniform(-0.08, 0.08) * r
        circle(cx + dx * r + jx, cy + dy * r, r * k, FLUFF)
    for _ in range(3):
        fx = cx + rr.uniform(-0.6, 0.6) * r
        fy = cy + rr.uniform(-0.3, 0.45) * r
        line([(fx, fy), (fx + rr.uniform(6, 14), fy + rr.uniform(-3, 3))],
             2.6, FLUFF_SH)


def feather(cx, cy, length, angle, seed):
    cr, sr = math.cos(angle), math.sin(angle)
    ellipse(cx, cy, length / 2, length * 0.16, FLUFF, angle)
    line([(cx - cr * length * 0.55, cy - sr * length * 0.55),
          (cx + cr * length * 0.5, cy + sr * length * 0.5)], 2.4, FLUFF_SH)
    rr = random.Random(seed)
    for _ in range(4):
        t = rr.uniform(-0.35, 0.4)
        bx, by = cx + cr * length * t, cy + sr * length * t
        line([(bx, by), (bx - sr * length * 0.13 + cr * 6,
                          by + cr * length * 0.13 + sr * 6)], 2.0, FLUFF_SH)


def spring(x, y, h, w=16):
    pts = [(x, y)]
    steps = 6
    for i in range(1, steps):
        pts.append((x + (w if i % 2 else -w), y - h * i / steps))
    pts.append((x, y - h))
    line(pts, 5, (120, 124, 132))
    line(pts, 2, (196, 200, 208))


def cushion(cx, cy, w, h, rot, torn_side):
    """A sofa cushion half, rotated; torn_side -1 left / +1 right jagged edge."""
    cr, sr = math.cos(rot), math.sin(rot)

    def tr(px, py):
        return (cx + px * cr - py * sr, cy + px * sr + py * cr)
    hw, hh = w / 2, h / 2
    jag = []
    n = 7
    for i in range(n + 1):
        py = -hh + h * i / n
        px = torn_side * hw + (18 if i % 2 else -14) * torn_side
        jag.append((px, py))
    if torn_side > 0:
        pts = [tr(-hw, -hh), tr(hw - 10, -hh)] + [tr(*p) for p in jag[1:-1]] + \
              [tr(hw - 10, hh), tr(-hw, hh)]
    else:
        pts = [tr(hw, -hh), tr(hw, hh), tr(-hw + 10, hh)] + \
              [tr(*p) for p in reversed(jag[1:-1])] + [tr(-hw + 10, -hh)]
    poly(pts, SOFA)
    # inner panel + piping hint
    inner = [tr(-hw + 22, -hh + 20), tr(hw - 30, -hh + 20),
             tr(hw - 30, hh - 20), tr(-hw + 22, hh - 20)]
    if torn_side < 0:
        inner = [tr(-hw + 40, -hh + 20), tr(hw - 22, -hh + 20),
                 tr(hw - 22, hh - 20), tr(-hw + 40, hh - 20)]
    poly(inner, SOFA_L)
    outline(pts, 6)
    for bx in (-hw * 0.45, 0, hw * 0.45):                # tufting buttons
        px, py = tr(bx, 0)
        circle(px, py, 8, SOFA_D)
    seam = [tr(-hw + 22, -hh + 20), tr(hw - 30, -hh + 20),
            tr(hw - 30, hh - 20), tr(-hw + 22, hh - 20)]
    outline(seam, 3, SOFA_D)
    # stuffing bursting from the torn edge
    for i in range(5):
        py = -hh + h * (i + 0.5) / 5
        ex, ey = tr(torn_side * hw, py)
        fluff_puff(ex + torn_side * 22 * cr, ey + torn_side * 22 * sr,
                   rng.uniform(34, 48), seed=int(cx + i * 37))


def room():
    # wall gradient
    for y in range(0, 700):
        t = y / 700
        col = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                    for i in range(3))
        poly([(0, y), (1024, y), (1024, y + 1), (0, y + 1)], col)
    # floor + planks
    poly([(0, 700), (1024, 700), (1024, 1024), (0, 1024)], FLOOR)
    for i, y in enumerate(range(728, 1024, 44)):
        line([(0, y), (1024, y)], 3, FLOOR_D)
        for x in range((i * 173) % 340, 1024, 340):
            line([(x, y), (x - 14, y + 44)], 3, FLOOR_D)
    line([(0, 700), (1024, 700)], 6, (196, 140, 96))
    # rug
    ellipse(512, 905, 470, 118, RUG)
    ellipse(512, 905, 420, 98, RUG_IN)
    ellipse(512, 905, 350, 76, RUG)
    # tilted picture frame, top-left (collateral damage)
    fr = [(86, 108), (286, 76), (306, 248), (106, 282)]
    poly(fr, (146, 94, 54)); outline(fr, 6)
    inner = [(108, 124), (272, 98), (288, 234), (124, 262)]
    poly(inner, (196, 224, 232))
    ellipse(198, 168, 34, 34, (250, 214, 110))          # sun in the painting
    poly([(112, 258), (176, 196), (228, 240), (262, 206), (284, 230),
          (286, 252)], (116, 168, 110))                 # hills
    line([(150, 108), (196, 176), (178, 196), (226, 252)], 3, INK)  # crack
    # floor lamp behind the sofa's right end, shade knocked askew
    line([(952, 700), (930, 430)], 10, (96, 70, 52))
    shade = [(862, 306), (972, 282), (990, 398), (878, 428)]
    poly(shade, (240, 176, 92)); outline(shade, 6)
    poly([(878, 428), (990, 398), (978, 376), (890, 404)], (250, 206, 140))
    line([(880, 330), (984, 306)], 4, (214, 146, 70))
    # wall clock, hands at "just now", knocked crooked
    circle(322, 122, 42, (255, 250, 238)); outline(
        [(322 + 42 * math.cos(a), 122 + 42 * math.sin(a))
         for a in [i * math.pi / 16 for i in range(32)]], 6)
    line([(322, 122), (316, 94)], 6, INK)
    line([(322, 122), (346, 134)], 6, INK)
    circle(322, 122, 6, INK)


def sofa_wreck():
    # sofa back, sagging, behind the dog
    back = rrect(96, 452, 832, 250, 56)
    poly(back, SOFA_D)
    poly(rrect(116, 470, 792, 214, 46), SOFA)
    outline(back, 7)
    # crater in the middle where the cushion used to be
    crater = blob(512, 600, 252, 104, 0.13, seed=7)
    poly(crater, (38, 74, 84))
    outline(crater, 5, (30, 60, 70))
    # exposed springs in the crater
    for x, h in ((330, 84), (392, 74), (462, 96), (540, 88), (618, 70),
                 (692, 92)):
        spring(x, 668, h)
    # seat base + arms
    poly(rrect(84, 648, 856, 128, 40), SOFA_D)
    outline(rrect(84, 648, 856, 128, 40), 7)
    for ax in (84, 828):
        poly(rrect(ax, 540, 112, 236, 44), SOFA)
        outline(rrect(ax, 540, 112, 236, 44), 7)
        poly(rrect(ax + 16, 558, 80, 120, 34), SOFA_L)
    # stubby legs
    for lx in (150, 838):
        poly([(lx, 772), (lx + 36, 772), (lx + 30, 812), (lx + 6, 812)],
             (96, 64, 40))
    # the two cushion halves, blasted to either side, mid-air tilt
    cushion(182, 482, 264, 164, -0.44, +1)
    cushion(850, 470, 264, 164, 0.48, -1)
    # burst lines radiating from the crater
    for ang in (-2.7, -2.25, -1.85, -1.25, -0.85, -0.42):
        x0 = 512 + 268 * math.cos(ang); y0 = 596 + 150 * math.sin(ang)
        x1 = 512 + 330 * math.cos(ang); y1 = 596 + 196 * math.sin(ang)
        line([(x0, y0), (x1, y1)], 7, (214, 140, 70))


def dog():
    # tail sweeping out to the right, feathered, tip held high-ish
    tail = (bez((668, 796), (800, 742), (884, 766), (906, 846)) +
            bez((906, 846), (820, 896), (716, 878), (656, 852))[1:])
    poly(tail, GOLD_D); outline(tail, 6)
    tip = blob(872, 812, 48, 36, 0.2, seed=31)
    poly(tip, GOLD_L)
    for i in range(4):
        line(bez((700 + i * 30, 812 + i * 10), (788 + i * 24, 788 + i * 12),
                 (852 + i * 12, 812 + i * 8), (884, 838)), 4, GOLD)
    # haunches / sitting body
    body = blob(512, 724, 224, 208, 0.05, seed=5)
    poly(body, GOLD); outline(body, 7)
    ellipse(356, 742, 74, 150, GOLD_D, 0.22)            # side shading
    ellipse(668, 742, 74, 150, GOLD_D, -0.22)
    ellipse(512, 716, 196, 182, GOLD)
    # hind paws peeking out at the sides
    for px, rot in ((322, -0.35), (702, 0.35)):
        ellipse(px, 912, 74, 40, GOLD_L, rot)
        outline([(px + 74 * math.cos(a) * math.cos(rot) -
                  40 * math.sin(a) * math.sin(rot),
                  912 + 74 * math.cos(a) * math.sin(rot) +
                  40 * math.sin(a) * math.cos(rot))
                 for a in [i * math.pi / 20 for i in range(40)]], 5)
        for k in (-26, 0, 26):
            line([(px + k, 886), (px + k * 1.15, 910)], 4, GOLD_D)
    # cream chest bib
    chest = (bez((512, 548), (618, 586), (636, 730), (600, 852)) +
             bez((600, 852), (556, 892), (468, 892), (424, 852))[1:] +
             bez((424, 852), (388, 730), (406, 586), (512, 548))[1:])
    poly(chest, CREAM)
    for i in range(5):                                   # chest feathering
        y = 640 + i * 46
        line(bez((452, y), (500, y + 26), (524, y + 26), (572, y)), 4,
             (238, 214, 168))
    # front legs, ramrod straight, paws placed *very* neatly together
    for lx in (446, 524):
        leg = rrect(lx, 676, 54, 232, 26)
        poly(leg, GOLD_L); outline(leg, 6)
        ellipse(lx + 27, 914, 42, 26, CREAM)
        outline([(lx + 27 + 42 * math.cos(a), 914 + 26 * math.sin(a))
                 for a in [i * math.pi / 20 for i in range(40)]], 5)
        for k in (-14, 14):
            line([(lx + 27 + k, 896), (lx + 27 + k, 918)], 4, GOLD_D)
    # neck ruff zigzag
    ruff = []
    for i in range(13):
        a = math.pi * (0.08 + 0.84 * i / 12)
        r = 196 if i % 2 == 0 else 158
        ruff.append((512 + r * math.cos(a), 486 + r * 0.72 * math.sin(a)))
    poly(ruff + [(512, 470)], GOLD_L)
    # ears: long, floppy, darker, framing the face
    for ex, rot in ((352, 0.30), (672, -0.30)):
        ellipse(ex, 448, 64, 148, GOLD_D, rot)
        outline([(ex + 64 * math.cos(a) * math.cos(rot) -
                  148 * math.sin(a) * math.sin(rot),
                  448 + 64 * math.cos(a) * math.sin(rot) +
                  148 * math.sin(a) * math.cos(rot))
                 for a in [i * math.pi / 24 for i in range(48)]], 6)
        ellipse(ex, 462, 38, 112, GOLD, rot)
        for i in range(3):
            line(bez((ex - 18 + i * 18, 372), (ex - 26 + i * 20, 470),
                     (ex - 14 + i * 18, 540), (ex - 4 + i * 14, 584)),
                 4, GOLD_D)
    # head, chin up
    head = blob(512, 402, 172, 156, 0.04, seed=9)
    poly(head, GOLD); outline(head, 7)
    ellipse(512, 330, 128, 82, GOLD_L)                   # forehead light
    ellipse(404, 478, 62, 56, GOLD_L)                    # cheeks
    ellipse(620, 478, 62, 56, GOLD_L)
    # red collar + tag (a Very Good Boy, obviously)
    collar = (bez((404, 536), (470, 576), (554, 576), (620, 536)) +
              bez((620, 536), (556, 600), (468, 600), (404, 536))[1:])
    poly(collar, (196, 62, 54)); outline(collar, 5)
    circle(512, 592, 20, (246, 198, 92)); outline(
        [(512 + 20 * math.cos(a), 592 + 20 * math.sin(a))
         for a in [i * math.pi / 12 for i in range(24)]], 4)
    circle(512, 592, 6, (196, 140, 40))
    # muzzle
    ellipse(512, 492, 96, 66, CREAM)
    outline([(512 + 96 * math.cos(a), 492 + 66 * math.sin(a))
             for a in [i * math.pi / 24 for i in range(48)]], 5,
            (196, 150, 92))
    # nose, held high
    nose = blob(512, 462, 36, 26, 0.06, seed=3)
    poly(nose, NOSE); outline(nose, 4)
    ellipse(498, 452, 12, 7, (150, 128, 124), -0.4)
    line([(512, 486), (512, 504)], 5, INK)
    # the smug little denial smile: closed, one corner lifted
    line(bez((512, 504), (478, 528), (446, 526), (430, 506)), 6, INK)
    line(bez((512, 504), (546, 530), (582, 524), (596, 498)), 6, INK)
    circle(430, 506, 5, INK); circle(596, 498, 5, INK)
    # eyes glancing sideways, away from the evidence
    for ex in (444, 580):
        ellipse(ex, 396, 31, 36, (255, 255, 255))
        outline([(ex + 31 * math.cos(a), 396 + 36 * math.sin(a))
                 for a in [i * math.pi / 20 for i in range(40)]], 5)
        circle(ex - 13, 384, 14, NOSE)                   # pupil up-left
        circle(ex - 17, 378, 5, (255, 255, 255))
        line(bez((ex - 32, 382), (ex - 10, 356), (ex + 18, 356),
                 (ex + 32, 380)), 7, INK)                # eyelid
    # eyebrows: raised, innocent, one higher than the other
    line(bez((402, 338), (434, 314), (470, 312), (492, 332)), 9, GOLD_D)
    line(bez((532, 322), (562, 298), (600, 298), (622, 320)), 9, GOLD_D)
    # blush
    ellipse(392, 478, 34, 20, PINK, 0, 0.45)
    ellipse(632, 478, 34, 20, PINK, 0, 0.45)
    # incriminating fluff: on the head, the ear, the chest
    fluff_puff(512, 238, 44, seed=101, shadow=False)
    fluff_puff(452, 262, 30, seed=102, shadow=False)
    fluff_puff(676, 372, 30, seed=103, shadow=False)
    fluff_puff(560, 668, 26, seed=104, shadow=False)
    fluff_puff(606, 506, 20, seed=105, shadow=False)     # by the mouth corner


def fluff_field():
    # airborne puffs + feathers all over the room
    spots = [(150, 360, 40), (262, 300, 30), (368, 210, 34), (660, 196, 30),
             (782, 300, 42), (892, 500, 36), (120, 596, 38), (902, 640, 34),
             (300, 640, 30), (726, 648, 32), (196, 452, 26), (838, 404, 26),
             (430, 150, 26), (612, 128, 24)]
    for i, (x, y, r) in enumerate(spots):
        fluff_puff(x, y, r, seed=200 + i)
    for i in range(16):
        x = rng.uniform(70, 954); y = rng.uniform(120, 660)
        if 330 < x < 694 and 230 < y < 580:
            continue                                     # keep the face clear
        feather(x, y, rng.uniform(44, 76), rng.uniform(0, 6.28), seed=300 + i)
    # drifts piled on the rug and floor
    drifts = [(140, 880, 74), (268, 946, 84), (416, 982, 66), (648, 978, 70),
              (806, 940, 86), (922, 866, 70), (96, 790, 56), (936, 776, 58),
              (330, 896, 46), (700, 892, 46)]
    for i, (x, y, r) in enumerate(drifts):
        fluff_puff(x, y, r, seed=400 + i)
    for i in range(10):
        feather(rng.uniform(80, 944), rng.uniform(800, 980),
                rng.uniform(48, 80), rng.uniform(-0.5, 0.5), seed=500 + i)
    # torn fabric scraps
    for i, (x, y, rot) in enumerate(((212, 828, 0.4), (800, 846, -0.5),
                                     (366, 936, 0.2), (118, 700, 0.9))):
        cr, sr = math.cos(rot), math.sin(rot)
        pts = [(x + px * cr - py * sr, y + px * sr + py * cr)
               for px, py in ((-52, -20), (48, -30), (30, 14), (54, 30),
                              (-6, 22), (-40, 34))]
        poly(pts, SOFA); outline(pts, 5)
        fluff_puff(x, y - 6, 26, seed=600 + i)


def speech():
    # bubble top-right of the head, tail pointing at the smug mouth
    lines = ["It was like that", "when I got here."]
    scale = 5.4
    tw = max(text_width(s, scale) for s in lines)
    bw, bh = tw + 64, 118
    bx, by = 1024 - bw - 36, 44
    tail = [(bx + 44, by + bh - 8), (656, 308), (bx + 104, by + bh - 4)]
    poly(tail, (255, 255, 255))
    line([(bx + 44, by + bh - 8), (656, 308)], 6, INK)
    line([(656, 308), (bx + 104, by + bh - 4)], 6, INK)
    bub = rrect(bx, by, bw, bh, 42)
    poly(bub, (255, 255, 255)); outline(bub, 6)
    poly([(bx + 40, by + bh - 14), (bx + 108, by + bh - 14),
          (bx + 108, by + bh - 2), (bx + 40, by + bh - 2)], (255, 255, 255))
    for i, s in enumerate(lines):
        text(bx + (bw - text_width(s, scale)) / 2, by + 26 + i * 48,
             s, scale)


def render():
    room()
    sofa_wreck()
    dog()
    fluff_field()
    speech()
    # a last puff drifting in front of the rug edge, for depth
    fluff_puff(512, 1012, 46, seed=777)


def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            r = g = b = 0
            for dy in range(S):
                base = ((y * S + dy) * CW + x * S) * 3
                for dx in range(S):
                    i = base + dx * 3
                    r += buf[i]; g += buf[i + 1]; b += buf[i + 2]
            o = (y * W + x) * 3
            n = S * S
            out[o] = r // n; out[o + 1] = g // n; out[o + 2] = b // n
    return bytes(out)


def png_bytes(rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main():
    render()
    data = png_bytes(downsample())
    path = os.environ.get("ENTRY_OUT", "/output/entry.png")
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
    except OSError:
        with open("entry.png", "wb") as f:
            f.write(data)
    print("wrote", len(data), "bytes")


if __name__ == "__main__":
    main()
