import hashlib
import json
from pathlib import Path
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import wave

from PIL import Image
from yearfilm import bundle, plan, scenes
import wrap


class Story(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.root = self.home / "inputs"
        self.root.mkdir()
        self.out = self.home / "edits"
        self.doc = dict(
            edition="public",
            year="2041",
            name="Example",
            places={"A": {"lat": 10, "lon": 179}, "B": {"lat": 10, "lon": -179}},
            scenes=[
                dict(kind="place", main="A", seconds=0.8),
                dict(kind="place", main="B", mode="air", km="arc", seconds=2, travel=1),
            ],
        )

    def save(self, doc=None):
        data = self.doc if doc is None else doc
        (self.root / (data["edition"] + ".json")).write_text(
            json.dumps(data), encoding="utf8"
        )

    def approve(self, file):
        self.doc.setdefault("approved", {})[file.name] = plan.digest(file)
        return file.name

    def load(self):
        self.save()
        return plan.load(self.root, "public")

    def still(self):
        f = self.root / "art.jpg"
        Image.new("RGB", (250, 220), "#57a6b3").save(f)
        return self.approve(f)

    def wav(self, name, seconds):
        f = self.root / name
        with wave.open(str(f), "wb") as w:
            w.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
            w.writeframes(bytes(32000 * seconds))
        return self.approve(f)

    def clip(self):
        f = self.root / "clip.mp4"
        sp.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=size=90x80:rate=30:duration=2",
                "-c:v",
                "libx264",
                "-threads",
                "1",
                "-pix_fmt",
                "yuv420p",
                str(f),
            ],
            check=True,
        )
        return self.approve(f)

    def test_starter(self):
        demo = self.home / "demo"
        bundle.init(demo)
        first = plan.load(demo, "public")
        second = plan.load(demo, "family")
        self.assertLess(first[-1]["end"], second[-1]["end"])
        self.assertEqual(sum(bool(r.get("first")) for r in first), 5)
        self.assertTrue((demo / "sources.csv").is_file())
        self.assertEqual(first[-2]["extra"], 85)
        with self.assertRaises(FileExistsError):
            bundle.init(demo)

    def test_arc_and_return(self):
        self.doc["scenes"].extend(
            [
                dict(kind="stat", main="42", detail="Walking"),
                dict(kind="place", main="A", km=4.4, mode="rail", via=[[11, -180]]),
            ]
        )
        self.doc["places"]["A"]["card"] = self.still()
        self.doc["scenes"][0]["seconds"] = 1.2
        self.doc["other_km"] = 34.3
        rows = self.load()
        self.assertAlmostEqual(rows[2]["measured"], 219, delta=1)
        self.assertEqual(rows[4]["origin"], "B")
        self.assertFalse(rows[4]["first"])
        self.assertIsNone(rows[4]["asset"])
        self.assertEqual(rows[-2]["total"], round(rows[2]["measured"] + 4.4 + 34.3))
        self.assertEqual(
            rows[-2]["total"],
            sum(r.get("increment", 0) for r in rows) + rows[-2]["extra"],
        )
        self.assertLess(scenes.geography(rows[2])[1].length, 540)
        self.assertEqual(rows[2]["basis"], "great circle")
        self.assertEqual(rows[4]["basis"], "supplied")

    def test_rejects_bad_plans(self):
        for change in [
            {"km": None},
            {"km": float("nan")},
            {"km": -1},
            {"km": True},
            {"mode": "guess"},
            {"travel": 2},
            {"secons": 1},
            {"via": [[10, 181]]},
            {"via": [[0]]},
            {"main": "A"},
            {"cue": "this is too fast " * 10},
        ]:
            with self.subTest(change=change):
                old = self.doc["scenes"][1]
                self.doc["scenes"][1] = {**old, **change}
                with self.assertRaises(ValueError):
                    self.load()
                self.doc["scenes"][1] = old
        self.doc["limit"] = 3
        with self.assertRaisesRegex(ValueError, "limit"):
            self.load()

    def test_allowlist(self):
        f = self.still()
        self.doc["places"]["B"]["card"] = f
        self.load()
        (self.root / f).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "changed"):
            self.load()
        self.doc["approved"].clear()
        with self.assertRaisesRegex(ValueError, "Unapproved"):
            self.load()
        self.still()
        self.doc["places"]["B"].pop("card")
        with self.assertRaisesRegex(ValueError, "unused"):
            self.load()

    def test_read_only_one_edition(self):
        self.save()
        (self.root / "family.json").write_text("never open this")
        self.assertTrue(plan.load(self.root, "public"))
        self.doc["edition"] = "family"
        (self.root / "public.json").write_text(json.dumps(self.doc))
        with self.assertRaisesRegex(ValueError, "edition"):
            plan.load(self.root, "public")
        (self.root / "public.json").write_text(
            '{"edition":"family","edition":"public"}'
        )
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            plan.load(self.root, "public")

    def test_escapes(self):
        source = self.home / "outside.jpg"
        Image.new("RGB", (60, 80)).save(source)
        for item in ("../outside.jpg", str(source), "https://example.invalid/file.mov"):
            self.doc["approved"] = {item: plan.digest(source)}
            self.doc["places"]["B"]["card"] = item
            with self.assertRaises(ValueError):
                self.load()
        try:
            (self.root / "alias.jpg").symlink_to(source)
        except OSError:
            self.skipTest("symlinks unsupported")
        with self.assertRaisesRegex(ValueError, "outside"):
            plan.local(self.root.resolve(), "alias.jpg")
        self.assertTrue(plan.local(self.root.resolve(), self.still()).is_file())

    def test_card_movie_and_pair(self):
        clip = self.clip()
        self.doc["scenes"][1]["sound"] = self.wav("cue.wav", 1)
        self.doc["places"]["B"]["card"] = clip
        self.doc["scenes"] += [
            dict(kind="clip", main="Topic", asset=clip, seconds=0.6, start=0.4),
            dict(
                kind="paper",
                main="Sample title",
                detail="Full reference",
                cover=self.still(),
                asset=clip,
                pair=clip,
                seconds=3,
            ),
            dict(kind="photo", main="A & B", asset="art.jpg", seconds=0.7),
        ]
        self.doc["score"] = self.wav("score.wav", 24)
        self.save()
        bundle.render(self.root, self.out, "public")
        dest = self.out / "public"
        self.assertEqual(
            {p.name for p in dest.iterdir()},
            {
                "film.mp4",
                "silent.mp4",
                "film.vtt",
                "postcards.mp4",
                "review.html",
                "proof.jpg",
                "timeline.json",
            },
        )
        self.assertFalse((self.out / "family").exists())
        for filename in ["film.vtt", "review.html", "timeline.json"]:
            out = (dest / filename).read_text(encoding="utf8")
            self.assertNotIn("clip.mp4", out)
            self.assertNotIn(str(self.root), out)
            if filename != "timeline.json":
                self.assertIn("A &amp; B", out)
        times = json.loads((dest / "timeline.json").read_text())
        self.assertEqual(times[-1]["end"], self.load()[-1]["end"])
        self.assertIn("great circle", str(times))
        with self.assertRaises(FileExistsError):
            bundle.render(self.root, self.out, "public")
        self.doc["scenes"][2]["start"] = 1.9
        with self.assertRaisesRegex(ValueError, "too short"):
            self.load()

    def test_snapshot_and_unchanged_other_cut(self):
        card = self.still()
        self.doc["places"]["B"]["card"] = card
        self.save()
        tmp = self.home / "clean"
        tmp.mkdir()
        digest = hashlib.sha256((self.root / card).read_bytes()).hexdigest()
        rows = plan.load(self.root, "public", tmp)
        (self.root / card).unlink()
        self.assertEqual(plan.digest(rows[2]["asset"]), digest)
        self.assertEqual(next(scenes.scene(rows[2], None, 1)).size, (720, 1280))

    def test_reject_short_score(self):
        self.doc["score"] = self.wav("short.wav", 1)
        self.save()
        with self.assertRaisesRegex(ValueError, "shorter"):
            bundle.render(self.root, self.out, "public")
        self.assertFalse(self.out.exists())

    def test_player_escapes(self):
        self.doc["scenes"][0].update(
            main="A", label="</button><script>no()</script>", cue="<a>  &  b"
        )
        rows = self.load()
        bundle.review(self.root, rows, "public")
        self.assertIn("&lt;a&gt; &amp; b", (self.root / "review.html").read_text())
        self.assertEqual(
            json.loads((self.root / "timeline.json").read_text())[1]["cue"], "<a> & b"
        )
        self.assertIn(
            "&lt;script&gt;no()&lt;/script&gt;", (self.root / "review.html").read_text()
        )

    def test_zero_length(self):
        self.doc["places"]["B"] = self.doc["places"]["A"]
        self.doc["scenes"][1].update(mode="link", km=0)
        row = self.load()[2]
        self.assertEqual(len(list(scenes.scene(row, None, 1))), row["n"])

    def test_no_early_publication(self):
        self.save()
        with self.assertRaises(FileNotFoundError):
            bundle.render(self.root, self.out, "both")
        self.assertFalse(self.out.exists())
        self.assertFalse(list(self.home.glob("tmp*")))

    def test_short_generator(self):
        with self.assertRaisesRegex(ValueError, "length"):
            wrap.render_rows(
                [{"kind": "title", "n": 2}],
                self.root / "bad.mp4",
                lambda *args: iter([]),
            )
        self.assertFalse((self.root / "bad.mp4").exists())

    def test_long_reel(self):
        # Real FFmpeg rejects a flat 101-term sum. Check selected frames as well
        # as the parser, including the maximum number of input scenes.
        count = 500
        terms = [f"between(n,{2 * i},{2 * i})" for i in range(count)]
        frame_data = sp.check_output(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                f"testsrc2=size=16x16:rate=30:duration={2 * count / 30}",
                "-vf",
                f"select='{bundle.selection(terms)}'",
                "-fps_mode",
                "passthrough",
                "-threads",
                "1",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "gray",
                "-",
            ]
        )
        self.assertEqual(len(frame_data), count * 16 * 16)

    def test_publication_fit_before_either_encode(self):
        self.save()
        self.save(
            dict(
                edition="family",
                year="2041",
                name="Example",
                scenes=[
                    dict(
                        kind="paper",
                        main="Fictional",
                        detail="A long list of fictional authors " * 20,
                    )
                ],
            )
        )
        with self.assertRaisesRegex(ValueError, "Text needs"):
            bundle.preflight(self.root, "family")
        with patch.object(bundle, "export") as encoder:
            with self.assertRaisesRegex(ValueError, "Text needs"):
                bundle.render(self.root, self.out, "both")
            encoder.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_clip_seek_and_rate(self):
        self.doc.pop("places")
        f = self.root / "rate.mp4"
        sp.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=blue:s=32x32:r=24:d=2",
                "-c:v",
                "libx264",
                "-threads",
                "1",
                str(f),
            ],
            check=True,
        )
        self.doc["scenes"] = [
            dict(
                kind="clip",
                main="Clip",
                asset=self.approve(f),
                seconds=47 / 30,
                start=0.42,
            )
        ]
        self.save()
        # Seek behaviour can differ across FFmpeg releases. Preflight and
        # actual 30 fps decode must agree on whether 47 frames are present.
        try:
            visible = len(list(wrap.video(dict(asset=f, n=47, start=0.42))))
        except ValueError:
            visible = 0
        if visible:
            self.assertEqual(bundle.preflight(self.root, "public")[1]["n"], visible)
        else:
            with self.assertRaisesRegex(ValueError, "too short"):
                bundle.preflight(self.root, "public")

    def test_long_title_card_and_photo(self):
        self.doc["name"] = "Alexandra Montgomery & Benjamin Carter"
        self.save()
        rows = bundle.preflight(self.root, "public")
        self.assertGreater(rows[0]["n"], 68)
        self.assertEqual(rows[-1]["n"], rows[0]["n"])
        self.doc.pop("places")
        self.doc["scenes"] = [
            dict(kind="photo", main="W" * 34, cue="Photo", asset=self.still())
        ]
        self.save()
        with self.assertRaisesRegex(ValueError, "long word"):
            bundle.preflight(self.root, "public")

    def test_invalid_png(self):
        self.doc.pop("places")
        f = self.root / "still.png"
        Image.new("RGB", (60, 90)).save(f)
        data = bytearray(f.read_bytes())
        data[data.index(b"IDAT") + 5] ^= 1
        f.write_bytes(data)
        self.doc["scenes"] = [dict(kind="photo", main="Picture", asset=self.approve(f))]
        self.save()
        with self.assertRaisesRegex(ValueError, "scene 1"):
            bundle.preflight(self.root, "public")

    def test_pcm_length(self):
        # 68 + 110 + 68 = 246 video frames. This exact duration rounds
        # down if the frame count is converted to float seconds first.
        self.doc.pop("places")
        self.doc["scenes"] = [dict(kind="stat", main="1", seconds=110 / 30)]
        f = self.root / "score.wav"

        def score(samples):
            with wave.open(str(f), "wb") as w:
                w.setparams((2, 2, 48000, 0, "NONE", "not compressed"))
                w.writeframes(bytes(4 * samples))
            self.doc["score"] = self.approve(f)
            return self.load()

        self.assertEqual(score(246 * 1600)[-1]["end"], 246)
        with self.assertRaisesRegex(ValueError, "shorter"):
            score(246 * 1600 - 1)
        score(246 * 1600 + 1)
        wav = f.read_bytes()
        for broken in (wav[:844], wav[:40] + bytes([255]) * 4 + wav[44:], b""):
            f.write_bytes(broken)
            self.approve(f)
            with self.assertRaisesRegex(ValueError, "public, score: .*WAV"):
                self.load()

    def test_invalid_sound_cue(self):
        cue = self.root / self.wav("cue.wav", 1)
        cue.write_bytes(cue.read_bytes()[:-2])
        self.doc["scenes"][1]["sound"] = self.approve(cue)
        with self.assertRaisesRegex(ValueError, "scene 2: .*WAV"):
            self.load()

    def test_check_jpeg_before_either_encode(self):
        self.save()
        f = self.root / "montage.jpg"
        Image.new("RGB", (800, 600), "blue").save(f)

        def family():
            self.save(
                dict(
                    edition="family",
                    year="2041",
                    name="Demo",
                    scenes=[dict(kind="photo", main="Picture", asset=f.name)],
                    approved={f.name: plan.digest(f)},
                )
            )

        family()
        with patch.object(Image, "MAX_IMAGE_PIXELS", 40000):
            with self.assertRaisesRegex(ValueError, "family, scene 1: .*too large"):
                bundle.preflight(self.root, "family")
        f.write_bytes(f.read_bytes()[:1000])
        family()
        with patch.object(bundle, "export") as encoder:
            with self.assertRaisesRegex(ValueError, "family, scene 1: .*still"):
                bundle.render(self.root, self.out, "both")
            encoder.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_globe_dependency(self):
        self.save()
        with (
            patch.dict(sys.modules, {"numpy": None}),
            patch.object(bundle, "export") as encoder,
        ):
            with self.assertRaisesRegex(ValueError, "NumPy"):
                bundle.render(self.root, self.out, "public")
            encoder.assert_not_called()

    def test_cli_editions(self):
        def cli(*args):
            return sp.check_output([sys.executable, "-m", "yearfilm", *args], text=True)

        demo = self.home / "starter"
        cli("init", demo)
        self.assertIn("Lisbon", cli("check", demo, "--cut", "both"))
        for cut, title, tint in (
            ("public", "Gallery", "blue"),
            ("family", "Sketchbook", "green"),
        ):
            picture = self.root / (cut + " example.jpg")
            Image.new("RGB", (120, 180), tint).save(picture)
            approved = json.loads(cli("digest", self.root, picture.name))
            self.assertEqual(approved, {picture.name: plan.digest(picture)})
            doc = dict(
                edition=cut,
                year="2041",
                name=title,
                approved=approved,
                scenes=[
                    dict(
                        kind="photo",
                        main=title,
                        asset=picture.name,
                        seconds=2,
                        cue=title + " transcript",
                    )
                ],
            )
            if cut == "family":
                f = self.root / "voice.wav"
                with wave.open(str(f), "wb") as w:
                    w.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
                    w.writeframes(bytes([0, 2, 0, 254]) * 8000 * 7)
                doc["score"] = f.name
                approved[f.name] = plan.digest(f)
            self.save(doc)
        self.assertNotIn("Sketchbook", cli("check", self.root))
        self.assertIn(
            "Sketchbook transcript", cli("check", self.root, "--cut", "family")
        )
        single = self.home / "single"
        cli("render", self.root, single)
        self.assertFalse((single / "family").exists())
        cli("render", self.root, self.out, "--cut", "both")
        for f in (single / "public").iterdir():
            self.assertEqual(plan.digest(f), plan.digest(self.out / "public" / f.name))
        self.assertFalse((self.out / "public" / "silent.mp4").exists())
        self.assertTrue((self.out / "family" / "family-silent.mp4").exists())
        for cut, expected, other in (
            ("public", "Gallery", "Sketchbook"),
            ("family", "Sketchbook", "Gallery"),
        ):
            prefix = "family-" if cut == "family" else ""
            for item in (prefix + "film.vtt", prefix + "timeline.json", "review.html"):
                doc = (self.out / cut / item).read_text(encoding="utf8")
                self.assertIn(expected + " transcript", doc)
                self.assertNotIn(other, doc)
                self.assertNotIn("example.jpg", doc)
            self.assertIn(f'src="{prefix}film.mp4"', doc)
        self.assertNotEqual(
            plan.digest(self.out / "family" / "family-film.mp4"),
            plan.digest(self.out / "public" / "film.mp4"),
        )

    def test_transparent_stills(self):
        for name in ("hidden.png", "hidden.webp"):
            f = self.root / name
            im = Image.new("RGBA", (4, 3), (255, 0, 0, 0))
            im.putpixel((0, 0), (1, 2, 3, 255))
            im.save(f, lossless=True, exact=True)
            with Image.open(f) as original:
                photo = wrap.still(original)
            self.assertEqual(
                photo.getpixel((2, 1)),
                Image.new("RGB", (1, 1), wrap.PAPER).getpixel((0, 0)),
            )
            self.assertEqual(photo.getpixel((0, 0)), (1, 2, 3))

    def test_unused_place_and_destination(self):
        self.doc["places"]["Extra"] = {"lat": 0, "lon": 0}
        with self.assertRaisesRegex(ValueError, "unused entries from places"):
            self.load()
        with self.assertRaisesRegex(ValueError, "outside"):
            bundle.init(Path(bundle.__file__).parent)
