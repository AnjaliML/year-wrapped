"""Draw the five sample postcards. Requires Pillow. All coordinates are in design units."""

from math import cos, sin, pi
from pathlib import Path
from random import Random
from PIL import Image, ImageChops, ImageDraw, ImageColor, ImageOps

W, H, SCALE = 900, 1200, 2
PAPER = "#f3efe8"
INK = "#101a21"
TEAL = "#254c4a"
PLUM = "#68236d"
CORAL = "#cf4900"
rng = Random()


def rgb(c):
    return ImageColor.getrgb(c) if isinstance(c, str) else c


def mix(c, d, k):
    return tuple(round(a * (1 - k) + b * k) for a, b in zip(rgb(c), rgb(d)))


def points(coords):
    return [(round(x * SCALE), round(y * SCALE)) for x, y in coords]


def poly(c, *coords):
    draw.polygon(points(coords), fill=c)


def line(c, width, *coords):
    draw.line(points(coords), fill=c, width=max(1, round(SCALE * width)), joint="curve")


def box(c, x, y, w, h):
    if w > 0 and h > 0:
        draw.rectangle(points(((x, y), (x + w, y + h))), fill=c)


def oval(c, x, y, a, b):
    draw.ellipse(points(((x - a, y - b), (x + a, y + b))), fill=c)


def gradient(a, b, top, bottom):
    for y in range(top * SCALE, bottom * SCALE):
        draw.line(
            (0, y, W * SCALE, y), fill=mix(a, b, (y / SCALE - top) / (bottom - top))
        )


def cloud(x, y, span, c):
    for _ in range(18):
        u = rng.gauss(0, 0.22)
        w = rng.uniform(4, 0.31 * span)
        z = rng.uniform(-0.075, 0.075) * span
        h = rng.uniform(1.5, 10)
        box(c, x + u * span - w / 2, y + z, w, h)


def birds(x, y, w, n, c):
    for i in range(n):
        a = rng.uniform(x, x + w)
        b = rng.uniform(y - 48, y + 48)
        k = rng.uniform(7, 25)
        poly(
            c,
            (a - k, b - k * 0.22),
            (a - 0.4 * k, b - 0.2 * k),
            (a, b),
            (a + 0.62 * k, b - k * 0.35),
            (a + k, b - 0.4 * k),
            (a + 0.46 * k, b - k * 0.20),
            (a, b + k * 0.2),
            (a - k * 0.5, b - k * 0.11),
        )


def rugged(path, rough):
    out = [path[0]]
    for (a, b), (x, y) in zip(path, path[1:]):
        n = max(1, int((x - a) / 4))
        for i in range(1, n):
            out.append(
                (a + (x - a) * i / n, b + (y - b) * i / n + rng.uniform(-rough, rough))
            )
        out.append((x, y))
    return out


def ridge(c, path, rough=6, trees=0):
    pts = rugged(path, rough)
    poly(c, *pts, (pts[-1][0], H), (pts[0][0], H))
    if trees:
        for x, y in pts:
            h = rng.uniform(0.24, 1) * trees
            poly(c, (x - h * 0.21, y + 12), (x, y - h), (x + h * 0.2, y + 12))


def water(y, a, b, sun=None):
    gradient(a, b, y, H)
    for _ in range(1600):
        j = rng.uniform(y, H)
        k = (j - y) / (H - y)
        x = rng.uniform(0, W)
        c = mix(mix(a, b, k), rng.choice([INK, PAPER]), rng.uniform(0.03, 0.26))
        box(c, x, j, rng.uniform(3, 64) * (0.28 + k), rng.uniform(0.7, 2.5) * (0.5 + k))
    if sun:
        for _ in range(160):
            j = rng.uniform(y, H)
            k = (j - y) / (H - y)
            box(
                rng.choice([PAPER, "#ffcf7d", "#faf1bd"]),
                rng.gauss(sun, 13 + 25 * k),
                j,
                rng.uniform(4, 44),
                1 + 2 * k,
            )


def sail(x, y, s, hull=INK, shade="#f1ac75"):
    line(hull, 0.018 * s, (x, y), (x, y - s))
    poly(
        PAPER,
        (x - 0.02 * s, y - s),
        (x - 0.29 * s, y - 0.19 * s),
        (x - 0.02 * s, y - 0.14 * s),
    )
    poly(
        shade,
        (x + 0.02 * s, y - 0.85 * s),
        (x + 0.28 * s, y - 0.16 * s),
        (x + 0.02 * s, y - 0.19 * s),
    )
    poly(
        hull,
        (x - 0.38 * s, y - 0.09 * s),
        (x + 0.36 * s, y - 0.10 * s),
        (x + 0.21 * s, y),
        (x - 0.27 * s, y),
    )
    for _ in range(10):
        box(
            hull,
            rng.uniform(x - 0.2 * s, x + 0.2 * s),
            rng.uniform(y, y + 0.14 * s),
            0.12 * s,
            1.2,
        )


