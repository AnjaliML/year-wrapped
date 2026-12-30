"""Portrait compositions. The map, kilometre strip and replay index use the same frames."""

import math
from contextlib import ExitStack, closing
from itertools import repeat
from PIL import Image, ImageDraw, ImageOps, ImageChops

import wrap
from . import illustrations as art, motion
from .plan import MOVIES, require

W, H = wrap.W, wrap.H
PAPER, TEAL, INK, MINT = wrap.PAPER, wrap.TEAL, art.MIDNIGHT, art.MINT
ACCENT = art.YELLOW


def great_circle(a, b):
    def vector(lon, lat):
        x, y = map(math.radians, (lon, lat))
        return math.cos(y) * math.cos(x), math.cos(y) * math.sin(x), math.sin(y)

    u, v = vector(*a), vector(*b)
    angle = math.acos(max(-1, min(1, sum(x * y for x, y in zip(u, v)))))
    # Exactly antipodal points have no unique shortest arc.
    if abs(math.sin(angle)) < 1e-7:
        return [a, b]
    path = []
    for j in range(65):
        t = j / 64
        x, y, z = [
            math.sin((1 - t) * angle) * p + math.sin(t * angle) * q
            for p, q in zip(u, v)
        ]
        path.append(
            (
                math.degrees(math.atan2(y, x)),
                math.degrees(math.atan2(z, math.hypot(x, y))),
            )
        )
    return path


def route(row):
    points = row["way"]
    if row["mode"] == "air":
        return [pt for a, b in zip(points, points[1:]) for pt in great_circle(a, b)]
    return points


def geography(row):
    # Unwrap successive longitudes before fitting a regional map.
    points = []
    for lon, lat in route(row) if row["move"] else [row["point"]]:
        if points:
            x = points[-1][0]
            lon = x + wrap.wrap_lon(lon - x)
        points.append((lon, lat))
    xs, ys = zip(*points)
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    aspect = max(0.23, math.cos(math.radians(cy)))
    scale = min(
        850,
        442 / max(0.01, (max(xs) - min(xs)) * aspect),
        422 / max(0.01, max(ys) - min(ys)),
    )
    sx, sy = aspect * scale, scale
    xy = [(360 + (x - cx) * sx, 554 - (y - cy) * sy) for x, y in points]
    land = wrap.land()
    left = cx - 360 / sx
    top = cy + 554 / sy
    area = Image.new("L", (W, H))
    for k in range(
        math.floor((left + 180) / 360), math.floor((left + W / sx + 180) / 360) + 1
    ):
        patch = land.transform(
            (W, H),
            Image.Transform.AFFINE,
            (32 / sx, 0, (left + 180 - 360 * k) * 32, 0, 32 / sy, (90 - top) * 32),
            Image.Resampling.BILINEAR,
        )
        area = ImageChops.lighter(area, patch)
    base = ImageOps.colorize(area, "#0c2833", "#386960")
    d = ImageDraw.Draw(base, "RGBA")
    for x in range(0, W, 78):
        d.line((x, 0, x, H), "#ffffff10")
    for y in range(46, H, 78):
        d.line((0, y, W, y), "#ffffff10")
    for y in range(900, 1184):
        d.line((0, y, W, y), (6, 35, 41, round(184 * wrap.ease((y - 900) / 250))))
    return base, motion.Track(xy, row.get("mode", "link"))


def label(d, xy, txt, colour):
    face = wrap.font(2, 28)
    width = face.getlength(txt)
    require(width <= 626, "Use a shorter place name")
    x = min(670 - width / 2, max(50 + width / 2, xy[0]))
    y = xy[1]
    d.rounded_rectangle(
        (x - width / 2 - 12, y - 23, x + width / 2 + 12, y + 23), radius=7, fill=INK
    )
    d.text((x, y), txt, fill=colour, font=face, anchor="mm")


def travelling(im, track, row, u):
    d = ImageDraw.Draw(im)
    a, b = track.nodes[0], track.nodes[-1]
    if row["move"]:
        track.plan(im)
        track.trail(im, u)
        wrap.dot(d, *a, 9, PAPER, INK, 2)
        side = 1 if b[1] < a[1] else -1
        label(d, (a[0], a[1] + side * 87), row["origin"], PAPER)
        wrap.dot(d, *b, 16, None, PAPER, 2)
        label(d, (b[0], b[1] - side * 87), row["main"], ACCENT)
        if row["mode"] == "link":
            wrap.dot(d, *track.at(u * track.length), 11, wrap.CORAL, PAPER, 2)
        else:
            track.vehicle(im, u)
    else:
        wrap.dot(d, *b, 12, wrap.CORAL, PAPER, 3)


