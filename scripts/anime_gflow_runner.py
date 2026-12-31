"""WAF-safe 2-phase Google Flow runner (omni-1.2-flash, --headed, 360p-first -> 1080p upscale)
with mandatory two-arm anatomy lock and persistent media_id manifest (zero double-spend).
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, r"D:\Workflow AI\book-video-studio")
from backend.config import load_config
from backend.providers.base import ProviderError
from backend.providers.gflow import GFlowProvider

ANATOMY_LOCK_ANIME = (
    " Smooth 2D modern Japanese anime film animation matching the exact start frame, "
    "strict exact two-arm anatomy, keep both hands planted steadily in their exact starting positions, "
    "no extra arms, no extra hands, keep every character's exact face, gender, hair, and outfit strictly consistent, "
    "natural subtle breathing and blinking, gentle cinematic camera motion, strictly no text, no watermark, silent video."
)
ANATOMY_LOCK_LIVE_ACTION = (
    " Natural photorealistic live-action 35mm cinema film motion matching the exact start frame, "
    "real Vietnamese actors with authentic human skin texture and natural subtle expressions, "
    "strict exact two-arm anatomy, keep both hands planted steadily in their exact starting positions, "
    "no extra arms, no extra hands, keep every actor's exact face, age, gender, hair, and clothing strictly consistent, "
    "subtle natural breathing and blinking, gentle realistic handheld or dolly camera motion, strictly no cartoon, no anime, no text, no watermark, silent video."
)


def load_manifest(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"clips": {}}


def save_manifest(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--phase", choices=["i2v", "upscale"], required=True)
    parser.add_argument("--only-scenes", nargs="*", default=None, help="Optional scene IDs to run/redo, e.g. 01a 02b")
    parser.add_argument("--force", action="store_true", help="Force regenerate 360p even if media_id exists (use for fixing bad clip)")
    parser.add_argument("--min-gap", type=float, default=22.0)
    parser.add_argument("--max-gap", type=float, default=32.0)
    parser.add_argument("--headless", action="store_true", help="Disable default headed Chrome mode (not recommended)")
    args = parser.parse_args()

    if not args.headless:
        os.environ["GFLOW_CLI_BROWSER_VISIBILITY"] = "headed"

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    gcfg = cfg["gflow"]
    work_dir = Path(cfg["work_dir"])
    manifest_p = Path(gcfg.get("manifest_path") or (work_dir / "video_manifest.json"))
    manifest = load_manifest(manifest_p)

    studio_cfg = load_config(r"D:\Workflow AI\book-video-studio\config.yaml")
    provider = GFlowProvider(studio_cfg.gflow)

    kf_dir = work_dir / "keyframes"
    dir_360 = work_dir / "clips_360p"
    dir_1080 = work_dir / "clips_1080p"
    dir_360.mkdir(parents=True, exist_ok=True)
    dir_1080.mkdir(parents=True, exist_ok=True)

    scenes = cfg["anime_scenes"]
    if args.only_scenes:
        wanted = set(args.only_scenes)
        scenes = [s for s in scenes if str(s["id"]) in wanted]

    slug = cfg["episode_slug"]
    profile = gcfg["profile"]
    proj_id = gcfg["project_id"]

    if args.phase == "i2v":
        for idx, sc in enumerate(scenes):
            sid = str(sc["id"])
            key = str(sc.get("manifest_key") or f"{slug}_s{sid}")
            out_360 = dir_360 / f"scene_{sid}_360p.mp4"
            rec = manifest["clips"].get(key, {})
            if not args.force and rec.get("media_id") and out_360.exists() and out_360.stat().st_size > 50_000:
                print(f"[SKIP 360p] {key} already done (media_id={rec['media_id']})", flush=True)
                continue

            kf = kf_dir / sc["keyframe"]
            if not kf.exists():
                print(f"[ERROR] Missing keyframe: {kf}", flush=True)
                return 2
            dur_s = int(sc["gen_dur_s"])
            if dur_s > 9:
                print(f"[WARN] {key} gen_dur_s={dur_s}s (>9s increases morph/3-arm risk!)", flush=True)

            style_mode = str(cfg.get("visual_style") or gcfg.get("style") or "anime").lower()
            lock = ANATOMY_LOCK_LIVE_ACTION if style_mode in ("live_action", "real", "photorealistic") else ANATOMY_LOCK_ANIME
            prompt = f"{sc['motion'].strip()}{lock}"
            t0 = time.time()
            print(f"[I2V 360p] {key} (dur={dur_s}s, headed={not args.headless}) starting...", flush=True)
            try:
                vres = provider.generate_video_i2v(
                    prompt, kf, out_360,
                    profile=profile, project_id=proj_id,
                    duration_s=dur_s, model=gcfg.get("model", "omni-1.2-flash"),
                    aspect=gcfg.get("aspect", "16:9"), resolution=gcfg.get("resolution", "360p"),
                )
            except ProviderError as exc:
                print(f"[ABORT] {key} failed: code={exc.code} charged={exc.charged} msg={exc.message}", flush=True)
                rec["last_error"] = f"{exc.code}: {exc.message}"
                if exc.operation_id:
                    rec["media_id"] = exc.operation_id
                manifest["clips"][key] = rec
                save_manifest(manifest_p, manifest)
                return 10 if exc.code == "waf_rejected" else 1

            rec.update({
                "media_id": vres.media_id, "clip_360p": str(vres.path),
                "duration_s": dur_s, "status": "done_360p",
                "i2v_elapsed_s": round(time.time() - t0, 1), "last_error": "",
            })
            # Invalidate old 1080p if forced redo
            if args.force:
                rec.pop("clip_1080p", None)
                old_1080 = dir_1080 / f"scene_{sid}_1080p.mp4"
                if old_1080.exists():
                    old_1080.unlink()
            manifest["clips"][key] = rec
            save_manifest(manifest_p, manifest)
            print(f"[OK 360p] {key} media_id={vres.media_id} ({vres.bytes_size:,} B, {rec['i2v_elapsed_s']}s)", flush=True)

            if idx < len(scenes) - 1:
                gap = random.uniform(args.min_gap, args.max_gap)
                print(f"  [pace] sleeping {gap:.1f}s...", flush=True)
                time.sleep(gap)
        print("PHASE_1_I2V_DONE", flush=True)
        return 0

    # Phase 2: Upscale from saved media_id
    pending = []
    for sc in scenes:
        sid = str(sc["id"])
        key = str(sc.get("manifest_key") or f"{slug}_s{sid}")
        out_1080 = dir_1080 / f"scene_{sid}_1080p.mp4"
        if out_1080.exists() and out_1080.stat().st_size > 50_000:
            print(f"[SKIP 1080p] {key} already exists", flush=True)
            continue
        mid = manifest["clips"].get(key, {}).get("media_id")
        if not mid:
            print(f"[ERROR] {key} missing media_id in manifest!", flush=True)
            return 2
        pending.append((key, sid, mid, out_1080))

    for idx, (key, sid, mid, out_1080) in enumerate(pending):
        t0 = time.time()
        print(f"[UPSCALE 1080p] {key} ({idx+1}/{len(pending)}) media_id={mid}...", flush=True)
        try:
            ures = provider.upscale_video(
                mid, out_1080, profile=profile, project_id=proj_id,
                scale=gcfg.get("upscale_scale", "1080p"), scratch_dir=dir_1080 / "_raw_upscale",
            )
        except ProviderError as exc:
            print(f"[ABORT] {key} upscale failed: code={exc.code} msg={exc.message}", flush=True)
            return 10 if exc.code == "waf_rejected" else 1
        rec = manifest["clips"].get(key, {})
        rec.update({"clip_1080p": str(ures.path), "status": "done_1080p", "upscale_elapsed_s": round(time.time() - t0, 1), "last_error": ""})
        manifest["clips"][key] = rec
        save_manifest(manifest_p, manifest)
        print(f"[OK 1080p] {key} ({ures.bytes_size:,} B, {rec['upscale_elapsed_s']}s)", flush=True)
        if idx < len(pending) - 1:
            gap = random.uniform(args.min_gap, args.max_gap)
            print(f"  [pace] sleeping {gap:.1f}s...", flush=True)
            time.sleep(gap)
    print("PHASE_2_UPSCALE_DONE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