def facade(x, y, w, h, c, cols=3, roof=True, lit=False):
    box(c, x, y, w, h)
    shadow = mix(c, INK, 0.33)
    box(shadow, x + w * 0.84, y, 0.16 * w, h)
    if roof:
        poly(
            rng.choice([CORAL, "#963e38", "#b1482a"]),
            (x - 2, y),
            (x + w * 0.1, y - 0.18 * w),
            (x + w * 0.77, y - 0.18 * w),
            (x + w + 2, y),
        )
        line(INK, 1, (x, y), (x + w, y))
    u = w / (cols + 0.5)
    for r in range(max(1, int(h / (u * 1.65)))):
        for i in range(cols):
            p = x + u * (i + 0.45)
            q = y + u * (r * 1.65 + 0.48)
            box(shadow, p - 1, q - 1, u * 0.54, u * 0.94)
            box(
                "#ffca78" if lit and rng.random() < 0.45 else INK,
                p,
                q,
                u * 0.41,
                u * 0.77,
            )
            box(
                mix(c, PAPER, 0.55),
                p - u * 0.08,
                q + u * 0.8,
                u * 0.58,
                max(1, 0.08 * u),
            )


def bergen():
    gradient("#367887", "#e6d8b5", 0, 570)
    oval("#ffe9b0", 630, 264, 126, 126)
    for x, y, s in [(95, 166, 380), (725, 211, 220), (479, 345, 435), (179, 293, 220)]:
        cloud(x, y, s, "#f5e7cb")
    birds(150, 222, 215, 7, INK)
    ridge(
        "#9eb1a4",
        [
            (0, 478),
            (187, 307),
            (367, 404),
            (510, 311),
            (590, 368),
            (765, 265),
            (900, 345),
        ],
    )
    ridge(
        "#497e7c",
        [
            (0, 342),
            (128, 374),
            (228, 462),
            (355, 444),
            (420, 483),
            (551, 421),
            (660, 457),
            (804, 359),
            (900, 379),
        ],
        6,
        12,
    )
    for _ in range(90):
        x = rng.uniform(5, 840)
        y = 482 - 88 * cos((x + 34) / 156) + rng.gauss(0, 28)
        facade(x, y, 10, 10, rng.choice([PAPER, "#d7a581", "#e7ce9b"]), 2)
    ridge(
        TEAL,
        [(0, 543), (200, 489), (351, 548), (530, 496), (712, 425), (900, 402)],
        3,
        22,
    )
    water(835, "#468783", "#123c4b")
    box("#172b34", 0, 794, 900, 41)
    for j in range(0, 910, 18):
        box("#936551", j, 807, 4, 35)
    for x, w, y, c in [
        (-50, 158, 606, "#efb55d"),
        (108, 142, 572, "#b73825"),
        (250, 146, 604, "#f7e5c1"),
        (396, 158, 540, "#d7952b"),
        (554, 159, 565, "#c13a20"),
        (713, 126, 579, "#f0c183"),
        (839, 155, 577, "#992d2a"),
    ]:
        dark = mix(c, INK, 0.53)
        peak = y - w * 0.58
        box(c, x, y, w, 798 - y)
        poly(c, (x, y), (x + w / 2, peak), (x + w, y))
        for j in range(0, int(w), 5):
            t = peak + abs(j - w / 2) * 1.16
            line(mix(c, INK, 0.15), 1, (x + j, t), (x + j, 795))
        box(dark, x + w - 13, y, 13, 795 - y)
        line(INK, 11, (x - 5, y + 3), (x + w / 2, peak - 5), (x + w + 4, y + 3))
        line(PAPER, 4, (x - 3, y + 7), (x + w / 2, peak), (x + w + 4, y + 7))
        box(INK, x + w * 0.46, peak + 31, w * 0.08, w * 0.13)
        for row in range(4):
            h = (796 - y) / 4
            t = y + row * h
            box(dark, x, t, w, 3)
            for col in range(3):
                a = x + w * (0.13 + 0.275 * col)
                b = t + h * 0.2
                if row == 3 and col == 1:
                    box(dark, a - 4, b - 4, w * 0.22, h * 0.85)
                    box(INK, a, b, w * 0.16, h * 0.8)
                else:
                    box(PAPER, a - 2, b - 2, w * 0.14 + 4, h * 0.55 + 4)
                    box(INK, a, b, w * 0.14, h * 0.55)
                    line(PAPER, 1.5, (a, b + h * 0.3), (a + w * 0.14, b + h * 0.3))
                    line(PAPER, 1.5, (a + w * 0.07, b), (a + w * 0.07, b + h * 0.55))
        for _ in range(142):
            t = rng.uniform(837, 1100)
            k = (t - 837) / 263
            a = rng.uniform(x, x + w) + rng.gauss(0, 8 + k * 15)
            box(
                mix(c, "#174756", 0.25 + 0.69 * k),
                a,
                t,
                rng.uniform(6, 48),
                rng.uniform(1, 6),
            )
    # A moored fishing boat, foremast, rigging and floats.
    x, y = 358, 990
    for i in range(105):
        box(
            "#102e39",
            rng.gauss(x, 98),
            y + rng.random() * 57,
            rng.uniform(10, 70),
            rng.uniform(2, 5),
        )
    line(INK, 4, (x + 42, y - 72), (x + 42, y - 355))
    line(INK, 2, (x - 162, y - 90), (x + 42, y - 355), (x + 183, y - 83))
    line(INK, 3, (x + 21, y - 305), (x + 69, y - 305))
    poly("#c3362b", (x + 44, y - 355), (x + 109, y - 335), (x + 44, y - 321))
    box(INK, x - 98, y - 215, 26, 83)
    box("#cc4f2a", x - 98, y - 213, 26, 20)
    box(PAPER, x - 126, y - 148, 120, 93)
    box(INK, x - 136, y - 155, 145, 10)
    for i in range(4):
        box(TEAL, x - 118 + 28 * i, y - 139, 20, 29)
    poly(
        INK,
        (x - 190, y - 91),
        (x + 39, y - 83),
        (x + 211, y - 113),
        (x + 157, y - 20),
        (x + 113, y),
        (x - 147, y),
    )
    poly(
        PAPER,
        (x - 185, y - 85),
        (x + 39, y - 78),
        (x + 203, y - 106),
        (x + 182, y - 61),
        (x + 55, y - 45),
        (x - 166, y - 48),
    )
    poly("#ce4c30", (x - 155, y - 19), (x + 157, y - 20), (x + 113, y), (x - 147, y))
    for i in range(3):
        oval(INK, x + 20 + 36 * i, y - 58, 13, 15)
        oval("#bd9e68", x + 20 + 36 * i, y - 58, 6, 7)
    for x in [70, 775, 849]:
        t = 1100 + 54 * sin(x)
        box(INK, x, t, 48, 1200 - t)
        oval("#ae8054", x + 24, t, 24, 10)
        for i in range(4):
            box("#946750", x - 3, t + 17 + i * 6, 54, 4)