def lines(d, txt, top, size, max_lines, colour, face=2, width=620):
    font = wrap.font(face, size)
    blocks = []
    for word in txt.split():
        require(font.getlength(word) <= width, "Shorten or split a long word")
        if blocks and font.getlength(blocks[-1] + " " + word) <= width:
            blocks[-1] += " " + word
        else:
            blocks.append(word)
    require(
        len(blocks) <= max_lines,
        f"Text needs {len(blocks)} lines, limit {max_lines}: {txt[:32]}",
    )
    for j, block in enumerate(blocks):
        d.text((48, top + j * (size + 8)), block, fill=colour, font=font, anchor="lt")


def pictures(stack, file, n, start=0):
    if not file:
        return repeat(None, n)
    if file.suffix.lower() in MOVIES:
        return stack.enter_context(
            closing(wrap.video({"asset": file, "n": n, "start": start}))
        )
    with Image.open(file) as src:
        image = wrap.still(src)
        image.thumbnail((1440, 2200), Image.Resampling.LANCZOS)
    return repeat(image, n)


def print_image(im, pic, box, frame=0, progress=1, birds=False, rise=1):
    x, y, w, h = box
    view = ImageOps.contain(pic, (w, h), Image.Resampling.LANCZOS)
    x += (w - view.width) // 2
    y += (h - view.height) // 2
    if birds:
        pen = ImageDraw.Draw(view)
        for k in range(4):
            u = int((0.08 + 0.63 * progress + 0.09 * k) * view.width)
            v = int((0.21 + 0.04 * math.sin(k * 2) - 0.09 * progress) * view.height)
            flap = int(5 * math.sin(progress * 9 * math.pi + k) + 5)
            pen.line(
                [(u - 13, v - flap), (u, v), (u + 13, v - flap)], fill=INK, width=3
            )
    if frame:
        view = ImageOps.expand(view, frame, fill=PAPER)
        x, y = x - frame, y - frame
        up = round((1 - wrap.ease(rise)) * view.height)
        if up >= view.height:
            return
        view = view.crop((0, 0, view.width, view.height - up))
        y += up
    im.paste(view, (x, y))


def visit(row):
    base, track = geography(row)
    move, n = row["move"], row["n"]
    with ExitStack() as stack:
        panels = pictures(stack, row["asset"], n - move)
        for i in range(n):
            im = base.copy()
            t = min(1, i / max(1, move))
            u = 0.55 * t + 0.45 * wrap.ease(t)
            if not row["asset"] or i <= move:
                travelling(im, track, row, u)
            if i >= move:
                pic = next(panels)
                if pic is not None:
                    # Eight-frame entrance, followed by a complete unclipped print.
                    progress = (i - move) / max(1, n - move - 1)
                    print_image(
                        im,
                        pic,
                        (34, 105, 652, 864),
                        6,
                        progress,
                        row.get("birds"),
                        (i - move) / 8,
                    )
            location_text(im, row)
            current = round(row["base"] + row["measured"] * u) if move else 0
            meter(im, row, current)
            yield im
        require(next(panels, None) is None, "Excess postcard frames")


def meter(im, row, current):
    d = ImageDraw.Draw(im)
    d.rectangle((0, 1180, W, H), fill=INK)
    if row.get("move"):
        tile = motion.turned(row["mode"], 0) if row["mode"] != "link" else None
        if tile:
            tile = tile.resize((78, 78), Image.Resampling.LANCZOS)
            im.paste(tile, (34, 1190), tile)
        wrap.caption(
            d,
            120 if tile else 45,
            1228,
            f"+{row['increment']:,} km",
            35,
            ACCENT,
            2,
            225,
        )
        wrap.caption(d, 363, 1228, "TOTAL", 23, MINT, 1, 83)
    else:
        wrap.caption(d, 45, 1228, "TRAVEL SO FAR", 24, MINT, 1, 270)
    wrap.caption(d, 676, 1228, f"{current:,} km", 36, PAPER, 2, 207, "rm")


def feature(row):
    n = row["n"]
    paper = row["kind"] == "paper"
    talk = row["kind"] == "talk"
    cover_n = 2 * wrap.FPS if row.get("cover") else 0
    with ExitStack() as stack:
        film = pictures(stack, row["asset"], n - cover_n, row["start"])
        pair = pictures(stack, row.get("pair"), n - cover_n, row["start"])
        cover = pictures(stack, row.get("cover"), cover_n)
        for i in range(n):
            im = Image.new("RGB", (W, H), "white" if paper else PAPER if talk else TEAL)
            feature_text(im, row)
            if i < cover_n:
                print_image(im, next(cover), (48, 405, 624, 474))
            else:
                pic, second = next(film), next(pair)
                if second:
                    print_image(im, pic, (35, 420, 316, 450))
                    print_image(im, second, (369, 420, 316, 450))
                elif pic:
                    print_image(
                        im, pic, (48, 405, 624, 474) if paper else (32, 110, 656, 792)
                    )
            yield im
        for stream in (film, pair):
            require(next(stream, None) is None, "Excess clip frames")


