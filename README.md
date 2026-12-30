# Year Wrapped

Give [PROMPT.md](PROMPT.md) to an LLM that can work with local files, or follow the [film recipe](RECIPE.md) yourself. Start with the fictional year below. The public and family editions have separate plans. Both render locally.

![Illustrated stops, travel and activity from the fictional film](demo/story.jpg)

## Try the full edit

Use Python 3.10 or later, FFmpeg with libx264 and AAC, and ffprobe. Run these commands from the repository root.

```sh
python -m pip install "Pillow>=10.1" numpy
python -m yearfilm init ../sample-year
python -m yearfilm check ../sample-year --cut both
python -m yearfilm render ../sample-year ../sample-edits --cut both
```

Open `../sample-edits/public/review.html` or `../sample-edits/family/review.html`. Choose a stop to replay the journey. The reel shows each postcard once. The full film includes return trips, a distance counter, highlights, a talk, a paper and a closing globe.

Keep your records and media outside this checkout. The [recipe](RECIPE.md) covers travel distances, permissions, local sound, source footage, credits and how to check the result. No account or API key is needed.

## Use the original CSV renderer

`wrap.py` makes a silent portrait film from a [CSV file](demo/2026.csv), one scene per row, in screen order. In the [illustrated demo](demo/2026.mp4), a map follows a fictional journey. Arcs connect successive places on the map.

You need Python 3.10 or later, `ffmpeg` with `libx264`, and `ffprobe`. To install Pillow and render the demo, run

```sh
python -m pip install "Pillow>=10.1"
python wrap.py demo/2026.csv 2026.mp4
```

This writes `2026.mp4` (H.264, 720 × 1280 at 30 fps) and WebVTT captions (`2026.vtt`). If either file exists, the script stops. Git ignores MP4 and VTT files except for `demo/2026.mp4`. Rendering runs offline and uploads nothing.

For your own film, copy the CSV into a folder outside the checkout. Put your photos and clips there or in subfolders. Give each `asset` path relative to the CSV.

Keep the header. Each scene needs a `kind`, a `main` entry and a duration in `seconds` (up to 120). Any scene can have a `label`, such as a date, a credit or a short heading like `ON FOOT`. The other entries depend on the scene.

| kind | main | detail | asset | lat, lon | start |
| --- | --- | --- | --- | --- | --- |
| title, end | year | name | | | |
| place | city | country | optional photo | decimal degrees | |
| photo | title | photo credit | image | | |
| stat | value | unit or activity | | | |
| clip | title | caption | MP4, M4V, MOV | | seconds into the source clip, default 0 |

The map uses [Natural Earth land data at 1:50 million](https://www.naturalearthdata.com/downloads/50m-physical-vectors/50m-land/) (public domain). The first command rebuilds the map from the [GeoJSON file](https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_land.geojson) saved alongside `land.py`. The second redraws and replaces the five demo illustrations. The third runs the tests, which you can run without rebuilding either the map or the illustrations.

```sh
python land.py ne_50m_land.geojson
python demo/make_art.py
python -m unittest
```