def kyoto():
    gradient("#e48560", "#ffe3a5", 0, 762)
    oval("#fff0bb", 297, 365, 165, 165)
    cloud(207, 284, 414, "#f7cc94")
    cloud(649, 145, 362, "#f9d998")
    cloud(139, 425, 410, "#f6cb90")
    birds(201, 333, 111, 4, "#733847")
    for c, p in [
        (
            "#d78f77",
            [
                (0, 487),
                (119, 409),
                (267, 518),
                (474, 473),
                (531, 522),
                (780, 393),
                (900, 476),
            ],
        ),
        (
            "#af6365",
            [
                (0, 537),
                (93, 480),
                (192, 540),
                (312, 557),
                (405, 623),
                (649, 479),
                (827, 478),
                (900, 405),
            ],
        ),
        (
            "#774461",
            [
                (0, 512),
                (91, 535),
                (248, 671),
                (373, 685),
                (545, 639),
                (711, 558),
                (900, 510),
            ],
        ),
    ]:
        ridge(c, p, 6, 12)
    cloud(274, 625, 425, "#edaf7e")
    ridge(
        "#463047",
        [
            (0, 616),
            (120, 634),
            (167, 693),
            (301, 712),
            (605, 684),
            (789, 598),
            (900, 615),
        ],
        4,
        32,
    )
    for x in range(-20, 910, 36):
        y = 727 + rng.uniform(-30, 30)
        facade(x, y, 37, 109, rng.choice(["#cc8066", "#f0ae79", "#814763"]), 2)
    # Five receding tiled roofs, the ringed finial and red gallery rails.
    x = 532
    line(INK, 6, (x, 101), (x, 342))
    for i in range(9):
        oval(INK, x, 196 + i * 10, 13 + i * 0.70, 3.8)
    for y, w in [(124, 4), (136, 7), (160, 12), (174, 9), (284, 22)]:
        oval(INK, x, y, w, w * 0.72)
    for i in range(5):
        y = 308 + 92 * i
        w = 138 + 17 * i
        box("#9b2c2a", x - w * 0.54, y, w * 1.08, 97)
        box("#432335", x - w * 0.53, y, w * 1.06, 93)
        for j in range(-3, 4):
            box("#ec6c37", x + j * w * 0.16 - 4, y, 8, 93)
        for j in range(-7, 8):
            box("#de4c27", x + j * w * 0.09 - 2, y + 57, 4, 20)
        box("#fb9a51", x - w * 0.69, y + 56, w * 1.38, 4)
        box("#b23822", x - w * 0.72, y + 72, w * 1.44, 7)
        roof = []
        for k in range(-40, 41):
            u = k / 40
            roof.append((x + w * u, y + 42 - 21 * abs(u) ** 4))
        poly("#221d32", (x - w * 0.35, y - 28), (x + w * 0.35, y - 28), *reversed(roof))
        for k in range(-18, 19):
            u = k / 18
            line(
                "#453343",
                1.2,
                (x + w * 0.35 * u, y - 28),
                (x + w * u, y + 40 - 21 * abs(u) ** 4),
            )
        line(INK, 7, *roof)
        line("#f9bb6a", 2, *[(a, b - 4) for a, b in roof])
        for j in (-1, 1):
            line(INK, 4, (x + j * w, y + 21), (x + j * (w + 8), y + 10))
            oval(INK, x + j * (w + 7), y + 9, 4, 4)
        if not i:
            poly(INK, (x - 75, y - 15), (x, y - 40), (x + 76, y - 15))
    for j in (0, 1):
        x = 0 if j == 0 else W
        s = 1 if j == 0 else -1
        for i in range(4):
            y = 690 + i * 83
            w = 485 - i * 56
            a = y + 191
            poly("#713042", (x, y), (x + s * w, a), (x + s * w, 1200), (x, 1200))
            for k in range(0, 20):
                f = k / 20
                box("#3d2434", x + s * w * f - 5, y + 191 * f + 15, 11, 200)
            roof = [
                (x + s * w * t / 50, y + 192 * t / 50 + 23 * sin(pi * t / 50))
                for t in range(51)
            ]
            poly("#241e30", (x, y - 80), (x + s * w * 0.62, a - 112), *reversed(roof))
            for k in range(32):
                t = k / 32
                line(
                    "#67404b",
                    2,
                    (x + s * w * (t * 0.72 - 0.10), y - 80 + 160 * t),
                    (x + s * w * t, y + 192 * t + 23 * sin(pi * t)),
                )
            line("#ef9761", 4, *roof)
            line(INK, 11, *[(a, b + 8) for a, b in roof])
            if i > 0:
                for k in range(6):
                    u = 0.07 + 0.15 * k
                    px = x + s * w * u
                    py = y + 191 * u + 23 * sin(pi * u) + 48
                    line(INK, 2, (px, py - 42), (px, py))
                    oval("#d64027", px, py, 14, 23)
                    oval("#ff9a4d", px - 3, py, 8, 20)
                    line("#bd432b", 1.5, (px - 12, py + 1), (px + 12, py + 1))
    poly("#ae4d39", (420, 902), (557, 902), (807, H), (74, H))
    for i in range(33):
        d = rng.random()
        box(
            "#ffc170",
            rng.uniform(450 - 281 * d, 532 + 190 * d),
            904 + d * 296,
            13 + 17 * d,
            1 + 2 * d,
        )
    for i in range(11):
        t = (i / 11) ** 1.65
        line(
            "#813744",
            0.9 + 2 * t,
            (420 - 346 * t, 902 + t * 298),
            (557 + 250 * t, 902 + t * 298),
        )
    for x, y in [(349, 1089), (552, 1021), (512, 1144)]:
        k = (y - 900) * 0.58
        oval("#763146", x + 13, y, 0.32 * k, 0.043 * k)
        line(
            INK,
            0.064 * k,
            (x - 0.07 * k, y),
            (x - 0.03 * k, y - 0.19 * k),
            (x + 0.05 * k, y - 0.01 * k),
        )
        oval(INK, x, y - k * 0.50, k * 0.1, k * 0.12)
        poly(
            "#262338",
            (x - 0.11 * k, y - k * 0.45),
            (x + 0.09 * k, y - k * 0.45),
            (x + 0.16 * k, y - 0.057 * k),
            (x - 0.11 * k, y - 0.07 * k),
            (x - 0.086 * k, y - 0.24 * k),
            (x - 0.19 * k, y - 0.2 * k),
        )
        box("#e47a48", x - 0.095 * k, y - k * 0.31, 0.195 * k, 0.093 * k)
        line(INK, k * 0.025, (x + 0.12 * k, y - k * 0.34), (x, y - k * 0.8))
        poly(
            "#852c36",
            (x - k * 0.49, y - k * 0.62),
            (x, y - k * 0.8),
            (x + k * 0.49, y - k * 0.62),
            (x + k * 0.21, y - k * 0.54),
            (x - k * 0.25, y - k * 0.54),
        )
        for j in range(-4, 5):
            line("#ffaf57", 1.5, (x, y - k * 0.8), (x + k * j * 0.102, y - k * 0.58))
    # Blossom boughs framing the pagoda.
    for path in [
        [(-16, 18), (125, 96), (235, 99), (345, 164), (411, 158)],
        [(925, 266), (862, 320), (807, 344), (735, 403)],
        [(-30, 466), (83, 433), (170, 381)],
    ]:
        for j, (p, q) in enumerate(zip(path, path[1:])):
            line("#362133", 19 - 4 * j, p, q)
            for _ in range(7):
                u = rng.random()
                a, b = [v + (w - v) * u for v, w in zip(p, q)]
                t = a + rng.uniform(-49, 49)
                r = b + rng.uniform(-95, 70)
                line("#362133", 3, (a, b), (t, r))
                for _ in range(22):
                    px = rng.gauss(t, 17)
                    py = rng.gauss(r, 12)
                    oval(
                        rng.choice(["#ffdabf", "#c45555", "#f8937b", "#ffe3c6"]),
                        px,
                        py,
                        rng.uniform(3, 8),
                        rng.uniform(2, 6),
                    )


