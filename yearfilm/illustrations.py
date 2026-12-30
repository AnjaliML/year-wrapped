"""Optional illustrations for an activity, a merge count or the travel total."""

from math import tau, pi, sin, cos, radians, sqrt
from functools import lru_cache
from random import Random
from PIL import Image, ImageDraw
import wrap


PAPER = "#fff3dc"
MIDNIGHT = "#102635"
MINT = "#93efce"
RED = "#f25d3e"
YELLOW = "#ffca59"
VIOLET = "#351e3e"
W, H = 720, 1280


def ball(d, x, y, r, colour, stroke=None, w=1):
    d.ellipse((x - r, y - r, x + r, y + r), fill=colour, outline=stroke, width=w)


def point(curve, t):
    t = max(0, min(1, t))
    u = 1 - t
    return tuple(
        a * u**3 + 3 * b * t * u * u + 3 * c * u * t * t + e * t**3
        for a, b, c, e in zip(*curve)
    )


def chain(curves):
    return [point(c, i / 80) for c in curves for i in range(80)] + [curves[-1][-1]]


def hikers(t):
    im = Image.new("RGB", (W, H), "#f8c74f")
    d = ImageDraw.Draw(im)
    cx, cy = 540, 674 - 52 * wrap.ease(t)
    ball(d, cx, cy, 114, "#fff1bd")
    for i, x in enumerate([142, 199, 240, 319, 385]):
        y = 566 + 34 * sin(t * 2.7 + i * 2.5)
        x += t * 62
        d.line(
            [(x - 14, y - 5), (x, y + 2), (x + 14, y - 5)], MIDNIGHT, 3, joint="curve"
        )
    # Layered silhouettes of hills and a continuous trail.
    for i, (y, amp, colour) in enumerate(
        [
            (676, 35, "#e98342"),
            (741, 55, "#b74831"),
            (809, 43, "#2d7665"),
            (903, 78, "#123f40"),
            (1107, 104, MIDNIGHT),
        ]
    ):
        edge = [
            (
                x,
                y
                + amp
                * (
                    0.81 * sin(0.008 * x + 2.46 * i + 0.2 * t)
                    + 0.32 * cos(0.018 * x + 2.1 * i)
                ),
            )
            for x in range(-2, 725, 4)
        ]
        d.polygon(edge + [(730, H), (-2, H)], colour)
    route = chain(
        [
            ((551, 722), (666, 796), (103, 796), (180, 898)),
            ((180, 898), (242, 975), (698, 902), (570, 1056)),
            ((570, 1056), (473, 1176), (248, 1110), (109, 1320)),
        ]
    )

    def edges(i):
        x, y = route[i]
        a = route[max(0, i - 1)]
        b = route[min(len(route) - 1, i + 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        f = (5 + 88 * (i / 240) ** 1.7) / sqrt(dx * dx + dy * dy)
        return (x - dy * f, y + dx * f), (x + dy * f, y - dx * f)

    left, right = zip(*(edges(i) for i in range(len(route))))
    d.polygon(list(left) + list(reversed(right)), PAPER)
    # Footprints appear in alternating pairs along the curve towards the sun.
    for j in range(19):
        q = 222 - j * 11
        if t + 0.055 < j * 0.044:
            break
        x, y = route[q]
        x1, y1 = route[q - 1]
        dx, dy = x1 - x, y1 - y
        h = sqrt(dx * dx + dy * dy)
        ux, uy = dx / h, dy / h
        s = (0.25 + 0.95 * (q / 240) ** 1.7) * wrap.ease((t + 0.06 - j * 0.044) / 0.08)
        if s < 0.04:
            continue

        def mapto(a, b):
            b += 11 * (-1 if j % 2 else 1)
            return x + s * (a * ux - b * uy), y + s * (a * uy + b * ux)

        d.polygon(
            [
                mapto(*p)
                for p in [(0, -5), (6, -6), (13, -4), (16, 0), (14, 5), (6, 6), (-1, 4)]
            ],
            RED,
        )
        ball(d, *mapto(-7, 0), 4.5 * s, RED)
    return im


def track(t):
    im = Image.new("RGB", (W, H), "#a0daf6")
    d = ImageDraw.Draw(im)
    cx, cy = 636, 1118
    # A bank of lanes in perspective, with staggered start lines.
    r0 = 172

    def pos(r, a):
        return (cx + r * cos(a), cy + r * sin(a))

    def turn(r):
        return (
            [(cx - r, H)]
            + [pos(r, pi + k * pi / 360) for k in range(181)]
            + [(W, cy - r)]
        )

    d.polygon(turn(r0 + 64 * 6) + [(W, H)], PAPER)
    d.polygon(turn(r0) + [(W, H)], "#66adce")
    for i in range(6):
        rr = r0 + 64 * i + 32
        d.polygon(
            turn(rr + 30) + list(reversed(turn(rr - 30))),
            "#16509c" if i % 2 == 0 else "#3580c0",
        )
        a = pi + 0.10 + i * 0.15
        d.line([pos(rr - 28, a), pos(rr + 29, a)], PAPER, 6)
    for i, length in [(5, 0.71), (1, 0.52), (3, 1.11)]:
        r = r0 + 64 * i + 32
        a = pi + 0.11 + length * (1.17 * t + 0.13)
        colour = RED if i == 3 else YELLOW
        arc = [pos(r, a - 0.46 + 0.46 * k / 32) for k in range(33)]
        d.line(arc, colour, 22, joint="curve")
        ball(d, *arc[-1], 18, PAPER)
        ball(d, *arc[-1], 12, colour)
    return im


def merge(t):
    im = Image.new("RGB", (W, H), VIOLET)
    d = ImageDraw.Draw(im)
    for i in range(7):
        x = 60 + 100 * i
        y = 638 + (i % 3) * 58
        path = chain(
            [
                ((x, 1320), (x, 1040), (x, 1210 - i * 14), (x, 1048)),
                ((x, 1048), (x, 882), (360, 990), (360, y)),
                ((360, y), (360, y - 30), (360, y - 34), (360, 595)),
            ]
        )
        ink = [RED, "#71d0ae", YELLOW, PAPER, "#89cff4", RED, YELLOW][i]
        d.line(path, "#594260", 7, joint="curve")
        n = min(240, round((t * 1.49 + 0.12 - i * 0.042) * 217))
        if n <= 0:
            continue
        d.line(path[: n + 1], ink, 10, joint="curve")
        for k in (55, 99):
            if k < n:
                ball(d, *path[k], 16, ink)
                ball(d, *path[k], 8, VIOLET)
        ball(d, *path[n], 12, ink)
    r = 28 + 11 * wrap.ease(t * 2)
    ball(d, 360, 595, r, VIOLET, MINT, 7)
    if t > 0.79:
        d.line([(344, 595), (356, 606), (377, 581)], MINT, 7, joint="curve")
    return im


R = 302
CY = 862


def globe_arrays():
    """Check the optional dependency before committing time to an encode."""
    try:
        import numpy
    except ImportError as exc:
        raise ValueError(
            "The globe needs NumPy. Install it with python -m pip install numpy"
        ) from exc
    return numpy


@lru_cache(1)
def atlas(latitude):
    LAT = radians(latitude)
    # Orthographic sphere. Sample the actual land mask as the viewing meridian turns.
    np = globe_arrays()

    y, x = np.mgrid[-R:R, -R:R].astype("float32") / R
    mask = x * x + y * y < 1
    z = np.sqrt(np.maximum(0, 1 - x * x - y * y))
    lat = np.arcsin(np.clip(-y * cos(LAT) + z * sin(LAT), -1, 1))
    lon = np.arctan2(x, z * cos(LAT) + y * sin(LAT))
    a = (
        np.asarray(
            wrap.land().resize((3600, 1800), Image.Resampling.LANCZOS), dtype=np.float32
        )
        / 255
    )
    rows = np.clip(((pi / 2 - lat) * 1800 / pi).astype(np.int32), 0, 1799)
    cols = ((pi + lon) * 3600 / tau).astype(np.int32)
    shade = np.clip(0.72 + 0.34 * z - 0.12 * x - 0.10 * y, 0.43, 1.12)
    return a, rows, cols, mask, shade


def globe(t, routes, center):
    np = globe_arrays()

    LAT = radians(center[1])
    meridian = center[0] - 14 + 28 * wrap.ease(t)
    a, rows, cols, mask, shade = atlas(center[1])
    land = a[rows, (cols + round(10 * meridian)) % 3600]
    world = np.empty((2 * R, 2 * R, 3), dtype="uint8")
    for j, (o, continent, b) in enumerate(
        zip((11, 64, 83), (95, 188, 151), (16, 38, 53))
    ):
        world[:, :, j] = np.where(mask, (o + (continent - o) * land) * shade, b).astype(
            "uint8"
        )
    im = Image.new("RGB", (720, 1280), MIDNIGHT)
    im.paste(Image.fromarray(world), (360 - R, CY - R))
    d = ImageDraw.Draw(im, "RGBA")
    rng = Random(73)
    for k in range(95):
        x, y = rng.randrange(24, 696), rng.randrange(520, 1235)
        if (x - 360) ** 2 + (y - CY) ** 2 > (R + 16) ** 2:
            ball(d, x, y, rng.choice([1, 2, 2]), "#b4dfdcb3")

    def proj(pt):
        lon, lat = radians(pt[0] - meridian), radians(pt[1])
        z = sin(LAT) * sin(lat) + cos(LAT) * cos(lat) * cos(lon)
        return (
            360 + R * cos(lat) * sin(lon),
            CY - R * (cos(LAT) * sin(lat) - sin(LAT) * cos(lat) * cos(lon)),
            z,
        )

    def mesh(coords, colour="#b8f5e445", width=1):
        seg = []
        for pt in coords:
            x, y, z = proj(pt)
            if z > 0:
                seg.append((x, y))
            else:
                if len(seg) > 1:
                    d.line(seg, colour, width)
                seg = []
        if len(seg) > 1:
            d.line(seg, colour, width)

    for i in range(-180, 180, 20):
        mesh((i, j) for j in range(-90, 91, 3))
    for i in range(-60, 81, 20):
        mesh((j, i) for j in range(-180, 181, 3))
    ball(d, 360, CY, R + 1, None, "#75c6b5", 3)

    # Keep the far side behind the globe, including paths across the date line.
    for path in routes:
        mesh(path[: 1 + round(wrap.ease(min(t * 1.4, 1)) * (len(path) - 1))], YELLOW, 4)
        for pt in (path[0], path[-1]):
            x, y, z = proj(pt)
            if z > 0:
                ball(d, x, y, 5, PAPER, MIDNIGHT, 1)
    return im
