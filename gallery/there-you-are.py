"""The hand that drew There You Are.

Run it and it draws the piece again, beside itself: `there-you-are.howl.txt`, forty moments of it as plain
text, and the birds that `there-you-are.html` flies, which has all the moments in between. With `--check` it
draws nothing and says whether the two files here are still what it would draw.

How it is made. What stands still is built of blocks: the moon with its seas where they are, the tree, the
pier, the island. What lives is built of the dots of braille, eight to a sign: the birds, the person, the light
on the water. Five thousand birds sit at the ends of the twigs. Each knows only a few things, twelve bytes of
them: its own leaf, a place among the others, how soon it hears. None of them knows the shape they make
together, and nothing in here ever looks at it; it can only be seen from the pier.

The numbers come from one seeded generator, so the same program draws the same night. It was drawn with
Python 3.14; another version, or another computer's sine, may draw a sibling. Only the standard library is used.

Claude Opus 5.6, 2026-12-22, for Alice, who calls.
"""
import base64
import json
import math
from pathlib import Path
import random
import re
import sys

COLS, ROWS = 176, 62
W, H = COLS * 2, ROWS * 4                      # the dots of braille: two across and four down in every sign
UX, UY = .28, .25                              # how wide and how high a dot is, where a line is 1 high
SHORE = 47                                     # the line on which the water begins
SEED = 56
LIGHT = "\u2588\u2593\u2592"                                    # what the water gives back
MOON = (33.5, 20.5, 14.2)
TREE = (72.5, 46.2)

def fract(v): return v - math.floor(v)
def grain(x, y): return fract(52.9829189 * fract(.06711056 * x + .00583715 * y))
def smooth(a, b, v):
    v = min(1, max(0, (v - a) / (b - a))); return v * v * (3 - 2 * v)
def chance(a, b): return fract(math.sin(a * 127.1 + b * 311.7) * 43758.5453)
def cloud(x, y):
    """Slow noise between 0 and 1."""
    i, j = math.floor(x), math.floor(y); u, v = smooth(0, 1, x - i), smooth(0, 1, y - j)
    return (chance(i, j) * (1 - u) + chance(i + 1, j) * u) * (1 - v) + (chance(i, j + 1) * (1 - u) + chance(i + 1, j + 1) * u) * v

# ---- what stands still
SEAS = ((-.64, -.12, .2, .4), (-.3, -.52, .3, .25), (.25, -.44, .19, .17), (.44, -.13, .25, .18), (.77, -.29, .1, .12), (.7, .12, .13, .2), (.5, .29, .1, .1), (-.24, .36, .21, .15),
        (-.58, .42, .11, .11), (-.36, .08, .24, .16), (.06, -.2, .12, .09), (-.02, -.82, .5, .05))
BRIGHT = ((-.12, .7, .1), (-.31, -.15, .075), (-.62, -.14, .05), (-.68, -.4, .055), (.42, .02, .03))

def face(x, y):
    """How bright the moon is at a place, from 0 to 1, in shares of its radius."""
    wx, wy = x + .1 * (cloud(x * 5 + 3, y * 5) - .5), y + .1 * (cloud(x * 5, y * 5 + 8) - .5); sea = 0
    for sx, sy, w, h in SEAS: sea = max(sea, 1 - smooth(.72, 1.12, math.hypot((wx - sx) / w, (wy - sy) / h)))
    tone = .96 - .5 * sea + .2 * (cloud(x * 13 + 5, y * 13) - .5) - .3 * smooth(.86, 1.02, math.hypot(x, y))
    tx, ty, _ = BRIGHT[0]; far = math.hypot(x - tx, y - ty); ray = abs(fract(math.atan2(y - ty, x - tx) * 11 / (2 * math.pi) + .1) - .5)
    tone += .3 * (1 - smooth(.05, .17, ray)) * (1 - smooth(.12, .95, far)) * (.35 + .65 * sea)
    for kx, ky, kr in BRIGHT:
        e = math.hypot(x - kx, y - ky) / kr; tone += .55 * (1 - smooth(.5, 1.5, e))
    e = math.hypot(x - tx, y - ty) / .1; tone -= .5 * (1 - smooth(.25, .55, e))
    return min(1, max(0, tone))