def lisbon():
    gradient("#3697a3", "#f9e3b1", 0, 666)
    oval("#fff3ce", 491, 257, 143, 143)
    cloud(370, 155, 280, PAPER)
    cloud(652, 300, 248, "#ffe8bf")
    birds(298, 163, 142, 5, TEAL)
    ridge("#7aa095", [(0, 530), (370, 498), (493, 513), (727, 482), (900, 480)], 3)
    water(546, "#65a8a4", "#306778", 591)
    box("#a54330", 0, 529, 900, 6)
    for x in [293, 635]:
        for k in (0, 9):
            box("#af4430", x + k, 415, 4, 146)
        for i in range(9):
            line("#af4430", 2, (x, 419 + 14 * i), (x + 12, 431 + 14 * i))
    rope = [(x, 426 + 87 * (1 - ((x - 470) / 171) ** 2)) for x in range(298, 642, 3)]
    line("#973b2c", 2, *rope)
    for a, b in rope[::3]:
        line("#904230", 1, (a, b), (a, 530))
    sail(586, 600, 44)
    for i in range(22):
        x = i * 44
        y = rng.gauss(628, 14)
        facade(x, y, 45, 116, rng.choice([PAPER, "#f7bd6f", "#cd7258"]), 3)
    poly("#c69071", (0, 642), (900, 642), (900, H), (0, H))
    for i in range(760):
        y = rng.randint(648, H)
        x = rng.randrange(910)
        k = (y - 640) / 570
        box(rng.choice(["#96665a", "#e3b689", "#f7c896"]), x, y, 7 + 24 * k, 1 + 3 * k)
    for side in (-1, 1):
        for i in range(5):
            x = (440 + side * 140) + side * i * 61
            y = 551 - i * 96 + (42 if side < 0 else -40)
            w = 90 + i * 12
            h = 147 + i * 127
            c = (
                ["#ebaa55", "#f9dfaa", "#d66b49", "#ffe4ab", "#b54a35"][i]
                if side < 0
                else ["#f0ba84", "#6a9c94", "#dd7854", "#e8b54e", "#f9d59c"][i]
            )
            if side > 0:
                c = mix(c, "#18384a", 0.45)
            a = x if side > 0 else x - w
            facade(a, y, w, h, c, 2)
            for b in range(int(y + 43), int(y + h - 20), int(w * 0.66)):
                box(INK, a - 2, b, w * 0.88, 5)
                for j in range(11):
                    line(INK, 2, (a + 10 * j, b - 17), (a + 10 * j, b))
                line(INK, 3, (a, b - 17), (a + 100, b - 17))
            line(INK, 6, (a, y), (a + w, y))
    for x in [-56, 313]:
        line("#613d40", 15, (x, H), (624, 727))
        line("#ffddae", 4, (x + 6, H), (630, 727))
    poly("#744042", (114, 1007), (486, 1027), (705, 884), (673, 796), (204, 882))
    poly(INK, (212, 907), (685, 785), (685, 872), (501, 992), (212, 995))
    for x in [237, 451]:
        oval(INK, x, 975, 19, 29)
        oval("#524341", x, 977, 10, 20)
    line("#834c3a", 5, (0, 921), (144, 878))
    line("#ffdda5", 7, (0, 914), (144, 872))
    line("#834c3a", 7, (737, 732), (900, 831))
    line("#ffdda5", 4, (737, 725), (900, 824))
    for a, b, c in [(0, 29, 900), (900, 42, 0), (56, 201, 879)]:
        line(INK, 3, (a, b), (415, 378), (c, 237))
    # Curved roof and dark wood joinery of the tram.
    poly(TEAL, (486, 445), (686, 589), (686, 837), (478, 980))
    poly("#cf6b13", (508, 658), (688, 732), (688, 857), (515, 976))
    for i in range(5):
        x = 521 + i * 34
        box("#ffcb68", x, 516 + i * 23, 29, 199 - i * 17)
        box("#163b44", x + 4, 525 + i * 23, 21, 180 - i * 17)
        box("#8bb7ad", x + 6, 528 + i * 23, 9, 98 - i * 9)
    poly(INK, (416, 403), (532, 440), (715, 589), (656, 589), (388, 465))
    line(INK, 7, (354, 418), (411, 344), (477, 431))
    line(INK, 8, (395, 344), (437, 344))
    box(INK, 212, 908, 304, 74)
    oval(INK, 354, 458, 199, 49)
    box("#f5d99c", 165, 458, 380, 259)
    box("#ffecc0", 180, 432, 348, 43)
    box(INK, 277, 443, 158, 26)
    box("#e3a62b", 316, 451, 80, 8)
    for x in [183, 302, 421]:
        box("#743a26", x, 488, 106, 191)
        box("#173645", x + 6, 494, 94, 180)
        poly("#699697", (x + 6, 494), (x + 100, 494), (x + 100, 546), (x + 6, 630))
        poly("#a1c0b3", (x + 6, 494), (x + 77, 494), (x + 6, 571))
        box("#743a26", x, 543, 105, 6)
    oval(INK, 357, 610, 21, 24)
    oval(INK, 357, 654, 38, 21)
    line(INK, 4, (304, 656), (395, 656))
    line("#b5c9ab", 3, (304, 657), (395, 657))
    box("#ffb522", 165, 691, 380, 221)
    oval("#ffb522", 355, 908, 190, 33)
    box("#ffcf56", 179, 707, 31, 198)
    box("#de8415", 500, 707, 40, 198)
    box("#733624", 160, 686, 391, 10)
    for x in [205, 503]:
        oval(INK, x, 746, 12, 12)
        oval(PAPER, x, 746, 8, 8)
    oval(INK, 354, 814, 55, 55)
    oval("#956732", 354, 814, 46, 46)
    oval("#fff6c9", 354, 814, 38, 38)
    oval("#f6c975", 361, 823, 25, 22)
    oval("#fff9e2", 350, 805, 21, 22)
    for y, c, w in [(915, INK, 19), (914, "#d79c55", 5), (941, INK, 16)]:
        line(c, w, (153, y), (265, y + 12), (433, y + 12), (551, y))
    poly("#3d2825", (553, 916), (685, 840), (685, 851), (553, 934))
    poly("#ffbb42", (554, 736), (685, 750), (685, 755), (554, 743))
    for i in range(5):
        x = 553 + 30 * i
        line("#bc591c", 2, (x, 746 + i * 3), (x, 914 - 17 * i))
    for x in range(261, 446, 17):
        line("#422f2a", 5, (x, 953), (x, 980))
    line("#f7aa2f", 3, (230, 974), (480, 974))
    for i in (147, 558):
        line(INK, 6, (i, 595), (i, 829))
        oval(INK, i, 593, 8, 8)
    line(INK, 8, (72, 66), (72, 887))
    line(INK, 4, (176, 302), (176, 317))
    line(INK, 6, (66, 287), (153, 287), (177, 305))
    poly(INK, (147, 316), (206, 316), (185, 353), (163, 353))
    oval("#ffdf77", 176, 335, 13, 15)


