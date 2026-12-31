"""Visual Start / Mid / End clip auditor for alpha-anime-style.
Run right after Phase 1 (360p) to catch any 3-arm / face-morph defects BEFORE spending upscale time/credits!
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

FONT_BLACK = r"C:\Windows\Fonts\BeVietnamPro-Black.ttf"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--tier", choices=["360p", "1080p"], default="360p")
    parser.add_argument("--out", default="", help="Optional output JPEG path")
    args = parser.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    work_dir = Path(cfg["work_dir"])
    clips_dir = work_dir / f"clips_{args.tier}"
    out_jpg = Path(args.out) if args.out else (work_dir / f"clips_audit_{args.tier}.jpg")
    tmp = work_dir / f"_audit_tmp_{args.tier}"
    tmp.mkdir(parents=True, exist_ok=True)
    fnt = ImageFont.truetype(FONT_BLACK, 18)

    scenes = cfg["anime_scenes"]
    tw, th, hdr = 320, 180, 28
    canvas = Image.new("RGB", (tw * 3 + 20, len(scenes) * (th + hdr) + 20), (16, 18, 24))
    d = ImageDraw.Draw(canvas)

    try:
        for i, sc in enumerate(scenes):
            sid = str(sc["id"])
            src = clips_dir / f"scene_{sid}_{args.tier}.mp4"
            y = 10 + i * (th + hdr)
            if not src.exists():
                d.rectangle([10, y, 10 + tw * 3, y + hdr], fill=(160, 48, 48))
                d.text((16, y + 4), f"MISSING: scene_{sid}_{args.tier}.mp4", font=fnt, fill=(255, 255, 255))
                continue
            dur = float(
                subprocess.check_output(
                    ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(src)],
                    text=True,
                ).strip()
            )
            d.rectangle([10, y, 10 + tw * 3, y + hdr], fill=(235, 192, 76))
            d.text((16, y + 4), f"scene_{sid} ({dur:.1f}s | {sc['start_s']:.1f}->{sc['end_s']:.1f}s) — Start / Mid / End", font=fnt, fill=(16, 18, 24))
            for ci, ts in enumerate([min(0.6, dur * 0.2), dur * 0.5, max(0.3, dur - 0.4)]):
                fp = tmp / f"{sid}_{ci}.jpg"
                subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{ts:.2f}", "-i", str(src), "-frames:v", "1", "-q:v", "3", str(fp)], check=True)
                with Image.open(fp) as im:
                    canvas.paste(im.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS), (10 + ci * tw, y + hdr))
        out_jpg.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(out_jpg, quality=90)
        print(f"[AUDIT SAVED] {out_jpg} ({len(scenes)} clips)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
