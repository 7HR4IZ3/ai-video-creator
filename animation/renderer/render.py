"""Render a scene to MP4 (frames piped straight into FFmpeg) and export review stills.

python -m renderer.render --out out/spike.mp4 --stills out/stills --at 0.6 1.0 2.2 4.9
"""

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

import cairo

from . import scenes, sfx

ROOT = Path(__file__).resolve().parent.parent
FFMPEG = os.environ.get("FFMPEG_BIN", "ffmpeg")


def load_style():
    return json.loads((ROOT / "style" / "bible.json").read_text())


def frame(style, scene, t):
    c = style["canvas"]
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, c["width"], c["height"])
    ctx = cairo.Context(surface)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    scene(ctx, style, t)
    surface.flush()
    return surface


def render(out, duration, stills_dir=None, still_times=()):
    style = load_style()
    c = style["canvas"]
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)

    if stills_dir:
        Path(stills_dir).mkdir(parents=True, exist_ok=True)
        for t in still_times:
            frame(style, scenes.spike_scene, t).write_to_png(str(Path(stills_dir) / f"t{t:05.2f}.png"))

    with tempfile.TemporaryDirectory() as tmp:
        audio = Path(tmp) / "sfx.wav"
        sfx.mix(scenes.SFX_CUES, duration, audio)
        cmd = [FFMPEG, "-y", "-loglevel", "error",
               "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{c['width']}x{c['height']}", "-r", str(c["fps"]), "-i", "-",
               "-i", str(audio),
               "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(out)]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for i in range(int(duration * c["fps"])):
            proc.stdin.write(bytes(frame(style, scenes.spike_scene, i / c["fps"]).get_data()))
        proc.stdin.close()
        if proc.wait() != 0:
            raise SystemExit("ffmpeg failed")
    print(out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(ROOT / "out" / "spike.mp4"))
    parser.add_argument("--duration", type=float, default=5.0)
    parser.add_argument("--stills")
    parser.add_argument("--at", type=float, nargs="*", default=[0.6, 1.0, 2.2, 4.9])
    args = parser.parse_args()
    render(args.out, args.duration, args.stills, args.at)


if __name__ == "__main__":
    main()