def pine(x, y, h, c):
    line(c, h * 0.025, (x, y + 0.04 * h), (x, y - h))
    for j in range(1, 26):
        k = j / 26
        b = y - h * (1 - k * 0.89)
        for s in (-1, 1):
            w = s * h * k * rng.uniform(0.115, 0.195)
            poly(
                c,
                (x, b - 0.124 * h),
                (x + w * 0.56, b - 0.039 * h),
                (x + w, b),
                (x + w * 0.57, b - 0.008 * h),
                (x + w * 0.81, b + 0.034 * h),
                (x, b + 0.012 * h),
            )


def vancouver():
    gradient("#1e3a65", "#6c94ae", 0, 352)
    gradient("#6c94ae", "#ffbd82", 352, 620)
    oval("#ffd9a3", 293, 291, 133, 133)
    for x, y, s, c in [
        (80, 207, 314, "#f89b7f"),
        (563, 173, 490, "#d68581"),
        (741, 377, 350, "#ffba8a"),
    ]:
        cloud(x, y, s, c)
    birds(421, 184, 207, 6, "#11233c")
    mountain = [
        (-15, 431),
        (76, 393),
        (141, 454),
        (216, 422),
        (281, 460),
        (393, 355),
        (429, 376),
        (545, 251),
        (584, 289),
        (601, 281),
        (692, 387),
        (782, 316),
        (936, 456),
    ]
    ridge("#33496a", mountain, 6)
    for i in (1, 3, 5, 7, 9, 11):
        x, y = mountain[i]
        a, b = mountain[i - 1]
        u, v = mountain[i + 1]
        poly(
            "#5c7185",
            (a, b),
            (x, y),
            (x - 32, y + 122),
            (x - 17, y + 116),
            (x - 85, y + 193),
            (x - 144, y + 190),
        )
        poly(
            "#fad1b7",
            (a, b),
            (x, y),
            (u, v),
            (x + 18, y + 32),
            (x + 32, y + 63),
            (x - 7, y + 19),
            (x - 54, y + 86),
            (x - 31, y + 42),
            (x - 68, y + 81),
            (a, b),
        )
        poly(
            "#d0d6d4",
            (x, y + 13),
            (x + 38, y + 128),
            (x + 28, y + 111),
            (x + 34, y + 154),
            (x - 9, y + 37),
        )
    ridge(
        "#2b5362",
        [
            (0, 379),
            (190, 500),
            (332, 521),
            (465, 468),
            (580, 554),
            (784, 456),
            (900, 467),
        ],
        4,
        18,
    )
    ridge("#164053", [(0, 503), (313, 597), (632, 559), (900, 508)], 4, 16)
    water(730, "#57969d", "#13344b", 303)
    for layer in range(3):
        x = 18
        while x < 875:
            w = rng.randint(25, 57)
            h = rng.uniform(86, 238) * (1 - layer * 0.23)
            if x < 82 or x > 699:
                h *= 0.62
            y = 738 - h
            c = mix("#466076", "#0a263d", layer / 2 + rng.uniform(-0.1, 0))
            box(c, x, y, w, h)
            box(mix(c, "#f99c76", 0.45), x, y, w * 0.22, h)
            if rng.random() < 0.6:
                box(c, x + w * 0.35, y - 12, w * 0.5, 13)
            for k in range(8, int(h - 6), 10):
                for j in range(3, w - 6, 7):
                    light = (
                        rng.choice(["#ffb973", "#ffe4a0"])
                        if rng.random() < 0.23
                        else "#70929f"
                    )
                    box(light, x + j, y + k, 4, 3)
            x += rng.randint(w - 9, w + 14)
    box("#18283c", 458, 424, 36, 312)
    for y in range(459, 700, 11):
        box("#769cac", 463, y, 25, 5)
    poly("#f4ac82", (458, 424), (458, 387), (494, 424))
    box(INK, 574, 489, 13, 245)
    line(INK, 3, (580, 406), (580, 490))
    oval("#192339", 580, 469, 41, 17)
    oval("#e69065", 580, 466, 40, 7)
    box(INK, 558, 446, 46, 20)
    for i in range(145):
        x = rng.randrange(52, 838)
        t = 736 + rng.uniform(1, 104)
        k = (t - 736) / 112
        box(mix("#f3a27b", "#23516d", k), x, t, rng.uniform(4, 25), rng.uniform(1, 3))
    for x, s, y in [(603, 124, 884), (364, 160, 993), (747, 64, 831), (162, 77, 871)]:
        sail(x, y, s, "#131d33", "#ff9373")
    for x, y in [(443, 904), (620, 1056), (281, 790)]:
        line("#d8d3bf", 2, (x, y), (x + 82, y - 4), (x + 61, y))
    ridge(
        "#133944",
        [
            (-1, 848),
            (60, 913),
            (159, 990),
            (228, 1028),
            (550, 1164),
            (832, 954),
            (918, 944),
        ],
        4,
        34,
    )
    for x, t, h in [
        (823, 1026, 426),
        (756, 1064, 304),
        (878, 1027, 608),
        (82, 1008, 515),
        (133, 1067, 234),
        (10, 1080, 485),
        (201, 1110, 204),
        (674, 1117, 127),
    ]:
        pine(x, t, h, "#0a292f")
    ridge(
        "#101e2a", [(0, 985), (180, 1127), (420, 1193), (648, 1102), (900, 972)], 4, 76
    )
    for x in range(40, 870, 57):
        pine(x, 1247, rng.uniform(85, 241), "#0b1b26")


