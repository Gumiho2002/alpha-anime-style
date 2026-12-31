"""Assemble Master 9:16 1080p MP4 (continuous outer antique-gold border, clean yellow-only PDFs,
single-frame Thuat Doc Tam Poster starting at 'Nhan mua ngay...' with zero text) AND export/register
native CapCut Desktop v199 Draft for alpha-anime-style.
"""

from __future__ import annotations

import argparse
import copy
import json
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, r"C:\Users\Alpha\.gemini\config\skills\gflow-mkt-cartoon\scripts")
sys.path.insert(0, r"D:\Workflow AI\book-video-studio")

import build_karaoke_and_capcut as bkc
from backend.media.assembler import render_6panel_qa
from backend.media.subtitles import ensure_isolated_black_font, probe_duration

FONT_BLACK = Path(r"C:\Windows\Fonts\BeVietnamPro-Black.ttf")
CAPCUT_DRAFTS_ROOT = Path(r"D:\Capcut Du Lieu\CapCut Drafts")
CAPCUT_ROOT_META = Path(r"C:\Users\Alpha\AppData\Local\CapCut\User Data\Projects\com.lveditor.draft\root_meta_info.json")


def new_id() -> str:
    return str(uuid.uuid4()).upper()


def us(sec: float) -> int:
    return int(round(sec * 1_000_000))


def ensure_gold_framed(src: Path, dst: Path) -> Path:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() and dst.stat().st_size > 50_000 and dst.stat().st_mtime >= src.stat().st_mtime:
        return dst
    vf = (
        "scale=1920:1080:flags=lanczos,"
        "drawbox=x=0:y=0:w=iw:h=ih:color=#CDA64C:t=9,"
        "drawbox=x=9:y=9:w=iw-18:h=ih-18:color=#4A3718@0.75:t=2"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vf", vf, "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-pix_fmt", "yuv420p", "-an", str(dst)],
        check=True,
    )
    return dst


