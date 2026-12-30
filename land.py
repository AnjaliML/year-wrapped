"""Build the offline land mask from Natural Earth's 1:50m GeoJSON."""

import json
import sys
from pathlib import Path
from PIL import Image, ImageDraw

if __name__ == "__main__":
    mask = Image.new("1", (11520, 5760))
    draw = ImageDraw.Draw(mask)
    for feature in json.loads(Path(sys.argv[1]).read_bytes())["features"]:
        geom = feature["geometry"]
        polys = geom["coordinates"]
        for poly in [polys] if geom["type"] == "Polygon" else polys:
            for i, ring in enumerate(poly):
                draw.polygon(
                    [((x + 180) * 32, (90 - y) * 32) for x, y in ring], fill=int(i == 0)
                )
    mask.save(Path(__file__).parent / "resources" / "earth.png")