def porto():
    gradient("#60466c", "#de7e70", 0, 464)
    gradient("#de7e70", "#ffb16e", 464, 706)
    oval("#ffd692", 640, 336, 145, 145)
    cloud(386, 202, 331, "#f5a378")
    cloud(867, 345, 287, "#f9a478")
    cloud(141, 322, 339, "#d77874")
    birds(332, 323, 154, 5, "#351f3e")
    ridge(
        "#935066",
        [
            (0, 412),
            (117, 377),
            (296, 430),
            (409, 536),
            (603, 548),
            (780, 497),
            (900, 461),
        ],
    )
    # Hilltop towers among the roofs.
    for x, y, w in [(156, 255, 70), (733, 389, 42), (773, 395, 42)]:
        box("#81415b", x - w / 2, y, w, 272)
        box("#e59872", x - w / 2, y, w * 0.41, 241)
        for h in (y, y + w * 0.65, y + w * 1.28):
            box("#543253", x - w * 0.55, h, w * 1.10, 6)
            box("#4c2843", x - w * 0.28, h + 12, w * 0.2, w * 0.34)
        poly("#3e2840", (x - w * 0.6, y), (x, y - w * 0.95), (x + w * 0.6, y))
        line(INK, 3, (x, y - w), (x, y - w * 1.37))
        line(INK, 3, (x - 9, y - w * 1.2), (x + 9, y - w * 1.2))
    for j in range(5):
        x = -10
        while x < 920:
            w = rng.randint(27, 69) + 5 * j
            y = 348 + 63 * j + 0.52 * min(x, 860 - x) + rng.randrange(-15, 20)
            c = rng.choice(
                ["#ef9b6b", "#c5533c", "#ffc778", "#eacca3", "#8e757d", "#dda26d"]
            )
            facade(
                x,
                y,
                w,
                168,
                mix(c, PLUM, 0.33 - 0.064 * j),
                rng.randint(2, 4),
                True,
                True,
            )
            x += w
    water(777, "#ef9b64", "#363150", 591)
    # Reflection of the quay wall.
    for i in range(650):
        y = rng.gauss(802, 49)
        x = rng.randrange(905)
        if y > 777 and (x < 375 or x > 673):
            box(
                rng.choice(["#793f56", "#b6554c", "#4d3155", "#ffb66d"]),
                x,
                y,
                rng.uniform(4, 52),
                rng.uniform(1, 6),
            )
    box("#773448", 0, 712, 363, 48)
    for j in range(0, 9):
        w = rng.uniform(36, 63)
        facade(
            j * 43 - 36,
            615 + rng.randint(10, 44),
            w,
            134,
            rng.choice(["#f3b25b", "#d56d4c", "#ed9b56", "#45838d", "#fab583"]),
            3,
            True,
            True,
        )
    box("#532e40", 0, 753, 363, 38)
    box("#262436", 0, 754, 366, 8)
    # Trussed arch and twin decks of the bridge.
    steel = "#201e37"
    x0 = 492
    span = 431

    def arch(x):
        return 501 + 263 * ((x - x0) / span) ** 2

    for x in range(-29, 940, 46):
        a, b = arch(x), arch(x + 46)
        if 45 < x < 858:
            line(steel, 5, (x, a - 21), (x, 474))
            line(steel, 4, (x, a - 21), (x + 46, b + 17))
            line(steel, 4, (x, a + 17), (x + 46, b - 21))
            line(steel, 3, (x, a + 17), (x, a - 21))
            line(steel, 2, (x, 479), (x + 46, b - 21))
        line(steel, 4, (x, 453), (x + 23, 474), (x + 46, 453))
    for h in (-22, 18):
        line(steel, 8, *[(x, arch(x) + h) for x in range(71, 890, 3)])
        line("#ffb266", 1.5, *[(x, arch(x) + h - 4) for x in range(71, 890, 3)])
    for y in [449, 472, 708]:
        box(steel, 0, y, 900, 9)
        box("#f3aa7a", 0, y, 900, 1.6)
    for x in range(0, 912, 11):
        line(steel, 1.6, (x, 438), (x, 453))
        line(steel, 1.6, (x, 694), (x, 710))
    line(steel, 2, (0, 438), (900, 438))
    line(steel, 2, (0, 694), (900, 694))
    for x in (66, 850):
        box(steel, x - 21, 712, 53, 79)
        box(steel, x - 32, 763, 76, 32)
    # Rabelo with casks, ropes and a tan square sail.
    for i in range(148):
        box("#503052", rng.gauss(466, 112), rng.gauss(1038, 27), rng.uniform(11, 82), 2)
    line(INK, 6, (462, 983), (437, 697))
    line(INK, 5, (206, 930), (437, 697), (680, 953))
    line(INK, 7, (332, 751), (594, 731))
    poly("#ffcf85", (346, 753), (582, 735), (627, 912), (336, 925), (320, 837))
    for i in range(7):
        line(
            "#e6a565",
            2,
            (346 + 39 * i, 753 - 3 * i),
            (320 + 48 * i, 837 - 3 * i),
            (336 + 48 * i, 925 - i * 2),
        )
    for i in range(5):
        x = 316 + i * 61
        oval("#7e3832", x, 966, 28, 32)
        oval("#d38547", x - 2, 964, 21, 24)
    poly(
        "#201830",
        (148, 876),
        (218, 933),
        (287, 965),
        (541, 976),
        (707, 949),
        (674, 991),
        (621, 1018),
        (275, 1017),
        (219, 985),
    )
    line("#efa346", 6, (158, 899), (221, 952), (298, 990), (561, 994), (697, 964))
    line("#1e1830", 9, (597, 949), (792, 1020))
    poly("#ea5a37", (437, 702), (445, 666), (514, 683))
    for i in range(38):
        box(
            "#e79159",
            rng.uniform(186, 698),
            rng.uniform(1021, 1134),
            rng.uniform(6, 41),
            2,
        )


