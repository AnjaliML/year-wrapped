"""Offline CSV to portrait MP4. All scene times are quantised to frames."""

import argparse
import csv
import json
import math
import os
import errno
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

W, H, FPS = 720, 1280, 30
ROOT = Path(__file__).resolve().parent / "resources"
PAPER, INK, TEAL = "#f3efe8", "#12100d", "#254c4a"
CORAL, PLUM, MINT = "#ff795d", "#68236d", "#addbd1"
FONTS = [
    "fraunces-normal-600",
    "ibm-plex-mono-normal-400",
    "ibm-plex-sans-normal-500",
    "cormorant-garamond-italic-500",
]
FIELDS = "kind,seconds,label,main,detail,asset,lat,lon,start".split(",")


def ease(t):
    t = max(0, min(1, t))
    return t * t * (3 - 2 * t)


@lru_cache(128)
def font(face, size):
    folder = os.environ.get("WRAP_FONTS")
    if folder:
        return ImageFont.truetype(str(Path(folder) / (FONTS[face] + ".ttf")), size)
    for names in (
        ("Georgia Bold.ttf", "Menlo.ttc", "Arial.ttf", "Georgia Italic.ttf"),
        (
            "DejaVuSerif-Bold.ttf",
            "DejaVuSansMono.ttf",
            "DejaVuSans.ttf",
            "DejaVuSerif-Italic.ttf",
        ),
        ("georgiab.ttf", "cour.ttf", "arial.ttf", "georgiai.ttf"),
    ):
        try:
            return ImageFont.truetype(names[face], size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def caption(d, x, y, s, size, colour, face=0, span=615, anchor="lm"):
    if not s:
        return
    f = font(face, size)
    if f.getlength(s) > span:
        size = int(size * span / f.getlength(s))
        if size < 18:
            raise ValueError(f"Shorten caption: {s}")
        f = font(face, size)
    d.text((x, int(y)), s, fill=colour, font=f, anchor=anchor)


def dot(d, x, y, r, fill=None, outline=None, width=1):
    d.ellipse((x - r, y - r, x + r, y + r), fill, outline, width)


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as src:
        rows = csv.DictReader(src)
        if rows.fieldnames != FIELDS:
            raise ValueError("Expected " + ",".join(FIELDS))
        for row in rows:
            if None in row or None in row.values():
                raise ValueError(f"Check column count at line {rows.line_num}")
            kind = row["kind"]
            row["n"] = round(float(row["seconds"]) * FPS)
            if (
                kind not in {"title", "place", "stat", "clip", "photo", "end"}
                or not 1 <= row["n"] <= 3600
            ):
                raise ValueError(f"Invalid kind or duration at line {rows.line_num}")
            if kind == "place":
                x, y = float(row["lon"]), float(row["lat"])
                if not (-180 <= x <= 180 and -90 <= y <= 90):
                    raise ValueError("Coordinates out of range")
                row["point"] = (x, y)
            if not row["main"].strip() or any(
                "\n" in row[c] or "\r" in row[c] for c in ("main", "label", "detail")
            ):
                raise ValueError("Supply a main label and keep each field on one line")
            if row["asset"] and kind not in {"photo", "place", "clip"}:
                raise ValueError("Unexpected asset")
            if row["asset"]:
                media = (path.parent / row["asset"]).resolve(strict=True)
                if (
                    not media.is_relative_to(path.parent.resolve())
                    or not media.is_file()
                ):
                    raise ValueError("Media must be within the CSV directory")
                if kind == "clip" and media.suffix.lower() not in {
                    ".mp4",
                    ".m4v",
                    ".mov",
                }:
                    raise ValueError("Expected local MP4, M4V or MOV")
                row["asset"] = media
            elif kind in {"photo", "clip"}:
                raise ValueError("Missing media")
            yield row


@lru_cache(1)
def land():
    with Image.open(ROOT / "earth.png") as mask:
        return mask.convert("L")


def wrap_lon(x):
    return (x + 180) % 360 - 180


def atlas(a, b, t):
    # Local equirectangular projection. Show the shortest longitude interval.
    dx, dy = wrap_lon(b[0] - a[0]), b[1] - a[1]
    lat = (a[1] + b[1]) / 2
    aspect = max(0.23, math.cos(math.radians(lat)))
    scale = min(126, 485 / max(0.01, abs(dx) * aspect), 460 / max(0.01, abs(dy)))
    scale = max(2.1 / aspect, scale * (0.92 + 0.08 * ease(t)))
    cx = wrap_lon(a[0] + dx / 2)
    left = (cx + 180 - W / 2 / scale / aspect) * 32
    top = (90 - lat - H / 2 / scale) * 32
    mask = land()
    sx, sy = 32 / (scale * aspect), 32 / scale

    def project(offset):
        return mask.transform(
            (W, H),
            Image.Transform.AFFINE,
            (sx, 0, left + offset, 0, sy, top),
            Image.Resampling.BILINEAR,
        )

    area = project(0)
    from PIL import ImageChops

    if left < 0:
        area = ImageChops.lighter(area, project(mask.width))
    if left + W * sx > mask.width:
        area = ImageChops.lighter(area, project(-mask.width))
    im = ImageOps.colorize(area, "#102c31", "#306260")
    d = ImageDraw.Draw(im, "RGBA")
    for x in range(0, W, 60):
        d.line((x, 0, x, H), "#ffffff12")
    for y in range(40, H, 60):
        d.line((0, y, W, y), "#ffffff12")

    def arc(u):
        return (
            360 + (u - 0.5) * dx * scale * aspect,
            640
            - (u - 0.5) * dy * scale
            - 86 * math.sin(math.pi * u) * min(1, abs(dx) * scale / 300),
        )

    path = [arc(i / 120) for i in range(121)]
    d.line(path, "#ffffff69", 2)
    d.line(path[: int(t * 120) + 1] + [arc(t)], CORAL, 5)
    dot(d, *arc(0), 7, PAPER)
    dot(d, *arc(1), 16, None, PAPER, 2)
    dot(d, *arc(t), 11, CORAL)
    dot(d, *arc(t), 5, PAPER)
    return im


def card(im, pic, t, show, full=False):
    # The image enters as a print. Fit landscape photographs without cutting faces.
    w = W if full else 616
    h = H if full else min(759, round(w * pic.height / pic.width))
    y = round((H - h) / 2 + (1 - show) * 1100)
    zoom = 1 + 0.035 * t
    box = ImageOps.fit(
        pic, (round(w * zoom), round(h * zoom)), Image.Resampling.BICUBIC
    )
    x0, y0 = (box.width - w) // 2, (box.height - h) // 2
    x = (W - w) // 2
    if not full:
        ImageDraw.Draw(im).rectangle((x - 9, y - 9, x + w + 8, y + h + 8), PAPER)
    im.paste(box.crop((x0, y0, x0 + w, y0 + h)), (x, y))


def engraving(d, t, colour, accent):
    # Twelve closed curves sharing one oscillating centre.
    for i in range(12):
        line = []
        for j in range(241):
            a = math.tau * j / 240
            r = (123 + i * 17) * (
                1
                + 0.12 * math.cos(3 * a + i * 0.19 + 2 * t)
                + 0.055 * math.sin(5 * a - 3 * t)
            )
            line.append((360 + r * math.cos(a), 605 + r * math.sin(a)))
        d.line(
            line, accent if i == int(11 * t) else colour, 4 if i == int(11 * t) else 2
        )
        dot(d, *line[int(240 * ((t + i / 12) % 1))], 5, accent)


def movie_input(row):
    start = float(row["start"] or 0)
    if not math.isfinite(start) or start < 0:
        raise ValueError("Invalid start")
    return [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-threads",
        "1",
        "-protocol_whitelist",
        "file",
        "-f",
        "mov",
        "-ss",
        str(start),
        "-i",
        str(row["asset"]),
        "-an",
    ]


def video(row):
    cmd = movie_input(row) + [
        "-vf",
        f"fps={FPS},scale='if(gt(sar,0),iw*sar,iw)':ih,setsar=1,scale=720:920:force_original_aspect_ratio=decrease,pad=720:920:(ow-iw)/2:(oh-ih)/2:color=0x12100d",
        "-frames:v",
        str(row["n"]),
        "-pix_fmt",
        "rgb24",
        "-f",
        "rawvideo",
        "-",
    ]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:
        try:
            for _ in range(row["n"]):
                frame = proc.stdout.read(W * 920 * 3)
                if len(frame) != W * 920 * 3:
                    raise ValueError(f"Clip too short: {row['asset'].name}")
                yield Image.frombytes("RGB", (W, 920), frame)
        finally:
            proc.stdout.close()
        if proc.wait():
            raise RuntimeError("Video decode failed")


def still(src):
    """Orient the image and flatten transparency before resizing."""
    image = ImageOps.exif_transpose(src)
    if "A" in image.getbands() or "transparency" in image.info:
        rgba = image.convert("RGBA")
        page = Image.new("RGB", rgba.size, PAPER)
        page.paste(rgba, (0, 0), rgba)
        return page
    return image.convert("RGB")


def scene(row, last, number):
    kind, n = row["kind"], row["n"]
    main, label, detail = (row[k] for k in ("main", "label", "detail"))
    clip = video(row) if kind == "clip" else None
    pic = None
    if kind != "clip" and row["asset"]:
        with Image.open(row["asset"]) as src:
            pic = still(src)
            pic.thumbnail((1450, 2300))
    for i in range(n):
        t = i / max(1, n - 1)
        fade = ease(i / min(10, n * 0.23))
        if kind == "place":
            pt = row["point"]
            im = atlas(last or pt, pt, ease(t / (0.34 if pic else 0.77)))
            if pic and t > 0.30:
                card(im, pic, t, ease((t - 0.30) / 0.16))
            d = ImageDraw.Draw(im)
            caption(d, 52, 124, label, 26, MINT, 1)
            caption(d, 52, 1100 + 25 * (1 - fade), main, 76, PAPER)
            caption(d, 54, 1174, detail, 30, PAPER, 2)
        elif kind == "clip":
            im = Image.new("RGB", (W, H), INK)
            im.paste(next(clip), (0, 165))
            d = ImageDraw.Draw(im)
            caption(d, 48, 109, main, 48, PAPER)
            caption(d, 48, 1129, detail, 29, PAPER, 2)
            caption(d, 48, 1186, label, 21, CORAL, 1)
        elif kind == "photo":
            im = Image.new("RGB", (W, H), TEAL)
            card(im, pic, t, 1)
            d = ImageDraw.Draw(im)
            caption(d, 52, 134, label, 25, MINT, 1)
            caption(d, 52, 1100, main, 69, PAPER)
            caption(d, 54, 1170, detail, 28, PAPER, 2)
        else:
            dark = kind == "end" or (kind == "stat" and number % 2)
            bg, fg, ink = (INK, PAPER, CORAL) if dark else (PAPER, TEAL, PLUM)
            im = Image.new("RGB", (W, H), bg)
            d = ImageDraw.Draw(im)
            caption(d, 52, 130, label, 26, ink, 1)
            if kind == "stat":
                for j in range(72):
                    a = math.tau * j / 72 - math.pi / 2
                    r = 280 + 10 * math.cos(6 * a + t * 5)
                    active = j < 72 * ease(t * 1.55)
                    dot(
                        d,
                        360 + r * math.cos(a),
                        610 + r * math.sin(a),
                        7 if active else 3,
                        ink if active else fg,
                    )
                caption(d, 360, 610 + 20 * (1 - fade), main, 137, fg, 0, 493, "mm")
            else:
                engraving(d, t, fg, ink)
                caption(d, 360, 610, main, 85, ink, 0, 204, "mm")
            caption(d, 52, 1090, detail, 68, fg, 3)
        yield im
    if clip:
        next(clip, None)


def stamp(frames):
    secs, ms = divmod(round(frames * 1000 / FPS), 1000)
    m, s = divmod(secs, 60)
    return f"{m // 60:02}:{m % 60:02}:{s:02}.{ms:03}"


def remove_created(path, info):
    try:
        if os.path.samestat(path.lstat(), info):
            path.unlink()
    except FileNotFoundError:
        pass


def publish(source, target):
    """No clobber, including filesystems without hard links."""
    info = source.stat()
    try:
        os.link(source, target)
        return info
    except OSError as error:
        if error.errno not in (
            errno.ENOTSUP,
            errno.EOPNOTSUPP,
            errno.EPERM,
            errno.ENOSYS,
            errno.EXDEV,
        ):
            raise
    # Both paths are on the same volume. Reserve the name without
    # copying any bytes: FAT can change file identity on first write.
    with target.open("xb"):
        pass
    reservation = target.lstat()
    try:
        os.replace(source, target)
    except BaseException:
        remove_created(target, reservation)
        raise
    return target.lstat()


def render(path, out):
    render_rows(list(read(path)), out, scene)


def render_rows(rows, out, draw_scene):
    """Share the encoder and output checks with the optional story recipe."""
    vtt = out.with_suffix(".vtt")
    if not rows or out.suffix.lower() != ".mp4":
        raise ValueError("Supply scenes and an MP4 destination")
    if out.exists() or vtt.exists():
        raise FileExistsError("Choose a new MP4 and VTT name")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        dest = Path(temp) / "film.mp4"
        args = [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "rawvideo",
            "-pixel_format",
            "rgb24",
            "-video_size",
            f"{W}x{H}",
            "-framerate",
            str(FPS),
            "-i",
            "-",
            "-an",
            "-vf",
            "scale=out_color_matrix=bt709:out_range=tv",
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-x264-params",
            "colorprim=bt709:transfer=bt709:colormatrix=bt709",
            "-c:v",
            "libx264",
            "-threads",
            "2",
            "-preset",
            "veryfast",
            "-crf",
            "17",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(dest),
        ]
        last, count, cues = None, 0, ["WEBVTT\n"]
        with subprocess.Popen(args, stdin=subprocess.PIPE) as enc:
            stat_index = 0
            for row in rows:
                if row["kind"] == "stat":
                    stat_index += 1
                written = 0
                for im in draw_scene(row, last, stat_index):
                    if im.mode != "RGB" or im.size != (W, H):
                        raise ValueError("Expected a 720 by 1280 RGB frame")
                    enc.stdin.write(im.tobytes())
                    written += 1
                if written != row["n"]:
                    raise ValueError("Scene length differs from its plan")
                last = row.get("point", last)
                end = count + row["n"]
                words = " · ".join(
                    row[f] for f in ("label", "main", "detail") if row[f]
                )
                if row["kind"] == "clip" and row["detail"]:
                    words = row["detail"]
                words = row.get("cue", words)
                words = (
                    " ".join(words.split())
                    .replace("&", "&amp;")
                    .replace("<", "&lt;")
                    .replace(">", "&gt;")
                )
                cues.append(f"{stamp(count)} --> {stamp(end)}\n{words}\n")
                count = end
            enc.stdin.close()
            if enc.wait():
                raise RuntimeError("Encode failed")
        streams = json.loads(
            subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(dest)]
            )
        )["streams"]
        (stream,) = streams
        if (stream["codec_name"], stream["pix_fmt"], int(stream["nb_frames"])) != (
            "h264",
            "yuv420p",
            count,
        ):
            raise ValueError("Unexpected output")
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-xerror",
                "-threads",
                "1",
                "-i",
                str(dest),
                "-f",
                "null",
                "-",
            ],
            check=True,
        )
        subtitles = Path(temp) / "film.vtt"
        subtitles.write_text("\n".join(cues), encoding="utf8")
        info = publish(dest, out)
        try:
            publish(subtitles, vtt)
        except BaseException:
            remove_created(out, info)
            raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("output", type=Path)
    opts = parser.parse_args()
    render(opts.csv, opts.output)
