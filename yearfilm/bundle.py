"""Produce self-contained, separate local review directories from explicit inputs."""

from contextlib import contextmanager
import html
import json
import os
from pathlib import Path
import subprocess as sp
import tempfile

from PIL import Image
import wrap
from .plan import load, require
from .scenes import scene, check_layout

from .starter import create


@contextmanager
def new_folder(output):
    """Reserve an unused root, so even a failed run never replaces a previous cut."""
    output = Path(output).absolute()
    checkout = Path(__file__).resolve().parents[1]
    require(
        not output.resolve().is_relative_to(checkout),
        "Choose a destination outside the yearfilm checkout",
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.mkdir(mode=0o700)
    original = output.stat()
    finished = False
    try:
        with tempfile.TemporaryDirectory(dir=output.parent) as temporary:
            work = Path(temporary)
            result = work / "result"
            result.mkdir(mode=0o700)
            yield result
            # All checks on all requested cuts pass before any export appears.
            for src in sorted(result.iterdir()):
                if src.is_dir():
                    dest = output / src.name
                    dest.mkdir(mode=0o700)
                    for file in src.iterdir():
                        wrap.publish(file, dest / file.name)
                else:
                    wrap.publish(src, output / src.name)
        finished = True
    finally:
        if not finished:
            try:
                if os.path.samestat(output.lstat(), original):
                    output.rmdir()
            except OSError:
                pass


def init(output):
    with new_folder(output) as root:
        create(root)


def verify(movie, n, sound=False):
    streams = json.loads(
        sp.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(movie)]
        )
    )["streams"]
    require(len(streams) == 1 + int(sound), "Unexpected tracks")
    video = streams[0]
    require(
        (
            video["codec_name"],
            video["width"],
            video["height"],
            video["r_frame_rate"],
            video["pix_fmt"],
            int(video["nb_frames"]),
        )
        == ("h264", 720, 1280, "30/1", "yuv420p", n),
        "Picture does not match the timeline",
    )
    if sound:
        audio = streams[1]
        require(
            audio["codec_name"] == "aac"
            and abs(float(audio["duration"]) - n / wrap.FPS) < 0.05,
            "Sound and picture differ",
        )
    sp.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-threads",
            "1",
            "-i",
            str(movie),
            "-f",
            "null",
            "-",
        ],
        check=True,
    )


def mix(silent, out, rows):
    """Start each local PCM cue on its leg. Source camera sound never enters this mix."""
    length = rows[-1]["end"]
    channels = []
    if "score" in rows[0]:
        channels.append((rows[0]["score"], 0, length, 1))
    channels.extend(
        (r["sound"], r["frame"], r["move"], 0.24) for r in rows if "sound" in r
    )
    if not channels:
        silent.rename(out)
        return
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-n", "-i", str(silent)]
    filters = []
    for k, (file, offset, span, volume) in enumerate(channels, 1):
        cmd += ["-protocol_whitelist", "file", "-f", "wav", "-i", str(file)]
        filters.append(
            f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=end_sample={span * 1600},"
            f"asetpts=N/SR/TB,volume={volume},adelay=delays={offset * 1600}S:all=1[c{k}]"
        )
    fade = max(0, length / 30 - 1.6)
    labels = "".join(f"[c{i}]" for i in range(1, len(channels) + 1))
    filters.append(
        labels
        + f"amix=inputs={len(channels)}:normalize=0,apad,atrim=end_sample={length * 1600},"
        f"alimiter=limit=0.8:level=0:latency=1,afade=t=out:st={fade}:d=1.6,asetpts=N/SR/TB[a]"
    )
    cmd += [
        "-filter_complex_threads",
        "1",
        "-filter_complex",
        ";".join(filters),
        "-map",
        "0:v:0",
        "-map",
        "[a]",
        "-map_metadata",
        "-1",
        "-map_chapters",
        "-1",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        str(out),
    ]
    sp.run(cmd, check=True)
    verify(out, length, True)


def selection(terms):
    """A balanced tree keeps the FFmpeg evaluator stack shallow on long reels."""
    if len(terms) == 1:
        return terms[0]
    split = len(terms) // 2
    return "(" + selection(terms[:split]) + "+" + selection(terms[split:]) + ")"


