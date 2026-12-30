"""Tiny travellers, drawn from above, and the tracks they leave in the atlas."""

from bisect import bisect_right
from functools import lru_cache
from math import atan2, degrees, dist, hypot
from PIL import Image, ImageDraw, ImageFilter

INK = "#081f2b"
CREAM = "#fff5db"
GLASS = "#184a5b"
VERMILION = "#f05c3a"
GOLD = "#ffc154"
SEA = "#47c7bc"
METAL = "#99c9cc"
WHITE = "#fffffa"


def lerp(a, b, t):
    return (a[0] * (1 - t) + b[0] * t, a[1] * (1 - t) + b[1] * t)


def soften(line):
    """Keep end points. Round tight joins at the intermediate stations."""
    return (
        [line[0]]
        + [lerp(a, b, k) for a, b in zip(line, line[1:]) for k in (0.19, 0.81)]
        + [line[-1]]
    )


@lru_cache(None)
def sprite(mode):
    """Local axes point forward along x. Render the wings and glazing at 3x."""
    scale = 3
    size = 144
    im = Image.new("RGBA", (size * scale,) * 2)
    d = ImageDraw.Draw(im)

    def tr(p):
        return tuple(round((v + size / 2) * scale) for v in p)

    def rect(c, x, y, w, h, r=0, border=None, weight=1):
        d.rounded_rectangle(
            [tr((x, y)), tr((x + w, y + h))],
            round(r * scale),
            c,
            border,
            round(weight * scale),
        )

    def poly(c, *points, stroke=None, width=1):
        ps = [tr(p) for p in points]
        d.polygon(ps, c)
        if stroke:
            d.line(ps + [ps[0]], stroke, round(width * scale), joint="curve")

    def line(c, w, *pts):
        d.line([tr(p) for p in pts], c, round(w * scale), joint="curve")

    if mode == "air":
        # A swept wing jet with underwing engines, split tail and cabin windows.
        for sign in (-1, 1):

            def xy(x, y):
                return (x, y * sign)

            rect(INK, -5, sign * 20 - 4, 21, 8, 3)
            rect(SEA, -3, sign * 20 - 3, 18, 6, 2.6)
            rect(CREAM, 10, sign * 20 - 2.5, 2, 5)
            poly(
                CREAM,
                xy(-10, 4),
                xy(-23, 46),
                xy(-18, 48),
                xy(17, 6),
                stroke=INK,
                width=2,
            )
            poly(METAL, xy(-10, 6), xy(-21, 44), xy(-14, 34), xy(-3, 6))
            poly(VERMILION, xy(-22, 45), xy(-19, 36), xy(-13, 39), xy(-18, 47))
            poly(
                CREAM,
                xy(-43, 1),
                xy(-50, 20),
                xy(-45, 21),
                xy(-26, 3),
                stroke=INK,
                width=2,
            )
            line(VERMILION, 2, xy(-48, 19), xy(-40, 5))
        poly(
            WHITE,
            (-48, 0),
            (-30, -6),
            (-15, -8),
            (28, -8),
            (39, -6),
            (50, -2),
            (52, 0),
            (50, 2),
            (39, 6),
            (28, 8),
            (-15, 8),
            (-30, 6),
            stroke=INK,
            width=2,
        )
        poly(METAL, (-35, 3), (-18, 3), (31, 5), (43, 3), (31, 6), (-13, 6))
        poly(VERMILION, (-49, 0), (-31, -4), (-24, 0), (-31, 4))
        poly(GLASS, (37, -5), (41, -4), (44, -2), (44, 2), (41, 4), (37, 5), (39, 0))
        for x in range(-17, 33, 5):
            for y in (-4, 4):
                rect(GLASS, x, y - 1, 2.4, 2, 1)
        line(WHITE, 1.5, (38, 0), (44, 0))
    elif mode in ("rail", "carriage"):
        engine = mode == "rail"
        end = 31 if engine else 25
        rect(INK, -31, -6, 63, 12, 3)
        rect(INK, -27, -14, end + 27, 28, 6)
        rect(CREAM, -25, -12, end + 23, 24, 5)
        rect(VERMILION, -23, -9, end + 17, 18, 4)
        for y in (-10, 10):
            for x in range(-21, 12 if engine else 20, 8):
                rect(GLASS, x, y - 1.6, 6, 3.2, 1)
        if engine:
            rect(GOLD, 16, -10, 12, 20, 5)
            rect(GLASS, 12, -10, 10, 20, 4)
            rect(METAL, 17, -8, 2, 9, 1)
            for y in (-7, 7):
                rect(WHITE, 24, y - 1.7, 3, 3.4, 1.6)
        else:
            for y in (-8, 8):
                rect(VERMILION, -25, y - 1.5, 2, 3, 1)
        line(CREAM, 1.4, (-20, -5), (9, -5))
        rect(METAL, -13, -4, 15, 8, 2)
        for x in range(-11, 2, 3):
            line(INK, 1, (x, -3), (x, 3))
    elif mode == "car":
        for x in (-24, 14):
            for y in (-18, 13):
                rect(INK, x, y, 12, 5, 2)
        for y in (-21, 15):
            rect(INK, 7, y, 5, 6, 1)
        rect(INK, -36, -17, 73, 34, 11)
        rect(GOLD, -34, -15, 69, 30, 9)
        rect(GLASS, -26, -13, 45, 26, 7)
        rect("#fee58b", -17, -9, 24, 18, 5)
        poly(METAL, (10, -9), (14, -10), (18, 0), (16, 5))
        line(WHITE, 1.5, (-29, -13), (22, -13), (27, -12))
        line(VERMILION, 2, (21, -10), (31, -8))
        line(VERMILION, 2, (21, 10), (31, 8))
        for sign in (-1, 1):
            rect(WHITE, 30, sign * 8 - 3, 4, 6, 2)
            rect(VERMILION, -34, sign * 9 - 3, 4, 6, 1)
            line(INK, 2, (-5, 10 * sign), (-5, 13 * sign))
    elif mode in ("coach", "shuttle"):
        w = 44 if mode == "coach" else 35
        c = SEA if mode == "coach" else GOLD
        for y in [-17, 12]:
            for x in [-w + 10, w - 20]:
                rect(INK, x, y, 11, 5, 2)
        rect(INK, -w, -16, 2 * w, 32, 6)
        rect(CREAM, -w + 2, -14, 2 * w - 4, 28, 5)
        rect(c, -w + 5, -9, 2 * w - 11, 18, 3)
        rect(GLASS, w - 14, -13, 10, 26, 3)
        line(METAL, 2, (w - 11, -9), (w - 7, 6))
        for sign in [-1, 1]:
            for x in range(-w + 5, w - 18, 9):
                rect(GLASS, x, sign * 11.5 - 1.5, 6.8, 3, 1)
            rect(GOLD, w - 4, sign * 9 - 2, 3, 4, 1)
            rect(VERMILION, -w + 1, sign * 10 - 2, 3, 4, 1)
            line(INK, 2, (w - 10, sign * 14), (w - 7, sign * 20), (w - 5, sign * 20))
        rect(CREAM, -w + 10, -6, 15, 12, 2)
        for x in range(-w + 13, -w + 24, 3):
            line(GLASS, 1, (x, -4), (x, 4))
        rect(GLASS, 1, -5, 10, 10, 2)
        rect(METAL, 2, -4, 8, 6, 1)
    else:
        raise KeyError(mode)
    return im