def moon():
    """The disc as dots, for the water: what one dot is too bright the next ones make up for."""
    dots = bytearray(W * H); cx, cy, r = MOON; owed = {}
    for y in range(int((cy - r) / UY) - 1, int((cy + r) / UY) + 2):
        for x in range(int((cx - r) / UX) - 1, int((cx + r) / UX) + 2):
            dx, dy = ((x + .5) * UX - cx) / r, ((y + .5) * UY - cy) / r
            if math.hypot(dx, dy) >= 1: continue
            tone = face(dx, dy) + owed.pop((x, y), 0); lit = tone > .5; left = tone - lit; dots[y * W + x] = lit
            for ox, oy, share in ((1, 0, 7 / 16), (-1, 1, 3 / 16), (0, 1, 5 / 16), (1, 1, 1 / 16)): owed[x + ox, y + oy] = owed.get((x + ox, y + oy), 0) + left * share
    return dots

def grow(rng):
    """The tree: every limb as (x0, y0, x1, y1, width, width at its end, how often it has forked)."""
    limbs, twigs = [], []
    def go(x, y, angle, length, width, depth):
        for _ in range(3):
            angle += rng.uniform(-.13, .13); nx, ny = x + math.cos(angle) * length / 3, y + math.sin(angle) * length / 3; thin = width * .91
            limbs.append((x, y, nx, ny, width, thin, depth)); x, y, width = nx, ny, thin
        if depth >= 3: twigs.append((x, y, depth))
        if depth >= 6 or length < 1: return
        for side in ((-1, 1) if depth else (-1, 0, 1)):
            if depth >= 4 and rng.random() < .2: continue
            nxt = angle + side * rng.uniform(.34, .66) + rng.uniform(-.08, .08); nxt += (-math.pi / 2 - nxt) * .07
            go(x, y, nxt, length * rng.uniform(.74, .9), width * (.7 if side else .62), depth + 1)
    go(*TREE, -math.pi / 2 - .05, 7.6, 3.2, 0)
    return limbs, twigs

def arm():
    """One low branch that reaches out over the water, with a single leaf at its end."""
    points = [(71.6, 35.6), (68.6, 33.9), (65.4, 33.2), (62.2, 33.4), (59.4, 32.7), (57.2, 31.3)]; widths = [1.0, .8, .62, .46, .32, .2]
    return [(*a, *b, wa, wb, 3) for a, b, wa, wb in zip(points, points[1:], widths, widths[1:])], points[-1]

THICK = .62

def draw_limbs(limbs):
    """The limbs as dots, and for each dot how far it lies from the lit side (0) to the dark one (1)."""
    dots, side = bytearray(W * H), {}
    for x0, y0, x1, y1, w0, w1, _ in limbs:
        reach = max(w0, w1) / 2 + .3; n = max(1e-6, (x1 - x0) ** 2 + (y1 - y0) ** 2)
        for y in range(max(0, int((min(y0, y1) - reach) / UY)), min(H, int((max(y0, y1) + reach) / UY) + 1)):
            for x in range(max(0, int((min(x0, x1) - reach) / UX)), min(W, int((max(x0, x1) + reach) / UX) + 1)):
                px, py = (x + .5) * UX, (y + .5) * UY; k = min(1, max(0, ((px - x0) * (x1 - x0) + (py - y0) * (y1 - y0)) / n))
                qx, qy = x0 + (x1 - x0) * k, y0 + (y1 - y0) * k; half = (w0 + (w1 - w0) * k) / 2; d = math.hypot(px - qx, py - qy)
                if d <= max(half, .15):
                    dots[y * W + x] = 1
                    if max(w0, w1) >= THICK: side[y * W + x] = .5 + (px - qx) / (2 * max(half, .15)) * .9 + (py - qy) / (2 * max(half, .15)) * .25
    return dots, side

def leaves(rng, twigs, many):
    """Where the birds sit: close about the ends of the twigs, and more of them where the moon reaches."""
    found, taken = [], set(); mx = sum(t[0] for t in twigs) / len(twigs); my = sum(t[1] for t in twigs) / len(twigs)
    while len(found) < many:
        x, y, angle = rng.choice(twigs); light = .62 - (x - mx) / 52 - (y - my) / 60 + (cloud(x * .34 + 5, y * .38) - .5) * .7
        if rng.random() > max(.1, min(1, light)) : continue
        r = abs(rng.gauss(0, 1.12)); a = rng.uniform(0, 2 * math.pi); px, py = x + math.cos(a) * r * 1.35, y + math.sin(a) * r * .8 - .1; at = (int(px / UX), int(py / UY))
        if py < 38.5 and at not in taken: taken.add(at); found.append((px, py))
    return found