def reel(silent, out, rows):
    """Extract just the illustrated holds. Exclude the meter and any adjacent material."""
    spans = [
        (r["frame"] + r["seat"], r["end"]) for r in rows if r.get("seat") and r["asset"]
    ]
    if not spans:
        return
    select = selection([f"between(n,{a},{b - 1})" for a, b in spans])
    sp.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-n",
            "-threads",
            "1",
            "-i",
            str(silent),
            "-map",
            "0:v:0",
            "-an",
            "-vf",
            f"select='{select}',settb=1/30,setpts=N,drawbox=y=1180:h=100:color=0x102635:t=fill",
            "-r",
            "30",
            "-c:v",
            "libx264",
            "-threads",
            "2",
            "-crf",
            "17",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            "-map_metadata",
            "-1",
            "-movflags",
            "+faststart",
            str(out),
        ],
        check=True,
    )
    verify(out, sum(b - a for a, b in spans))


def filename(cut, name):
    """Keep the family label when an export leaves its directory."""
    return "family-" + name if cut == "family" else name


def review(root, rows, cut):
    """Keep file names, local paths and unused media out of the player."""
    entries = []
    for r in rows:
        entry = {
            k: r[k] for k in ("kind", "frame", "end", "main", "label", "detail", "cue")
        }
        if r.get("move"):
            entry.update(
                basis=r["basis"],
                origin=r["origin"],
                mode=r["mode"],
                km=r["increment"],
                total_km=r["total"],
            )
        if r["kind"] == "globe":
            entry.update(other_km=r["extra"], total_km=r["total"])
        entries.append(entry)
    (root / filename(cut, "timeline.json")).write_text(
        json.dumps(entries, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    links = [
        "film.mp4",
        "film.vtt",
        "proof.jpg",
        "timeline.json",
        "silent.mp4",
        "postcards.mp4",
    ]
    page = (Path(__file__).with_name("player.html")).read_text(encoding="utf8")
    links = [filename(cut, name) for name in links]
    page = page.replace("@FILM@", filename(cut, "film.mp4"))
    page = page.replace("@CUT@", cut.capitalize()).replace(
        "@LINKS@",
        " ".join(f'<a href="{f}">{f}</a>' for f in links if (root / f).exists()),
    )
    buttons = []
    for e in entries:
        detail = e["detail"]
        if "km" in e:
            detail = (
                f"{e['origin']} → {e['main']} · +{e['km']:,} km · {e['total_km']:,} km total. "
                + detail
            )
        title = " · ".join(filter(None, [e["label"], e["main"]]))
        buttons.append(
            f'<button data-at="{e["frame"]}"><time>{wrap.stamp(e["frame"])[3:8]}</time>'
            f"<span>{html.escape(title)}<small>{html.escape(detail)}</small>"
            f'<small class="caption"><b>CC</b> {html.escape(e["cue"])}</small></span></button>'
        )
    (root / "review.html").write_text(
        page.replace("@SCENES@", "\n".join(buttons)), encoding="utf8"
    )


def export(root, rows, cut):
    root.mkdir(mode=0o700)
    sheet = Image.new("RGB", (5 * 144, 256 * ((len(rows) + 4) // 5)), wrap.PAPER)

    def draw(row, last, number):
        at = round(0.75 * (row["n"] - 1))
        for i, frame in enumerate(scene(row, last, number)):
            if i == at:
                j = row["index"]
                sheet.paste(
                    frame.resize((144, 256), Image.Resampling.LANCZOS),
                    (144 * (j % 5), 256 * (j // 5)),
                )
            yield frame

    for j, row in enumerate(rows):
        row["index"] = j
    silent = root / filename(cut, "silent.mp4")
    wrap.render_rows(rows, silent, draw)
    silent.with_suffix(".vtt").rename(root / filename(cut, "film.vtt"))
    sheet.save(root / filename(cut, "proof.jpg"), quality=92)
    reel(silent, root / filename(cut, "postcards.mp4"), rows)
    mix(silent, root / filename(cut, "film.mp4"), rows)
    review(root, rows, cut)


def editions(cut):
    return ("public", "family") if cut == "both" else (cut,)


def preflight(project, cut, snapshot=None):
    rows = load(project, cut, snapshot)
    check_layout(rows, cut)
    return rows


def render(project, dest, cut):
    with new_folder(dest) as result, tempfile.TemporaryDirectory() as tmp:
        plans = {}
        for edition in editions(cut):
            snapshot = Path(tmp) / edition
            snapshot.mkdir(mode=0o700)
            plans[edition] = preflight(project, edition, snapshot)
        for edition, rows in plans.items():
            export(result / edition, rows, edition)
