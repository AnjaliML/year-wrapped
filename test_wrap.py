import csv
import errno
import subprocess
from unittest.mock import patch
from wrap import video, publish
from PIL import Image
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from wrap import FIELDS, read, render, stamp, wrap_lon, scene


class Film(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "film.csv"
        self.dest = self.root / "test.mp4"

    def write(self, *rows):
        with self.source.open("w", newline="") as src:
            writer = csv.writer(src)
            writer.writerow(FIELDS)
            writer.writerows(rows)

    def test_demo(self):
        rows = list(read(Path(__file__).parent / "demo/2026.csv"))
        self.assertEqual(sum(r["n"] for r in rows), 915)
        self.assertEqual(wrap_lon(-123 - 136), 101)
        self.assertEqual(stamp(1800), "00:01:00.000")
        for row in rows:
            self.assertEqual(next(scene(row, None, 0)).size, (720, 1280))

    def test_validation(self):
        for bad in [
            "place,2,,Oslo,,,91,1,",
            "photo,2,,X,,../film.csv,,,",
            "other,1,,X,,,,,",
            "clip,1,,X,,film.csv,,,",
            "end,0,,year,,,,,",
        ]:
            self.write(bad.split(","))
            with self.assertRaises((ValueError, FileNotFoundError)):
                list(read(self.source))

    def test_outside(self):
        outside = self.root / "x.jpg"
        Image.new("RGB", (3, 3)).save(outside)
        sub = self.root / "inside"
        sub.mkdir()
        self.source = sub / "film.csv"
        (sub / "alias.jpg").symlink_to(outside)
        for asset in ("../x.jpg", "alias.jpg"):
            self.write(["photo", "1", "", "X", "", asset, "", "", ""])
            with self.assertRaisesRegex(ValueError, "within the CSV"):
                list(read(self.source))

    def test_anamorphic(self):
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-nostdin",
                "-f",
                "lavfi",
                "-i",
                "color=white:s=360x270:r=30",
                "-vf",
                "setsar=4/3",
                "-frames:v",
                "3",
                "-c:v",
                "libx264",
                str(self.dest),
            ],
            check=True,
        )
        (im,) = video({"asset": self.dest, "start": "0", "n": 1})
        self.assertAlmostEqual(
            sum(im.getpixel((360, y))[0] > 180 for y in range(920)), 405, delta=1
        )

    @patch("wrap.os.link", side_effect=OSError(errno.ENOTSUP, "no links"))
    def test_portable(self, link):
        self.write(["title", ".1", "", "2026", "", "", "", "", ""])
        with patch("wrap.os.replace", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                publish(self.source, self.dest)
        self.assertFalse(self.dest.exists())
        render(self.source, self.dest)
        with self.assertRaises(FileExistsError):
            publish(self.source, self.dest)
        self.assertTrue(self.dest.with_suffix(".vtt").is_file())

    @patch("wrap.os.link", side_effect=OSError(errno.ENOTSUP, "no links"))
    def test_collision(self, link):
        self.write(["title", ".1", "", "2026", "", "", "", "", ""])

        def publish_and_race(src, dst):
            if dst.suffix == ".vtt":
                dst.write_text("other edit")
            return publish(src, dst)

        with patch("wrap.publish", side_effect=publish_and_race):
            with self.assertRaises(FileExistsError):
                render(self.source, self.dest)
        self.assertFalse(self.dest.exists())
        self.assertEqual(self.dest.with_suffix(".vtt").read_text(), "other edit")

    def test_video(self):
        self.write(["title", ".3", "", "2026", "A & B", "", "", "", ""])
        render(self.source, self.dest)
        self.assertIn("A &amp; B", self.dest.with_suffix(".vtt").read_text())
        with self.assertRaises(FileExistsError):
            render(self.source, self.dest)
        self.write(["clip", ".2", "", "A", "", "test.mp4", "", "", "0"])
        render(self.source, self.root / "cut.mp4")
        self.write(["clip", "1", "", "A", "", "test.mp4", "", "", "0"])
        with self.assertRaises(ValueError):
            render(self.source, self.root / "short.mp4")
        self.assertFalse((self.root / "short.mp4").exists())