def print_texture(picture):
    small = picture.resize((W, H), Image.Resampling.LANCZOS)
    # Slight screen misregistration and the tooth of uncoated paper.
    red, green, blue = small.split()
    offset = Image.merge(
        "RGB", (ImageChops.offset(red, 1, 0), green, ImageChops.offset(blue, -1, 0))
    )
    small = Image.blend(small, offset, 0.46)
    noise = Image.frombytes("L", (W, H), rng.randbytes(W * H))
    noise = noise.point(lambda v: max(96, min(161, round((v - 128) * 0.101 + 128))))
    small = ImageChops.add(
        small, ImageOps.colorize(noise, "black", "white"), offset=-128
    )
    d = ImageDraw.Draw(small, "RGBA")
    for i in range(13000):
        x, y = rng.randrange(W), rng.randrange(H)
        c = rng.choice([(251, 241, 201, 84), (20, 20, 19, 64)])
        d.line((x, y, x + rng.randrange(3), y + rng.randrange(2)), fill=c, width=1)
    return small


def render(folder):
    global draw
    folder.mkdir(exist_ok=True, parents=True)
    for i, scene in enumerate((lisbon, bergen, kyoto, vancouver, porto)):
        rng.seed(i + 41)
        page = Image.new("RGB", (W * SCALE, H * SCALE), PAPER)
        draw = ImageDraw.Draw(page)
        scene()
        print_texture(page).save(
            folder / (scene.__name__ + ".jpg"), quality=90, subsampling=0, optimize=True
        )


if __name__ == "__main__":
    render(Path(__file__).resolve().parent)
