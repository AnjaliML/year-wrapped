"""Compile a year in review locally. All writes go to a new destination."""

import argparse
import json
from pathlib import Path
from subprocess import CalledProcessError
import wave
from . import bundle
from .plan import digest, local


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    tools = cli.add_subparsers(dest="task", required=True)
    for name, help_text in [
        ("init", "Copy the fictional starter into a new directory"),
        ("digest", "Print hashes of explicitly named local media"),
        ("check", "Validate inputs and show the edit clock without rendering"),
        ("render", "Build local review files in a new directory"),
    ]:
        cmd = tools.add_parser(name, help=help_text)
        cmd.add_argument("folder", type=Path)
        if name == "digest":
            cmd.add_argument("assets", nargs="+")
        if name == "render":
            cmd.add_argument("output", type=Path)
        if name in ("check", "render"):
            cmd.add_argument(
                "--cut", choices=["public", "family", "both"], default="public"
            )
    args = cli.parse_args()
    try:
        if args.task == "init":
            bundle.init(args.folder)
        elif args.task == "digest":
            root = args.folder.resolve(strict=True)
            print(
                json.dumps({k: digest(local(root, k)) for k in args.assets}, indent=2)
            )
        elif args.task == "check":
            for cut in bundle.editions(args.cut):
                rows = bundle.preflight(args.folder, cut)
                print(f"{cut} · {len(rows)} scenes · {rows[-1]['end'] / 30:.2f} s")
                for r in rows:
                    leg = f" +{r['increment']} km" if "increment" in r else ""
                    print(f"{r['frame'] / 30:7.2f}  {r['kind']:7}  {r['main']}{leg}")
                    print(f"         Caption  {r['cue']}")
        else:
            bundle.render(args.folder, args.output, args.cut)
            for cut in bundle.editions(args.cut):
                print(args.output / cut / "review.html")
    except (
        ValueError,
        OSError,
        EOFError,
        wave.Error,
        CalledProcessError,
        RuntimeError,
    ) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
