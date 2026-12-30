"""Make two independent fictional manifests with the exact local demo checksums."""

import json
import shutil
from pathlib import Path

from .plan import digest

DEMO = Path(__file__).resolve().parents[1] / "demo"
CITIES = {
    "Lisbon": (38.72, -9.14),
    "Porto": (41.15, -8.61),
    "Bergen": (60.39, 5.32),
    "Kyoto": (35.01, 135.77),
    "Vancouver": (49.28, -123.12),
}


def example(family):
    scenes = [
        dict(kind="place", main="Lisbon", label="JAN", detail="Portugal", seconds=2.6),
        dict(
            kind="place",
            main="Porto",
            label="MAR",
            mode="rail",
            km=336,
            via=[[40.21, -8.43]],
            seconds=3.6,
        ),
        dict(
            kind="talk",
            main="Drawing a coastline from memory",
            label="MAR · PORTO",
            detail="Fictional workshop",
            seconds=3.4,
        ),
        dict(kind="place", main="Lisbon", mode="car", km=315, seconds=1.9),
        dict(
            kind="stat",
            main="312 km",
            detail="Walking",
            label="ON FOOT",
            style="walk",
            seconds=2.4,
        ),
        dict(
            kind="place",
            main="Bergen",
            label="JUN",
            mode="air",
            km="arc",
            seconds=3.6,
            travel=1.4,
        ),
        dict(
            kind="paper",
            label="JUL · FICTIONAL PUBLICATION",
            main="The changing colours of the harbour",
            detail="A. Vale & M. Reed, Example Journal, 4(2), 12–18 (2026)",
            asset="bergen.jpg",
            seconds=4.8,
        ),
        dict(
            kind="place",
            main="Kyoto",
            label="SEP",
            mode="air",
            km="arc",
            seconds=4,
            travel=1.5,
        ),
        dict(
            kind="stat",
            main="48",
            detail="Pull requests",
            style="merge",
            label="CODE",
            seconds=2.4,
        ),
        dict(
            kind="place",
            main="Vancouver",
            label="DEC",
            mode="air",
            km="arc",
            seconds=4,
            travel=1.5,
        ),
        dict(
            kind="place",
            main="Lisbon",
            label="DEC",
            detail="Home",
            mode="air",
            km="arc",
            seconds=2.6,
            travel=1.7,
        ),
    ]
    if family:
        scenes.insert(
            2,
            dict(
                kind="photo",
                main="An afternoon by the river",
                detail="Family sketchbook",
                asset="porto.jpg",
                seconds=3.2,
            ),
        )
        scenes.insert(
            -1,
            dict(
                kind="stat",
                main="84 km",
                detail="Running",
                label="ON FOOT",
                style="run",
                seconds=2.7,
            ),
        )
    return scenes


def create(root):
    places = {}
    hashes = {}
    for city, (lat, lon) in CITIES.items():
        card = city.lower() + ".jpg"
        places[city] = dict(lat=lat, lon=lon, card=card, birds=True)
        shutil.copyfile(DEMO / card, root / card)
        hashes[card] = digest(root / card)
    for cut in ("public", "family"):
        family = cut == "family"
        plan = dict(
            edition=cut,
            year="2026",
            name="Alex & Jamie" if family else "Alex Vale",
            limit=360 if family else 150,
            other_km=85,
            round_km=100,
            finale=6.5,
            places=places,
            scenes=example(family),
            approved=hashes,
        )
        (root / (cut + ".json")).write_text(
            json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
    (root / "sources.csv").write_text(
        "date,journey,origin,destination,mode,km,basis,source,asset,permission,decision\n",
        encoding="utf8",
    )