def export_capcut_v199(cfg: dict, video_items: list[tuple[Path, float]], total_dur_s: float) -> None:
    work_dir = Path(cfg["work_dir"])
    voice_p = Path(cfg["voice_path"])
    draft_name = str(cfg["capcut_draft_name"])
    draft_dir = CAPCUT_DRAFTS_ROOT / draft_name
    font_capcut_path = FONT_BLACK.as_posix()

    tpl_pref = Path(cfg["capcut_template_dir"]) if cfg.get("capcut_template_dir") else None
    video_tpl_dir = bkc.resolve_video_template(tpl_pref if tpl_pref and tpl_pref.exists() else None, CAPCUT_DRAFTS_ROOT, draft_name)
    text_tpl_dir = bkc.resolve_text_template(tpl_pref if tpl_pref and tpl_pref.exists() else None, video_tpl_dir, CAPCUT_DRAFTS_ROOT, CAPCUT_ROOT_META, draft_name)

    if draft_dir.exists():
        shutil.rmtree(draft_dir)
    draft_dir.mkdir(parents=True, exist_ok=True)
    for sub in ("Resources", "Timelines", "common_attachment", "adjust_mask", "matting", "qr_upload", "smart_crop", "subdraft"):
        (draft_dir / sub).mkdir(exist_ok=True)
    for fn in ("draft_agency_config.json", "draft_biz_config.json", "draft_settings", "draft_virtual_store.json", "attachment_pc_common.json", "attachment_editing.json", "timeline_layout.json", "performance_opt_info.json"):
        if (video_tpl_dir / fn).exists():
            shutil.copy2(video_tpl_dir / fn, draft_dir / fn)

    first_kf = work_dir / "keyframes" / cfg["anime_scenes"][0]["keyframe"]
    if first_kf.exists():
        shutil.copy2(first_kf, draft_dir / "draft_cover.jpg")
    srt_src = work_dir / f"{cfg['episode_slug']}.srt"
    if srt_src.exists():
        shutil.copy2(srt_src, draft_dir / f"{draft_name}.srt")

    kb = json.loads((video_tpl_dir / "draft_content.json").read_text(encoding="utf-8"))
    lp = json.loads((text_tpl_dir / "draft_content.json").read_text(encoding="utf-8"))
    kb_meta = json.loads((video_tpl_dir / "draft_meta_info.json").read_text(encoding="utf-8"))

    kb_v_tr = next(t for t in kb["tracks"] if t.get("type") == "video" and t.get("segments"))
    kb_a_tr = next(t for t in kb["tracks"] if t.get("type") == "audio" and t.get("segments"))
    lp_t_tr = next(t for t in lp["tracks"] if t.get("type") == "text" and t.get("segments"))

    v_mat_tpl, v_seg_tpl = copy.deepcopy(kb["materials"]["videos"][0]), copy.deepcopy(kb_v_tr["segments"][0])
    v_tr_tpl = {k: copy.deepcopy(v) for k, v in kb_v_tr.items() if k != "segments"}
    v_ex_tpl = [bkc.find_ref_item(kb["materials"], r) for r in v_seg_tpl.get("extra_material_refs", [])]

    a_mat_tpl, a_seg_tpl = copy.deepcopy(kb["materials"]["audios"][0]), copy.deepcopy(kb_a_tr["segments"][0])
    a_tr_tpl = {k: copy.deepcopy(v) for k, v in kb_a_tr.items() if k != "segments"}
    a_ex_tpl = [bkc.find_ref_item(kb["materials"], r) for r in a_seg_tpl.get("extra_material_refs", [])]

    t_mat_tpl, t_seg_tpl = copy.deepcopy(lp["materials"]["texts"][0]), copy.deepcopy(lp_t_tr["segments"][0])
    t_tr_tpl = {k: copy.deepcopy(v) for k, v in lp_t_tr.items() if k != "segments"}
    t_ex_tpl = [bkc.find_ref_item(lp["materials"], r) for r in t_seg_tpl.get("extra_material_refs", [])]

    now_sec, now_us = int(time.time()), int(time.time() * 1_000_000)
    draft_id, project_id, timeline_id = new_id(), new_id(), new_id()
    total_dur_us = us(total_dur_s)

    dc = copy.deepcopy(kb)
    dc.update({"id": timeline_id, "name": draft_name, "create_time": now_sec, "update_time": now_sec, "fps": 30.0, "duration": total_dur_us})
    dc["canvas_config"] = {"ratio": "9:16", "width": 1080, "height": 1920, "background": None}
    dc["tracks"] = []
    dc["keyframes"] = {k: [] for k in dc.get("keyframes", {})}
    for mk in list(dc["materials"].keys()):
        if isinstance(dc["materials"][mk], list):
            dc["materials"][mk] = []

    def clone_ex(ex_tpl: list, spd: float | None = None) -> list[str]:
        refs = []
        for ent in ex_tpl:
            if ent is None:
                continue
            mk, item = ent
            c = copy.deepcopy(item)
            cid = new_id()
            c["id"] = cid
            if mk == "speeds" and spd is not None:
                c["speed"] = float(spd)
            dc["materials"].setdefault(mk, []).append(c)
            refs.append(cid)
        return refs

    # Video Track 0
    v_tr = copy.deepcopy(v_tr_tpl)
    v_tr["id"], v_tr["segments"] = new_id(), []
    cur_us, total_size = 0, voice_p.stat().st_size
    for clip_p, target_dur in video_items:
        clip_dur = probe_duration(clip_p)
        total_size += clip_p.stat().st_size
        clip_us, target_us = us(clip_dur), us(target_dur)
        if target_dur > clip_dur + 0.02:
            spd, src_us = round(clip_dur / target_dur, 4), clip_us
        else:
            spd, src_us = 1.0, min(clip_us, target_us)
        vm = copy.deepcopy(v_mat_tpl)
        vid = new_id()
        vm.update({"id": vid, "unique_id": "", "type": "video", "duration": clip_us, "path": clip_p.as_posix(), "media_path": "", "material_name": clip_p.name, "width": 1920, "height": 1080, "has_audio": False})
        dc["materials"]["videos"].append(vm)
        vs = copy.deepcopy(v_seg_tpl)
        vs.update({
            "id": new_id(), "material_id": vid, "source_timerange": {"start": 0, "duration": src_us},
            "target_timerange": {"start": cur_us, "duration": target_us}, "render_timerange": {"start": 0, "duration": 0},
            "speed": spd, "volume": 0.0, "last_nonzero_volume": 1.0, "render_index": 0, "track_render_index": 0,
            "keyframe_refs": [], "common_keyframes": [], "uniform_scale": {"on": True, "value": 1.0},
            "clip": {"scale": {"x": 1.0, "y": 1.0}, "rotation": 0.0, "rotation3d": [], "transform": {"x": 0.0, "y": 0.0}, "flip": {"vertical": False, "horizontal": False}, "alpha": 1.0},
            "extra_material_refs": clone_ex(v_ex_tpl, spd),
        })
        v_tr["segments"].append(vs)
        cur_us += target_us
    dc["tracks"].append(v_tr)

    # Audio Track 0
    v_dur_us = us(probe_duration(voice_p))
    am = copy.deepcopy(a_mat_tpl)
    aid = new_id()
    am.update({"id": aid, "unique_id": "", "type": "extract_music", "name": voice_p.name, "duration": v_dur_us, "path": voice_p.as_posix(), "category_name": "local", "category_id": "", "effect_id": "", "music_id": ""})
    dc["materials"]["audios"].append(am)
    a_tr = copy.deepcopy(a_tr_tpl)
    a_tr["id"] = new_id()
    aseg = copy.deepcopy(a_seg_tpl)
    aseg.update({"id": new_id(), "material_id": aid, "source_timerange": {"start": 0, "duration": v_dur_us}, "target_timerange": {"start": 0, "duration": v_dur_us}, "render_timerange": {"start": 0, "duration": 0}, "speed": 1.0, "volume": 1.0, "last_nonzero_volume": 1.0, "track_render_index": 1, "keyframe_refs": [], "common_keyframes": [], "extra_material_refs": clone_ex(a_ex_tpl, 1.0)})
    a_tr["segments"] = [aseg]
    dc["tracks"].append(a_tr)

    def add_txt(tr: dict, text: str, s_us: int, d_us: int, y_pos: float, fsz: float, spans: list, r_idx: int) -> None:
        tm = bkc.make_text_material_styled(t_mat_tpl, text, fsz, font_capcut_path, spans)
        dc["materials"]["texts"].append(tm)
        ts = copy.deepcopy(t_seg_tpl)
        ts.update({
            "id": new_id(), "material_id": tm["id"], "source_timerange": None,
            "target_timerange": {"start": s_us, "duration": d_us}, "render_timerange": {"start": 0, "duration": 0},
            "clip": {"scale": {"x": 1.0, "y": 1.0}, "rotation": 0.0, "rotation3d": [], "transform": {"x": 0.0, "y": y_pos}, "flip": {"vertical": False, "horizontal": False}, "alpha": 1.0},
            "extra_material_refs": clone_ex(t_ex_tpl), "render_index": r_idx, "keyframe_refs": [], "common_keyframes": [],
        })
        tr["segments"].append(ts)

    WHITE, SILVER, GOLD, YELLOW, BLACK = [1.0, 1.0, 1.0], [0.92, 0.88, 0.85], [0.96, 0.78, 0.26], [1.0, 0.90, 0.0], [0.0, 0.0, 0.0]
    title_end_us = us(max(0.1, float(cfg["timeline"]["poster_start_s"]) - 0.04))
    t1_s, t2_s = str(cfg["title_line1"]).strip().upper(), str(cfg["title_line2"]).strip().upper()
    for t_str, y_p, fsz, col, sw, r_i in [(t1_s, 0.56, 13.0, GOLD, 0.07, 14001), (t2_s, 0.46, 14.0, SILVER, 0.08, 14002)]:
        tr = copy.deepcopy(t_tr_tpl)
        tr["id"], tr["segments"] = new_id(), []
        add_txt(tr, t_str, 0, title_end_us, y_p, fsz, [(0, len(t_str), col, BLACK, sw)], r_i)
        dc["tracks"].append(tr)

    chunks_aligned = json.loads((work_dir / "word_timestamps_aligned.json").read_text(encoding="utf-8"))
    t_subs = copy.deepcopy(t_tr_tpl)
    t_subs["id"], t_subs["segments"] = new_id(), []
    prev_e, r_i = 0, 14100
    for ch in chunks_aligned:
        txt, tlen = ch["text"], len(ch["text"])
        for w in ch["words"]:
            s_us = max(prev_e, us(float(w["start"])))
            if s_us >= title_end_us - 20_000:
                continue
            e_us = min(title_end_us, max(s_us + 33_333, us(float(w["end"]))))
            if e_us <= s_us:
                continue
            prev_e = e_us
            cs, ce = int(w["char_start"]), int(w["char_end"])
            spans = ([] if cs == 0 else [(0, cs, WHITE, BLACK, 0.08)]) + [(cs, ce, YELLOW, BLACK, 0.08)] + ([] if ce >= tlen else [(ce, tlen, WHITE, BLACK, 0.08)])
            add_txt(t_subs, txt, s_us, e_us - s_us, -0.44, 8.4, spans, r_i)
            r_i += 1
    dc["tracks"].append(t_subs)

    content_json = json.dumps(dc, ensure_ascii=False)
    (draft_dir / "draft_content.json").write_text(content_json, encoding="utf-8")
    (draft_dir / "draft_content.json.bak").write_text(content_json, encoding="utf-8")

    tl_root = draft_dir / "Timelines"
    tl_dir = tl_root / timeline_id
    tl_dir.mkdir(parents=True, exist_ok=True)
    (tl_dir / "attachment" / "patch").mkdir(parents=True, exist_ok=True)
    proj_json = json.dumps({"config": {"color_space": -1, "hdr_vivid": False, "mixed_track_mode_on": False, "render_index_track_mode_on": False, "use_float_render": False}, "create_time": now_us, "id": project_id, "main_timeline_id": timeline_id, "timelines": [{"create_time": now_us, "id": timeline_id, "is_marked_delete": False, "name": "Dòng thời gian 01", "update_time": now_us}], "update_time": now_us, "version": 0}, ensure_ascii=False)
    (tl_root / "project.json").write_text(proj_json, encoding="utf-8")
    (tl_root / "project.json.bak").write_text(proj_json, encoding="utf-8")
    (tl_dir / "draft_content.json").write_text(content_json, encoding="utf-8")
    (tl_dir / "draft_content.json.bak").write_text(content_json, encoding="utf-8")
    if (draft_dir / "draft_cover.jpg").exists():
        shutil.copy2(draft_dir / "draft_cover.jpg", tl_dir / "draft_cover.jpg")
    tpl_tl_src = bkc.resolve_main_timeline_dir(video_tpl_dir)
    if tpl_tl_src and tpl_tl_src.exists():
        for fn in ("attachment_editing.json", "attachment_pc_common.json"):
            if (tpl_tl_src / fn).exists():
                shutil.copy2(tpl_tl_src / fn, tl_dir / fn)
        if (tpl_tl_src / "common_attachment").exists():
            shutil.copytree(tpl_tl_src / "common_attachment", tl_dir / "common_attachment", dirs_exist_ok=True)

    (draft_dir / "timeline_layout.json").write_text(json.dumps({"dockItems": [{"dockIndex": 0, "ratio": 1, "timelineIds": [timeline_id], "timelineNames": ["Dòng thời gian 01"]}], "layoutOrientation": 1}, ensure_ascii=False), encoding="utf-8")
    (draft_dir / "draft_settings").write_text(f"[General]\ndraft_create_time={now_sec}\ntimeline_use_auto_beats=true\ndraft_last_edit_time={now_sec}\nreal_edit_seconds=10\nreal_edit_keys=1\ncloud_last_modify_platform=windows\n", encoding="utf-8")

    dm = copy.deepcopy(kb_meta)
    dm.update({"draft_id": draft_id, "draft_name": draft_name, "draft_fold_path": draft_dir.as_posix(), "draft_root_path": CAPCUT_DRAFTS_ROOT.as_posix(), "draft_cover": (draft_dir / "draft_cover.jpg").as_posix(), "tm_draft_create": now_us, "tm_draft_modified": now_us, "tm_duration": total_dur_us, "tm_draft_removed": 0, "draft_timeline_materials_size_": total_size, "draft_materials": [{"type": t, "value": []} for t in (0, 1, 2, 3, 6, 7, 8)], "draft_materials_copied_info": [], "draft_segment_extra_info": []})
    (draft_dir / "draft_meta_info.json").write_text(json.dumps(dm, ensure_ascii=False), encoding="utf-8")

    new_entry = {
        "cloud_draft_cover": False, "cloud_draft_sync": False, "draft_cloud_last_action_download": False,
        "draft_cloud_purchase_info": "", "draft_cloud_template_id": "", "draft_cloud_tutorial_info": "",
        "draft_cloud_videocut_purchase_info": "", "draft_cover": f"{draft_dir.as_posix()}\\draft_cover.jpg",
        "draft_fold_path": draft_dir.as_posix(), "draft_id": draft_id, "draft_is_ai_shorts": False,
        "draft_is_cloud_temp_draft": False, "draft_is_infinite_canvas_draft": False, "draft_is_invisible": False,
        "draft_is_pippit_draft": False, "draft_is_web_article_video": False,
        "draft_json_file": f"{draft_dir.as_posix()}\\draft_content.json", "draft_name": draft_name,
        "draft_new_version": "", "draft_root_path": CAPCUT_DRAFTS_ROOT.as_posix(),
        "draft_timeline_materials_size": total_size, "draft_type": "", "draft_web_article_video_enter_from": "",
        "pippit_avatar_url": "", "pippit_extra_info": "", "pippit_id": "", "pippit_user_name": "",
        "streaming_edit_draft_ready": True, "tm_draft_cloud_completed": "", "tm_draft_cloud_entry_id": -1,
        "tm_draft_cloud_modified": 0, "tm_draft_cloud_parent_entry_id": -1, "tm_draft_cloud_space_id": -1,
        "tm_draft_cloud_user_id": -1, "tm_draft_create": now_us, "tm_draft_modified": now_us,
        "tm_draft_removed": 0, "tm_duration": total_dur_us,
    }
    (draft_dir / ".root_entry.json").write_text(json.dumps(new_entry, ensure_ascii=False, indent=2), encoding="utf-8")

    capcut_running = subprocess.run(["powershell", "-NoProfile", "-Command", "if (Get-Process -Name '*CapCut*' -ErrorAction SilentlyContinue) { 'YES' } else { 'NO' }"], capture_output=True, text=True).stdout.strip() == "YES"
    if capcut_running:
        print(f"[CAPCUT PENDING REGISTER] CapCut.exe is running; close CapCut and run register_capcut_draft.py --draft-dir \"{draft_dir}\"")
    else:
        rm = json.loads(CAPCUT_ROOT_META.read_text(encoding="utf-8"))
        store = [e for e in rm.get("all_draft_store", []) if e.get("draft_name") != draft_name]
        store.insert(0, new_entry)
        rm["all_draft_store"] = store
        rm["draft_ids"] = max(rm.get("draft_ids", 0), len(store))
        CAPCUT_ROOT_META.write_text(json.dumps(rm, ensure_ascii=False), encoding="utf-8")
        print(f"[CAPCUT REGISTERED OK] '{draft_name}' -> {draft_dir} ({len(video_items)} clips, {len(t_subs['segments'])} karaoke segs)")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--skip-capcut", action="store_true")
    parser.add_argument("--qa-out", default="")
    args = parser.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    work_dir = Path(cfg["work_dir"])
    shared_dir = Path(cfg.get("shared_dir") or work_dir)
    delivery_dir = Path(cfg["delivery_dir"])
    voice_p = Path(cfg["voice_path"])
    slug = cfg["episode_slug"]

    tl = cfg["timeline"]
    book_start_s = float(tl["book_start_s"])
    poster_start_s = float(tl["poster_start_s"])
    poster_dur_s = float(tl.get("poster_dur_s", 4.5))
    mock_dur_s = float(tl.get("mockup_dur_s", 4.2))
    pdf_dur_s = round(poster_start_s - book_start_s - mock_dur_s, 4)
    total_dur_s = round(poster_start_s + poster_dur_s, 4)

    font_dir, iso_font = ensure_isolated_black_font(work_dir, FONT_BLACK)
    framed_dir = work_dir / "clips_1080p_framed"
    bdir = work_dir / "clips_book_16x9"
    mock_mp4 = bdir / "book_mockup_16x24_1080p.mp4"
    pdf_mp4 = bdir / "book_pdf_pages_yellow_1080p.mp4"
    poster_mp4 = shared_dir / f"poster_cta_{poster_dur_s:.1f}s_1080p.mp4"
    ass_p = work_dir / f"{slug}.ass"

    video_items: list[tuple[Path, float]] = []
    for sc in cfg["anime_scenes"]:
        sid = str(sc["id"])
        src = work_dir / "clips_1080p" / f"scene_{sid}_1080p.mp4"
        if not src.exists():
            raise FileNotFoundError(f"Missing 1080p clip: {src}")
        framed = ensure_gold_framed(src, framed_dir / f"framed_scene_{sid}.mp4")
        video_items.append((framed, round(float(sc["end_s"]) - float(sc["start_s"]), 4)))
    video_items.append((mock_mp4, round(mock_dur_s, 4)))
    video_items.append((pdf_mp4, round(pdf_dur_s, 4)))
    video_items.append((poster_mp4, round(poster_dur_s, 4)))

    inputs, fc_parts, labels = [], [], []
    for idx, (clip_p, target_dur) in enumerate(video_items):
        inputs.extend(["-i", str(clip_p)])
        clip_dur = probe_duration(clip_p)
        if clip_dur >= target_dur - 0.02:
            tf = f"trim=duration={target_dur:.4f},setpts=PTS-STARTPTS"
        else:
            tf = f"setpts={target_dur / max(0.05, clip_dur):.6f}*PTS,trim=duration={target_dur:.4f},setpts=PTS-STARTPTS"
        fc_parts.append(f"[{idx}:v]{tf},scale=1080:608:flags=lanczos,pad=1080:1920:0:656:black,fps=30,format=yuv420p,setsar=1[v{idx}]")
        labels.append(f"[v{idx}]")

    v_idx = len(video_items)
    inputs.extend(["-i", str(voice_p)])
    ass_esc = str(ass_p).replace("\\", "/").replace(":", r"\:")
    fnt_esc = str(font_dir).replace("\\", "/").replace(":", r"\:")
    fc_parts.append(f"{''.join(labels)}concat=n={len(video_items)}:v=1:a=0[vcat]")
    fc_parts.append(f"[vcat]ass='{ass_esc}':fontsdir='{fnt_esc}'[vout]")
    fc_parts.append(f"[{v_idx}:a]apad=whole_dur={total_dur_s:.3f}[aout]")

    out_studio = work_dir / cfg["output_mp4_name"]
    res = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(fc_parts), "-map", "[vout]", "-map", "[aout]", "-t", f"{total_dur_s:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out_studio)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg assemble failed: {res.stderr[-2000:]}")

    delivery_dir.mkdir(parents=True, exist_ok=True)
    out_delivery = delivery_dir / cfg["output_mp4_name"]
    shutil.copy2(out_studio, out_delivery)

    qa_jpg = Path(args.qa_out) if args.qa_out else (work_dir / f"qa_{slug}_9x16.jpg")
    samples = [
        ("1. Story Dau", 4.0),
        ("2. Story Giua", book_start_s * 0.55),
        ("3. Mockup 16x24", book_start_s + 2.0),
        ("4. PDF Dau (Vang)", book_start_s + mock_dur_s + 2.5),
        ("5. PDF Cuoi + Sub", poster_start_s - 1.5),
        ("6. Poster 1 Khung", poster_start_s + 2.0),
    ]
    render_6panel_qa(out_delivery, qa_jpg, samples, iso_font)
    print(f"[MASTER MP4 OK] {out_delivery} ({out_delivery.stat().st_size / 1e6:.2f} MB, {total_dur_s:.2f}s) | QA: {qa_jpg}")

    if not args.skip_capcut:
        export_capcut_v199(cfg, video_items, total_dur_s)


if __name__ == "__main__":
    main()