@lru_cache(320)
def turned(mode, deg):
    src = sprite(mode).rotate(-deg, Image.Resampling.BICUBIC)
    alpha = src.getchannel("A")
    # A pale hairline and a soft contact shadow retain contrast over land and sea.
    halo = alpha.filter(ImageFilter.MaxFilter(7))
    full = Image.new("RGBA", src.size)
    shadow = Image.new("RGBA", src.size, INK)
    shadow.putalpha(halo.filter(ImageFilter.GaussianBlur(7)).point(lambda k: k * 0.53))
    full.alpha_composite(shadow, (5, 11))
    ring = Image.new("RGBA", src.size, CREAM)
    ring.putalpha(halo)
    full.alpha_composite(ring)
    full.alpha_composite(src)
    return full.resize((144, 144), Image.Resampling.LANCZOS)


class Track:
    def __init__(self, xy, mode):
        self.mode = mode
        path = xy if mode in ("air", "link") else soften(soften(xy))
        self.nodes = [path[0]]
        self.distances = [0.0]
        for pt in path[1:]:
            ds = dist(self.nodes[-1], pt)
            if ds < 1e-5:
                continue
            self.nodes.append(pt)
            self.distances.append(self.distances[-1] + ds)
        self.length = self.distances[-1]
        self.stride = self.length / max(1, round(self.length / 3))
        self.points = [
            self.at(i * self.stride) for i in range(round(self.length / 3))
        ] + [self.nodes[-1]]

    def at(self, s):
        if s <= 0:
            return self.nodes[0]
        if s >= self.length:
            return self.nodes[-1]
        j = bisect_right(self.distances, s)
        t = (s - self.distances[j - 1]) / (self.distances[j] - self.distances[j - 1])
        return lerp(self.nodes[j - 1], self.nodes[j], t)

    def unit(self, s, span=9):
        a, b = self.at(s - span), self.at(s + span)
        x, y = b[0] - a[0], b[1] - a[1]
        h = max(1e-6, hypot(x, y))
        return x / h, y / h

    def plan(self, base):
        d = ImageDraw.Draw(base, "RGBA")
        for i in range(0, int(self.length), 15):
            x, y = self.at(i)
            d.ellipse((x - 2.4, y - 2.4, x + 2.4, y + 2.4), "#ffeaccaa")

    def trail(self, base, u):
        if not self.length:
            return
        s = self.length * u
        route = self.points[: int(s / self.stride) + 1] + [self.at(s)]
        d = ImageDraw.Draw(base, "RGBA")
        if self.mode == "rail":
            for j in range(2, int(s), 12):
                x, y = self.at(j)
                dx, dy = self.unit(j)
                d.line((x - 9 * dy, y + 9 * dx, x + 9 * dy, y - 9 * dx), INK, 5)
                d.line((x - 8 * dy, y + 8 * dx, x + 8 * dy, y - 8 * dx), "#c88a57", 3)
            for c, w in [(INK, 12), ("#ffd69b", 8), (INK, 4)]:
                d.line(route, c, w, joint="curve")
        elif self.mode in ("car", "coach", "shuttle"):
            for c, w in [(INK, 17), ("#f3b557", 13), ("#273b46", 10)]:
                d.line(route, c, w, joint="curve")
            for i in range(0, int(s), 19):
                d.line([self.at(i), self.at(min(s, i + 10))], CREAM, 2)
        elif self.mode == "air":
            d.line(route, "#082630af", 9, joint="curve")
            d.line(route, "#ff895e", 5, joint="curve")
            # Wingtip trails narrow into the route.
            for sign in [-1, 1]:
                for j in range(12):
                    line = []
                    for i in range(j * 8, j * 8 + 9, 2):
                        x, y = self.at(s - i)
                        dx, dy = self.unit(s - i)
                        sep = sign * 19 * (1 - i / 102)
                        if i < s:
                            line.append((x - dy * sep, y + dx * sep))
                    if len(line) > 1:
                        d.line(line, (255, 246, 221, 210 - 15 * j), 3)
        else:
            for j in range(0, int(s), 15):
                x, y = self.at(j)
                d.ellipse((x - 3, y - 3, x + 3, y + 3), "#ff916f")

    def vehicle(self, base, u):
        s = self.length * u
        if self.mode in ("link", "still"):
            return

        def paste(mode, s, span, amount=1):
            pos = self.at(s)
            x, y = self.unit(s, span)
            angle = round(degrees(atan2(y, x)) / 2) * 2
            tile = turned(mode, angle)
            offset = 72
            if amount < 1:
                offset = max(1, round(72 * amount))
                tile = tile.resize((2 * offset, 2 * offset), Image.Resampling.LANCZOS)
            base.paste(tile, (round(pos[0]) - offset, round(pos[1]) - offset), tile)

        if self.mode == "rail" and s > 31:
            # A second carriage has its own tangent around each bend.
            size = min(1, (s - 31) / 51)
            paste("carriage", max(0, s - 30 - 26 * size), 24, size)
        paste(self.mode, s, 34 if self.mode == "air" else 26)