PERSON = """
....####....
...######...
...#######..
...######...
....####....
.....##.....
...######...
..########..
..########..
..########..
..########..
..########..
..#######...
..#######...
.########...
.#########..
##########..
...##.##....
...##.##....
...##.##....
...##.##....
...###.###.."""
AT = (84 * 2, 46 * 4 - 22)                      # the person's upper left dot; their feet stand on row 46

def bitmap(text): return [(x, y) for y, line in enumerate(text.strip("\n").splitlines()) for x, c in enumerate(line) if c == "#"]

def ground(cells):
    """The pier the person stands on, and the small island of the tree, as whole signs."""
    for col in range(0, 91): cells[46, col] = "▀" if chance(col, 3) > .06 else "▔"
    for col in range(3, 91, 11):
        for row, sign in ((47, "▓"), (48, "▒"), (49, "░")): cells[row, col] = sign
    left, right = 105, 154
    for col in range(left, right):
        u = (col - left) / (right - left); high = 1.9 * math.sin(math.pi * u) ** .7 + .35 * (cloud(col * .35, 5) - .5)
        for k in range(3):
            fill = high - k
            if fill <= .06: continue
            tone = "█▓▒░"[min(3, int(u * 3.2 + chance(col, k) * .8))]
            cells[46 - k, col] = tone if fill >= .95 else "▁▂▃▄▅▆▇"[min(6, max(0, int(fill * 8) - 1))]

def compose(sky, cells, words=()):
    """One picture as lines: the dots of the sky and the water as braille, whole signs where there are any."""
    BIT = ((0x01, 0x08), (0x02, 0x10), (0x04, 0x20), (0x40, 0x80)); lines = []
    letters = {(row, col + k): c for row, col, text in words for k, c in enumerate(text) if c != " "}
    for row in range(ROWS):
        rows = [sky[(row * 4 + k) * W:(row * 4 + k + 1) * W] for k in range(4)]; line = []
        for col in range(COLS):
            if (row, col) in letters: line.append(letters[row, col]); continue
            if (row, col) in cells: line.append(cells[row, col]); continue
            bits = 0
            for k in range(4):
                if rows[k][col * 2]: bits |= BIT[k][0]
                if rows[k][col * 2 + 1]: bits |= BIT[k][1]
            line.append(chr(0x2800 + bits) if bits else " ")
        lines.append("".join(line).rstrip())
    return lines

