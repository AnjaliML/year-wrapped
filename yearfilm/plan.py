"""Validate one local edition and compile its scene and distance clocks."""

import hashlib
import json
import math
import subprocess as sp
import shutil
import wave
from pathlib import Path

from PIL import Image

from wrap import FPS, wrap_lon, movie_input

MODES = {"rail", "car", "coach", "shuttle", "air", "link"}
MOVIES = {".mp4", ".mov", ".m4v"}
KINDS = {
    "place": {"mode", "km", "via", "travel", "sound"},
    "photo": {"asset"},
    "clip": {"asset", "start"},
    "paper": {"asset", "pair", "cover", "start"},
    "talk": set(),
    "stat": {"style"},
}
COMMON = {"kind", "main", "detail", "label", "seconds", "cue"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(obj, names):
    require(isinstance(obj, dict), "Expected a JSON object")
    unknown = obj.keys() - names
    require(not unknown, f"Unknown fields: {sorted(unknown)}")


def unique(pairs):
    result = {}
    for k, v in pairs:
        require(k not in result, f"Duplicate field: {k}")
        result[k] = v
    return result


def text(value, required=False):
    require(isinstance(value, str) and value.isprintable(), "Use single-line text")
    value = value.strip()
    require(not required or value, "Missing text")
    return value


def number(value, low=0, high=1_000_000):
    require(
        type(value) in (float, int) and low <= value <= high,
        f"Expected {low} to {high}",
    )
    return value


def point(lat, lon):
    return number(lon, -180, 180), number(lat, -90, 90)


def chord_km(a, b):
    """Length of a short great-circle arc on a mean-radius Earth."""
    lat, end = math.radians(a[1]), math.radians(b[1])
    dl = math.radians(wrap_lon(b[0] - a[0]))
    h = (
        math.sin((end - lat) / 2) ** 2
        + math.cos(lat) * math.cos(end) * math.sin(dl / 2) ** 2
    )
    return 12742.0176 * math.asin(math.sqrt(min(1, max(0, h))))


def digest(file):
    sha = hashlib.sha256()
    with file.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(block)
    return sha.hexdigest()


def local(root, name):
    relative = Path(text(name, True))
    require(
        not relative.anchor
        and ".." not in relative.parts
        and "\\" not in name
        and ":" not in name,
        "Use a relative path inside the input folder",
    )
    file = (root / relative).resolve(strict=True)
    require(
        file.is_relative_to(root) and file.is_file(),
        "Input outside the project or not a file",
    )
    return file


def inspect_media(file, sound):
    if sound:
        try:
            with wave.open(str(file)) as w:
                require(
                    w.getcomptype() == "NONE"
                    and w.getnchannels() in (1, 2)
                    and w.getsampwidth() in (1, 2, 3, 4)
                    and w.getframerate() > 0
                    and w.getnframes() > 0,
                    "Use nonempty mono or stereo PCM WAV",
                )
                # A pipe can leave a placeholder data length in an otherwise
                # readable WAV. Check the actual samples before mixing.
                size = w.getnchannels() * w.getsampwidth()
                read = 0
                while chunk := w.readframes(65536):
                    read += len(chunk)
                require(
                    read == w.getnframes() * size,
                    "Incomplete WAV data. Export a finished PCM WAV file",
                )
                return w.getnframes(), w.getframerate()
        except (EOFError, wave.Error, RuntimeError) as err:
            raise ValueError("Invalid WAV file. Use mono or stereo PCM WAV") from err
    if file.suffix.lower() not in MOVIES:
        formats = ["JPEG", "PNG", "WEBP"]
        try:
            with Image.open(file, formats=formats) as im:
                im.verify()
            # verify() does not read JPEG pixels. Decode them before starting
            # either edition, even when the file hash is correct.
            with Image.open(file, formats=formats) as im:
                im.load()
        except Image.DecompressionBombError as err:
            raise ValueError("Still image is too large. Resize it first") from err
        except (SyntaxError, EOFError, OSError) as err:
            raise ValueError("Invalid still image") from err
    return None


def check_clip(file, start, count):
    # A seek near a 24 fps boundary can leave fewer frames than the container
    # duration implies. Count the actual frames after the same seek and filter.
    cmd = movie_input({"start": start, "asset": file}) + [
        "-vf",
        f"fps={FPS}",
        "-frames:v",
        str(count),
        "-progress",
        "pipe:1",
        "-f",
        "null",
        "-",
    ]
    stats = sp.check_output(cmd, text=True)
    frames = [int(line[6:]) for line in stats.splitlines() if line.startswith("frame=")]
    require(
        frames and frames[-1] == count,
        "Clip too short after seeking and frame-rate conversion",
    )


def load(root, cut, snapshot=None):
    """Read exactly one manifest. Only files explicitly listed in it can be used."""
    root = Path(root).resolve(strict=True)
    require(cut in {"public", "family"}, "Unknown cut")
    doc = json.loads(
        local(root, cut + ".json").read_text(encoding="utf-8"), object_pairs_hook=unique
    )
    fields(
        doc,
        {
            "edition",
            "year",
            "name",
            "places",
            "scenes",
            "approved",
            "score",
            "other_km",
            "round_km",
            "limit",
            "finale",
        },
    )
    require(doc.get("edition") == cut, "Wrong edition")
    year = text(doc.get("year"), True)
    name = text(doc.get("name"), True)
    places = doc.get("places", {})
    scenes = doc.get("scenes")
    require(
        isinstance(scenes, list) and 0 < len(scenes) <= 500,
        "Supply scenes in screen order",
    )
    require(isinstance(places, dict), "Expected a places object")
    approved = doc.get("approved", {})
    require(isinstance(approved, dict), "Expected an approved file list")
    used = {}
    inspected = {}

    def media(key, sound=False):
        require(isinstance(key, str) and key in approved, f"Unapproved asset: {key!r}")
        if key not in used:
            source = local(root, key)
            if snapshot is not None:
                # Render only the immutable-by-convention copy whose bytes we checked.
                source = Path(
                    shutil.copyfile(
                        source, snapshot / f"{len(used)}{source.suffix.lower()}"
                    )
                )
            require(
                digest(source) == approved[key], f"File changed since approval: {key}"
            )
            used[key] = source
        file = used[key]
        if (file, sound) not in inspected:
            inspected[file, sound] = inspect_media(file, sound)
        return file

    def build(row, secs):
        nonlocal clock
        row["n"] = round(number(secs, 0.1, 120) * FPS)
        row["frame"] = clock
        row["end"] = row["frame"] + row["n"]
        row.setdefault("asset", None)
        row.setdefault("start", 0)
        row.setdefault("label", "")
        row.setdefault("detail", "")
        if "cue" not in row:
            row["cue"] = " · ".join(
                filter(
                    None,
                    (
                        row["main"],
                        row["detail"]
                        if row["kind"] in ("photo", "stat", "clip", "title", "end")
                        else "",
                    ),
                )
            )
        row["cue"] = " ".join(row["cue"].split())
        require(
            len(row["cue"]) * FPS <= row["n"] * 17,
            f"Shorten the cue or extend the scene: {row['main']}",
        )
        rows.append(row)
        clock = row["end"]

    rows = []
    clock = 0
    bookend = max(2.25, math.ceil(len(year + " · " + name) * FPS / 17) / FPS)
    build(dict(kind="title", main=year, detail=name), bookend)
    elapsed = 0.0
    seen = set()
    previous = last = None
    routes = []
    for i, raw in enumerate(scenes, 1):
        try:
            require(isinstance(raw, dict), "Expected a scene object")
            kind = text(raw.get("kind"), True)
            require(kind in KINDS, f"Unknown scene kind: {kind}")
            fields(raw, COMMON | KINDS[kind])
            main = text(raw.get("main"), True)
            detail = text(raw.get("detail", ""), kind == "paper")
            row = dict(
                kind=kind,
                main=main,
                label=text(raw.get("label", "")),
                detail=detail,
                total=round(elapsed),
            )
            if "cue" in raw:
                row["cue"] = text(raw["cue"], True)
            if kind == "place":
                require(main in places, f"Missing place: {main}")
                loc = places[main]
                fields(loc, {"lat", "lon", "card", "birds"})
                pt = point(loc.get("lat"), loc.get("lon"))
                row.update(point=pt, origin=previous, first=main not in seen)
                if row["first"] and "card" in loc:
                    row["asset"] = media(loc["card"])
                    row["birds"] = loc.get("birds", False)
                    require(type(row["birds"]) is bool, "birds must be true or false")
                seen.add(main)
                if previous is None:
                    require(
                        not KINDS[kind].intersection(raw),
                        "The opening place has no incoming trip",
                    )
                    row["move"] = 0
                else:
                    require(
                        main != previous,
                        "Use a photo or talk for a second scene in the same place",
                    )
                    mode = raw.get("mode", "link")
                    require(
                        isinstance(mode, str) and mode in MODES, "Unknown travel mode"
                    )
                    via = raw.get("via", [])
                    require(
                        isinstance(via, list)
                        and all(isinstance(v, list) and len(v) == 2 for v in via),
                        "via needs [lat, lon] pairs",
                    )
                    path = [last] + [point(*v) for v in via] + [pt]
                    km = raw.get("km")
                    row["basis"] = "great circle" if km == "arc" else "supplied"
                    if km == "arc":
                        km = math.fsum(chord_km(a, b) for a, b in zip(path, path[1:]))
                    else:
                        km = number(km)
                    before = elapsed
                    elapsed += km
                    row.update(
                        mode=mode,
                        way=path,
                        measured=km,
                        base=before,
                        total=round(elapsed),
                        increment=round(elapsed) - round(before),
                        move=round(number(raw.get("travel", 1.1), 0.5, 115) * FPS),
                    )
                    if "sound" in raw:
                        row["sound"] = media(raw["sound"], True)
                    routes.append(path)
                if "cue" not in raw and row["move"]:
                    with_km = f"{main} +{row['increment']:,} km"
                    full = f"{with_km} · {row['total']:,} km total"
                    seconds = number(raw.get("seconds", 3.5), 0.1, 120)
                    limit = round(seconds * FPS) * 17 / FPS
                    row["cue"] = next(
                        (v for v in [full, with_km, main] if len(v) <= limit), main
                    )
                last, previous = pt, main
            elif kind in ("clip", "photo", "paper"):
                if kind != "paper" or "asset" in raw:
                    row["asset"] = media(raw.get("asset"))
                is_movie = bool(
                    row.get("asset") and row["asset"].suffix.lower() in MOVIES
                )
                if kind != "paper":
                    require(
                        is_movie == (kind == "clip"),
                        "Expected a matching clip or still file",
                    )
                if "start" in raw:
                    require(is_movie, "start needs a movie")
                    row["start"] = number(raw["start"])
                if "pair" in raw:
                    row["pair"] = media(raw["pair"])
                    require(
                        is_movie and row["pair"].suffix.lower() in MOVIES,
                        "pair needs two source movies",
                    )
                if "cover" in raw:
                    row["cover"] = media(raw["cover"])
                    require(
                        row["cover"].suffix.lower() not in MOVIES and is_movie,
                        "Use a still cover before a movie",
                    )
            elif kind == "stat":
                row["style"] = text(raw.get("style", "plain"))
                require(
                    row["style"] in ("plain", "walk", "run", "merge"),
                    "Unknown stat style",
                )
            build(row, raw.get("seconds", 6 if kind in ("talk", "paper") else 3.5))
            if kind == "place":
                require(
                    row["n"] >= row["move"] + (FPS if row["asset"] else 5),
                    "Leave time to arrive",
                )
                row["seat"] = row["move"] + 8
            if "cover" in row:
                require(row["n"] >= 3 * FPS, "Cover needs a three second scene")
            for key in ("asset", "pair"):
                file = row.get(key)
                if file and file.suffix.lower() in MOVIES:
                    length = (
                        row["n"]
                        - row.get("move", 0)
                        - (2 * FPS if "cover" in row else 0)
                    )
                    check_clip(file, row["start"], length)
        except (
            ValueError,
            SyntaxError,
            EOFError,
            OSError,
            wave.Error,
            sp.CalledProcessError,
        ) as exc:
            raise ValueError(f"{cut}, scene {i}: {exc}") from exc
    require(seen == set(places), "Remove unused entries from places")
    other = number(doc.get("other_km", 0))
    if routes or other:
        unit = number(doc.get("round_km", 1), 1)
        require(type(unit) is int, "round_km must be a whole number")
        total = round((elapsed + other) / unit) * unit
        require(
            total or elapsed + other < 0.5, "round_km is too large for this itinerary"
        )
        build(
            dict(
                kind="globe",
                main=f"{total:,} km",
                label=year,
                detail="Estimated travel",
                routes=routes,
                total=round(elapsed + other),
                extra=round(elapsed + other) - round(elapsed),
                cue=f"About {total:,} km travelled",
            ),
            number(doc.get("finale", 6.5), 5 if other else 3, 120),
        )
    build(dict(kind="end", main=year, detail=name), bookend)
    limit = number(doc.get("limit", 150 if cut == "public" else 600), 1, 3600)
    require(
        clock <= limit * FPS,
        f"{cut} is {clock / FPS:.2f} s. Trim scenes to meet the {limit:g} s limit",
    )
    if "score" in doc:
        try:
            score = media(doc["score"], True)
            samples, rate = inspected[score, True]
            require(samples * FPS >= clock * rate, "Score shorter than the film")
            rows[0]["score"] = score
        except (ValueError, OSError) as exc:
            raise ValueError(f"{cut}, score: {exc}") from exc
    require(set(approved) == set(used), "Remove unused entries from approved")
    return rows