def statistic(row):
    fn, bg, ink, accent = {
        "walk": (art.hikers, None, INK, INK),
        "run": (art.track, None, INK, "#153f89"),
        "merge": (art.merge, None, PAPER, MINT),
        "plain": (None, INK, PAPER, ACCENT),
        "globe": (None, None, PAPER, ACCENT),
    }[row.get("style", "globe")]
    globe = row["kind"] == "globe"
    if globe:
        paths = row["routes"]
        center = paths[0][0] if paths else (0, 0)
        segments = []
        for path in paths:
            for a, b in zip(path, path[1:]):
                segments.append(great_circle(a, b))
    for i in range(row["n"]):
        t = i / max(1, row["n"] - 1)
        if globe:
            im = art.globe(t, segments, center)
        elif fn:
            im = fn(t)
        else:
            im = Image.new("RGB", (W, H), bg)
            motif = Image.new("RGB", (W, H), bg)
            wrap.engraving(ImageDraw.Draw(motif), t, ink, accent)
            im.paste(motif.crop((0, 191, W, 1019)).resize((535, 615)), (92, 527))
        stat_text(im, row, t, i, ink, accent)
        yield im


def scene(row, last, number):
    if row["kind"] == "place":
        yield from visit(row)
        return
    if row["kind"] in ("title", "end"):
        yield from wrap.scene(row, last, number)
        return
    images = statistic(row) if row["kind"] in ("globe", "stat") else feature(row)
    for image in images:
        if row["kind"] != "globe":
            meter(image, row, row["total"])
        yield image


def feature_text(im, row):
    paper = row["kind"] == "paper"
    talk = row["kind"] == "talk"
    visual = bool(row["asset"])
    d = ImageDraw.Draw(im)
    if paper or talk:
        wrap.caption(d, 48, 75, row["label"], 25, TEAL, 1, 622)
        d.line((48, 116, 672, 116), TEAL, 2)
        lines(
            d,
            row["main"],
            170 if visual else 343,
            49 if paper else 59,
            4 if visual else 6,
            wrap.PLUM,
            2 if paper else 0,
        )
        d.line((48, 915, 672, 915), wrap.PLUM, 2)
        lines(d, row["detail"], 955, 25, 6, INK)
    else:
        wrap.caption(d, 46, 65, row["label"], 24, MINT, 1, 624)
        lines(d, row["main"], 945, 44, 2, PAPER, 0)
        lines(d, row["detail"], 1058, 26, 3, PAPER)


def location_text(im, row):
    d = ImageDraw.Draw(im)
    wrap.caption(d, 46, 56, row["label"], 25, MINT, 1, 622)
    wrap.caption(d, 44, 1027, row["main"], 67, PAPER, 0, 625)
    lines(d, row["detail"], 1080, 29, 2, PAPER)


def stat_text(im, row, t, i, ink, accent):
    globe = row["kind"] == "globe"
    d = ImageDraw.Draw(im)
    title, desc = row["main"], row["detail"]
    if globe and row["extra"] and i < wrap.FPS * 1.5:
        title, desc = f"+{row['extra']:,} km", "Other journeys"
    wrap.caption(d, 48, 94, row["label"], 24, ink, 1, 624)
    d.line((48, 143, 672, 143), ink, 2)
    wrap.caption(d, 42, 264 + 18 * (1 - wrap.ease(t * 5)), title, 153, accent, 0, 627)
    wrap.caption(d, 49, 438, desc, 70, ink, 0, 619)


def check_layout(rows, cut):
    """Use the production lettering for all text, without opening any movie."""
    page = Image.new("RGB", (W, H))
    for idx, r in enumerate(rows):
        try:
            kind = r["kind"]
            if kind in ("title", "end"):
                next(wrap.scene(r, None, 0))
                continue
            if kind == "place":
                location_text(page, r)
                if r["move"]:
                    for name in (r["origin"], r["main"]):
                        label(ImageDraw.Draw(page), (360, 430), name, PAPER)
            elif kind in ("stat", "globe"):
                if kind == "globe":
                    art.globe_arrays()
                for frame in (0, r["n"] - 1):
                    stat_text(page, r, 1, frame, PAPER, MINT)
            else:
                feature_text(page, r)
            if kind != "globe":
                meter(page, r, r["total"])
        except ValueError as err:
            raise ValueError(f"{cut}, {kind} at scene {idx}: {err}") from err