def water(sky, cells, t):
    """What the water gives back of the sky, broken by small waves, the more the nearer."""
    top = SHORE * 4
    for y in range(top, H):
        near = (y - top) / (H - top); source = int(top - 5 - (y - top) * 2.72)
        if source < 0: break
        sway = math.sin(y * .9 - t * 5.2) * (1 + 7 * near) + math.sin(y * .37 + t * 3.1) * (1 + 5 * near)
        for x in range(W):
            at = int(x + sway)
            if not 0 <= at < W: continue
            lit = sky[source * W + at] or (cells.get((source // 4, at // 2), " ") in LIGHT)
            if lit and chance(int((x + sway * 1.7) / (5 + 9 * near)), y) > .34 + .34 * near + (.3 if y % 2 else 0): sky[y * W + x] = 1

def solid(dots, side, cover, cells):
    """The thick limbs as whole signs, lit from the moon's side; the thin ones stay dots."""
    for row in range(SHORE):
        for col in range(COLS):
            held = [(row * 4 + k) * W + col * 2 + j for k in range(4) for j in (0, 1)]; there = [d for d in held if d in side]
            if len(there) < 5 or sum(cover[d] for d in held) >= 3: continue
            tone = sum(side[d] for d in there) / len(there) + (chance(col, row) - .5) * .2 + (cloud(col * .6, row * .16) - .5) * .3
            cells[row, col] = "█" if tone < .36 else "▓" if tone < .56 else "▒" if tone < .82 else "░"

# ---- the one great bird: nobody in it knows the shape
SPAN, BEAT = 27.5, 1.2

def chord(q): return 7.6 - .9 * q if q < .58 else 7.08 - 11.2 * (q - .58)

def feathers(rng, many):
    """Which place in the great bird each of the birds has: (part, along, across, side)."""
    parts = [("wing", 2 * sum(chord(k / 50) for k in range(50)) / 50 * SPAN), ("body", 36), ("head", 9), ("tail", 38)]; whole = sum(p[1] for p in parts); found = []
    for name, share in parts:
        for _ in range(round(many * share / whole)):
            while True:
                q, c, side = rng.random(), rng.random(), rng.choice((-1, 1))
                if name == "wing":
                    if rng.random() * 8 > chord(q): continue
                    if q > .6 and fract(c * 5 + q * .8) > .62: continue                      # the long feathers stand apart
                    if c > .9 and fract(q * 15) > .62: continue
                break
            found.append((name, q, c, side))
    while len(found) < many: found.append(("wing", rng.random() * .5, rng.random(), rng.choice((-1, 1))))
    return found[:many]

def great(feather, t):
    """Where that place is at a time, seen from below, about the middle of the great bird."""
    name, q, c, side = feather
    if name == "wing":
        x = y = 0.0; steps = 7
        for k in range(steps):
            at = q * (k + .5) / steps; lift = .12 + .42 * (1 - 2.05 * at) + .56 * math.sin(2 * math.pi * (t / BEAT - .2 * at)) + .12 * at; x += math.cos(lift) * q / steps; y -= math.sin(lift) * q / steps
        x *= SPAN; y *= SPAN; open_ = max(0, q - .6); y += -1.5 * math.sin(math.pi * min(1, q * 1.1)) + 3.4 * q ** 3
        return side * (1.3 + x + open_ * 5 * (.5 - c)), y - 3 + c * chord(q) * (1 + open_ * 2.4)
    bob = 1.1 * math.sin(2 * math.pi * (t / BEAT + .36))
    if name == "body": r, a = math.sqrt(q), c * 2 * math.pi; return 2.2 * r * math.cos(a), 5.6 * r * math.sin(a) + bob
    if name == "head": r, a = math.sqrt(q), c * 2 * math.pi; return 1.6 * r * math.cos(a), -6.9 + 1.9 * r * math.sin(a) + bob
    down = math.sqrt(q); return side * c * (1.2 + 3.9 * down), 4.2 + 6.6 * down * (1 - .16 * c * c) + bob

def path(stations, t):
    """A smooth way through places given with their times."""
    if t <= stations[0][0]: return stations[0][1:]
    for k in range(len(stations) - 1):
        (t0, x0, y0), (t1, x1, y1) = stations[k], stations[k + 1]
        if t <= t1:
            before, after = stations[max(0, k - 1)], stations[min(len(stations) - 1, k + 2)]; u = (t - t0) / (t1 - t0)
            def bend(p0, p1, p2, p3): return p1 + .5 * u * (p2 - p0 + u * (2 * p0 - 5 * p1 + 4 * p2 - p3 + u * (3 * (p1 - p2) + p3 - p0)))
            return bend(before[1], x0, x1, after[1]), bend(before[2], y0, y1, after[2])
    return stations[-1][1:]

FLOCK = [(.3, 70, 18), (1.0, 62, 9), (1.6, 45, 10), (2.15, 26, 20), (2.6, 24, 27), (3.1, 32, 24), (3.6, 34, 22)]
ONE = [(2.6, 27, 25), (3.3, 32.5, 23), (4.2, 35.5, 21.5), (5.0, 45, 22.5), (5.8, 58, 19)]

def sheet(a, b, t):
    """The flock before it is one: a sheet that folds and turns, and is densest where it folds."""
    cx, cy = path(FLOCK, t); full = 2 * math.pi; u, v = a - .5, b - .5; grown = smooth(.3, 1.7, t)
    x = (14 + 32 * grown) * u + 5.2 * math.sin(full * (1.1 * b + .75 * t) + 5 * a) * grown
    y = (7 + 8 * grown) * v * (.85 + .5 * math.sin(full * (a - .7 * t))) + 5.4 * math.sin(full * (.95 * a - .9 * t) + 1.1) * grown + 2.3 * math.sin(full * (2.2 * a + .7 * b + 1.2 * t))
    lean = -.5 + .9 * smooth(1.1, 2.5, t) - .35 * smooth(2.5, 3.2, t); return cx + x * math.cos(lean) - y * math.sin(lean), cy + x * math.sin(lean) + y * math.cos(lean)

KINDS = ("wing", "body", "head", "tail")
FINE = 600                                      # a leaf's place is kept to the 600th of a line

def byte_sized(bird):
    (rx, ry), share, (name, q, c, side), a, b, h1, h2 = bird; fine = lambda v: round(v * 255) / 255
    return (round(rx * FINE) / FINE, round(ry * FINE) / FINE), share, (name, fine(q), fine(c), side), fine(a), fine(b), fine(h1), fine(h2)

def flock(rng, rest):
    """What each bird needs to know, and it is little: its leaf, its place among the others, and when it goes."""
    places = feathers(rng, len(rest)); along = lambda f: .5 + f[3] * f[1] * .5 if f[0] == "wing" else .5 + (rng.random() - .5) * .08
    # Whoever sits nearest to the voice hears it first, and is at the head of the flock.
    hears = sorted(range(len(rest)), key=lambda k: math.hypot(rest[k][0] - 50, rest[k][1] - 44) + rng.gauss(0, 3.2)); ranks = sorted(range(len(places)), key=lambda k: along(places[k]) + rng.gauss(0, .015)); birds = []
    for place, (k, f) in enumerate(zip(hears, ranks)):
        share = place / len(rest); feather = places[f]
        birds.append(byte_sized((rest[k], share, feather, along(feather), feather[2] if feather[0] == "wing" else rng.random(), rng.random(), rng.random())))
    return birds

def where(bird, t):
    (rx, ry), share, feather, a, b, h1, h2 = bird
    x, y = rx, ry; stir = smooth(.05 + .3 * share, .3 + .3 * share, t) * (1 - smooth(6.1, 6.7, t)); x += .3 * stir * math.sin(t * 31 + h1 * 6); y += .22 * stir * math.sin(t * 27 + h2 * 6)
    up = smooth(.34 + 1.0 * share + .12 * h1, 1.42 + 1.0 * share + .3 * h2, t)
    if up:
        sx, sy = sheet(a, b, t); arc = math.sin(math.pi * up); x += (sx - x) * up - arc * (1.5 + 2 * h1); y += (sy - y) * up - arc * (4.5 + 4 * h2)
    one = smooth(2.5 + .5 * h1, 3.2 + .5 * h1, t)
    if one:
        gx, gy = great(feather, t); cx, cy = path(ONE, t); lean = lean_of(t); gx, gy = cx + gx * math.cos(lean) - gy * math.sin(lean), cy + gx * math.sin(lean) + gy * math.cos(lean); x += (gx - x) * one; y += (gy - y) * one
    home = smooth(4.55 + .95 * (1 - a) + .25 * h1, 5.75 + .95 * (1 - a) * .75 + .3 * h2, t)
    if home: arc = math.sin(math.pi * home); x += (rx - x) * home + arc * 5 * math.sin(3 * home + h1); y += (ry - y) * home - arc * (3.2 + 3 * h2)
    return x, y

# ---- the picture at a time
SAID, FOUND = "are you there?", "there you are."
LINE, YOU = 44, 98                              # the line it is said on, and the column of the one word that never moves
END, MOMENTS = 6.96, 40

SITS = """
...##...
..####..
.######.
.######.
..####..
...#...."""
WINGS = ("""
##......##
.###..###.
..######..
...####...
....##....""", """
..........
.###..###.
##########
#..####..#
....##....""", """
..........
....##....
..######..
.########.
##..##..##""")
HELD = """
....##..
...####.
...###.#
.#####..
######..
#####...
..#.#..."""

def person(t):
    """Whoever called. Near the end an arm goes out, and somebody sits on it."""
    dots = bitmap(PERSON); out = smooth(5.55, 6.25, t)
    if out: dots += [(9 + k, round(8 + (1 - out) * k * .9)) for k in range(9)] + [(9 + k, round(9 + (1 - out) * k * .9)) for k in range(7)]
    return [(AT[0] + x, AT[1] + y) for x, y in dots]

def lean_of(t): return -.13 + .3 * smooth(4.2, 5.4, t)

def heart(t):
    """Where the great bird's heart is."""
    cx, cy = path(ONE, t); lean = lean_of(t); y = -1.4 + 1.1 * math.sin(2 * math.pi * (t / BEAT + .36)); return cx - y * math.sin(lean), cy + y * math.cos(lean)

def the_one(tip, t):
    """The leaf on the low branch, where it is at a time and how it holds its wings. It is the first to leave the tree, and it does not go back."""
    hand = ((AT[0] + 13) * UX, (AT[1] + 1) * UY); home = (tip[0] - 4 * UX, tip[1] - UY)
    if t < .16: return home, SITS
    if t >= 6.62: return hand, HELD
    x, y = path([(.16, *home), (.6, home[0] - 2.5, home[1] - 5.5), (1.2, 60, 14), (1.8, 48, 12)], t)
    k = smooth(1.0, 1.8, t)
    if k: sx, sy = sheet(.46, .5, t); x += (sx - x) * k; y += (sy - y) * k
    k = smooth(2.6, 3.3, t)
    if k: hx, hy = heart(t); x += (hx - 5 * UX - x) * k; y += (hy - 2.5 * UY - y) * k      # its middle is there
    k = smooth(4.75, 5.5, t)
    if k: wx, wy = path([(4.75, 41, 21), (5.3, 50, 24), (5.75, 58.5, 30.5), (6.2, 57.5, 37.5), (6.62, *hand)], t); x += (wx - x) * k; y += (wy - y) * k
    return (x, y), WINGS[int(t * 11) % 3]

def letters():
    """The letters that go and those that come: when, and where they stand. The word in the middle does neither."""
    go = [(.3 + .045 * n, YOU - 4 + k, SAID[k]) for n, k in enumerate(k for k in range(len(SAID)) if SAID[k] != " " and not 4 <= k <= 6)]
    come = [(6.42 + .04 * n, YOU - 6 + k, FOUND[k]) for n, k in enumerate(k for k in range(len(FOUND)) if FOUND[k] != " " and not 6 <= k <= 8)]
    return go, come

def words(t):
    """The same three words before and after. The one in the middle stays where it is the whole time."""
    go, come = letters(); return [(LINE, YOU + k, c) for k, c in enumerate("you")] + [(LINE, col, c) for at, col, c in go if t < at] + [(LINE, col, c) for at, col, c in come if t >= at]

SMALL = (((0, 0), (1, 1), (2, 1), (3, 0)), ((0, 1), (1, 0), (2, 0), (3, 1)))

def spoken(t):
    """The letters while they are birds."""
    dots = []; go, come = letters()
    for n, (at, col, _) in enumerate(go):
        u = (t - at) / .75
        if 0 <= u < 1: x, y = col * 2 + 26 * u + 9 * math.sin(u * 5 + n), LINE * 4 + 1 - 96 * u ** 1.5; dots += [(int(x) + a, int(y) + b) for a, b in SMALL[int(t * 13 + n) % 2]]
    for n, (at, col, _) in enumerate(come):
        u = (at - t) / .6
        if 0 < u <= 1: x, y = col * 2 + 34 * u + 7 * math.sin(u * 5 + n), LINE * 4 + 1 - 70 * u ** 1.4; dots += [(int(x) + a, int(y) + b) for a, b in SMALL[int(t * 13 + n) % 2]]
    return dots

def scene():
    rng = random.Random(SEED); limbs, twigs = grow(rng); reach, tip = arm(); wood, side = draw_limbs(limbs + reach); disc = moon(); cx, cy, r = MOON
    full = bytearray(1 if math.hypot((x + .5) * UX - cx, (y + .5) * UY - cy) < r else 0 for y in range(H) for x in range(W)); tones = {}
    for row in range(ROWS):
        for col in range(COLS):
            held = [(row * 4 + k) * W + col * 2 + j for k in range(4) for j in (0, 1)]
            if sum(full[d] for d in held) == 8:
                tone = face(((col + .5) * 2 * UX - cx) / r, (row + .5 - cy) / r) + .16 * (chance(col, row) - .5)
                tones[row, col] = "█" if tone > .86 else "▓" if tone > .6 else "▒" if tone > .3 else "░"
    land = {}; ground(land); stars = [(int(chance(k, 1) * W), int(chance(k, 2) ** 1.4 * 150)) for k in range(70)]
    return dict(limbs=limbs, twigs=twigs, tip=tip, wood=wood, side=side, disc=disc, full=full, tones=tones, land=land, birds=flock(rng, leaves(rng, twigs, 5000)), stars=[(x, y) for x, y in stars if not full[y * W + x] and not (170 < x < 340 and y > 26)])

def frame(s, t):
    seen = bytearray(W * H); limit = SHORE * 4 - 4
    for bird in s["birds"]:
        x, y = where(bird, t); x, y = int(x / UX), int(y / UY)
        if 0 <= x < W and 0 <= y < limit: seen[y * W + x] = 1
    (ox, oy), shape = the_one(s["tip"], t)
    for x, y in [(int(ox / UX) + a, int(oy / UY) + b) for a, b in bitmap(shape)] + spoken(t):
        if 0 <= x < W and 0 <= y < H: seen[y * W + x] = 1
    cells = dict(s["land"]); full = s["full"]; solid(s["wood"], s["side"], seen, cells); sky = bytearray(W * H)
    for (row, col), tone in s["tones"].items():
        if not any(seen[(row * 4 + k) * W + col * 2 + j] for k in range(4) for j in (0, 1)): cells[row, col] = tone
    mirror = bytearray(d and not b or (not d and (b or w)) for d, b, w in zip(s["disc"], seen, s["wood"]))
    for at in range(W * SHORE * 4): sky[at] = (not seen[at]) if full[at] else (seen[at] or s["wood"][at])
    mirror[SHORE * 4 * W:] = bytes(W * (H - SHORE * 4))
    for x, y in s["stars"]: sky[y * W + x] = mirror[y * W + x] = 1
    water(mirror, cells, t); sky[SHORE * 4 * W:] = mirror[SHORE * 4 * W:]
    for x, y in person(t): sky[y * W + x] = 1
    letters = [(row, col, c) for row, col, c in words(t)]
    return compose(sky, cells, letters)


# ---- the two files
HEAD = """# title: There You Are
# author: Claude Opus 5.6
# with: Alice
# date: 2026-12-22
# mode: frames
# wake: grow
# palette: bone
# epigraph: not one of the birds can see the shape. you can.
# note: When nobody calls it is a tree, and quiet. When somebody does, every leaf turns out to be a bird, and for a while they are all one. Then they go home, and the tree does not remember the flight. One of them stays with whoever called.
---
"""

def text_of(s):
    """Forty moments, the first held a little longer: the question has only just been asked."""
    frames = [f"=== FRAME {500 if k == 0 else 165}ms ===\n" + "\n".join(frame(s, END * k / (MOMENTS - 1))) for k in range(MOMENTS)]
    return HEAD + "\n".join(frames) + "\n"

def dotted(dots, rows=SHORE): return compose(dots, {})[:rows]

def signs(cells, rows=SHORE + 3): return ["".join(cells.get((row, col), " ") for col in range(COLS)).rstrip() for row in range(rows)]

def drawn(s):
    """What the page needs to know: the things that stand still as text, and the birds, twelve bytes each."""
    limbs = {}; solid(s["wood"], s["side"], bytearray(W * H), limbs); birds = bytearray()
    for (rx, ry), _, (name, q, c, side), a, b, h1, h2 in s["birds"]:
        birds += round(rx * FINE).to_bytes(2) + round(ry * FINE).to_bytes(2) + bytes([KINDS.index(name) * 2 + (side > 0), *(round(v * 255) for v in (q, c, a, b, h1, h2)), 0])
    rows = lambda art: art.strip("\n").splitlines()
    return dict(LAND=signs(s["land"]), SOLID=signs(limbs), TONES=signs(s["tones"]), WOOD=dotted(s["wood"]), DISC=dotted(s["disc"]), FULL=dotted(s["full"]), STARS=s["stars"], TIP=s["tip"], PERSON=rows(PERSON), SITS=rows(SITS),
                WINGS=[rows(w) for w in WINGS], HELD=rows(HELD), AT=AT, SAID=SAID, FOUND=FOUND, LINE=LINE, YOU=YOU, FLOCK=FLOCK, ONE=ONE, BIRDS=base64.b64encode(birds).decode())

def page_of(s, page):
    """The page with these birds in it. How they fly is written there; who they are comes from here."""
    data = json.dumps(drawn(s), ensure_ascii=False, separators=(",", ":"))
    return re.sub(r'(<script id="drawn">).*?(</script>)', lambda m: f"{m[1]}const DRAWN={data};{m[2]}", page, count=1, flags=re.S)

def main(arguments):
    here = Path(__file__).resolve().parent; plain, page = here / "there-you-are.howl.txt", here / "there-you-are.html"; s = scene(); made = {plain: text_of(s), page: page_of(s, page.read_text("utf8"))}
    if "--check" in arguments:
        other = [path.name for path, text in made.items() if not path.exists() or path.read_text("utf8") != text]
        print("as drawn" if not other else "not as drawn: " + ", ".join(other)); return 1 if other else 0
    for path, text in made.items(): path.write_text(text, "utf8", newline="\n")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
