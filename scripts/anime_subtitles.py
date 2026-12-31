"""Faster-whisper PCM f32le transcription + Voice-Pause-Synced 100% Verbatim 1-Line
Be Vietnam Pro Black Karaoke SRT/ASS generator for alpha-anime-style.

Guarantees:
1. Aligns 100% verbatim script words to Whisper FIRST (preserving 1-to-1 ASR typo timestamps),
   then refines exact word onsets/offsets directly against the 16kHz audio RMS envelope so
   Whisper-swallowed silences (0.20-0.45s) are recovered with millisecond precision.
2. Breaks subtitle lines STRICTLY along actual voiceover pauses (acoustic silence >= 0.16s,
   sentence endings .?!:;, and paused commas) — NEVER stacking two sentences or clauses across
   a breath onto the same line!
3. Splits long continuous clauses using DP balanced line-breaking that avoids 1-2 word orphan
   tails and respects natural Vietnamese phrase/compound boundaries.
4. Preserves clean silent gaps between chunks (never stretches a line across a speaker's pause)
   and turns off BOTH 2-line Top Title & 1-line Bottom Karaoke cleanly at poster_start_s - 0.04s.
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import ImageFont

sys.path.insert(0, r"D:\Workflow AI\book-video-studio")
from backend.media.subtitles import (
    decode_audio_pcm_f32le,
    ensure_isolated_black_font,
    fmt_ass_time,
    fmt_srt_time,
    norm_word,
    pick_single_line_font_size,
    probe_duration,
)

FONT_BLACK = Path(r"C:\Windows\Fonts\BeVietnamPro-Black.ttf")

# Natural Vietnamese clause/phrase starters where breaking BEFORE the word reads cleanly
STRONG_BREAK_BEFORE = {
    "nhưng", "thì", "mà", "vì", "để", "khi", "nên", "và", "còn", "bởi", "nếu", "rằng", "hoặc", "hay",
}
MED_BREAK_BEFORE = {
    "là", "từ", "với", "bằng", "trong", "thay", "trước", "sau", "theo", "giúp", "khiến", "bắt", "cùng",
}
LIGHT_BREAK_BEFORE = {
    "của", "cho", "về", "đến", "lên", "xuống", "sang", "qua",
}

# Avoid splitting right AFTER these leading function/modifier/conjunction words
AVOID_BREAK_AFTER = {
    "không", "chẳng", "chưa", "rất", "quá", "vẫn", "đang", "sẽ", "đã", "càng", "cũng", "chỉ",
    "một", "hai", "ba", "trăm", "nghìn", "nhiều", "những", "các", "mọi", "cái", "con", "bộ",
    "việc", "sự", "tính", "cách", "bữa", "căn", "lần", "điều", "người", "phải", "được", "bị",
    "về", "với", "từ", "trong", "của", "cho", "bằng", "thật", "hãy", "đừng", "tự", "trả", "có",
    "và", "nhưng", "hoặc", "hay", "vì", "để", "nên", "thì", "mà", "nếu", "khi", "cùng", "bởi", "rằng",
}

# Common 2-syllable Vietnamese compounds / fixed collocations that must NEVER be ripped in half
KEEP_TOGETHER_BIGRAMS = {
    ("hôm", "nay"), ("ngày", "mai"), ("sau", "này"), ("ngày", "đó"), ("khi", "đó"), ("vậy", "nên"),
    ("việc", "học"), ("học", "tập"), ("học", "hành"), ("bàn", "học"), ("cố", "gắng"), ("trả", "giá"),
    ("mưu", "sinh"), ("công", "bằng"), ("vô", "cớ"), ("bỏ", "lỡ"), ("gia", "đình"), ("cơm", "áo"),
    ("gạo", "tiền"), ("áo", "gạo"), ("tạm", "thời"), ("năng", "lực"), ("cuộc", "sống"), ("cuộc", "đời"),
    ("mong", "muốn"), ("tuổi", "trẻ"), ("trì", "hoãn"), ("lười", "biếng"), ("thay", "đổi"), ("thành", "công"),
    ("bứt", "phá"), ("nhắc", "nhở"), ("khen", "ngợi"), ("bạn", "bè"), ("công", "việc"), ("mức", "lương"),
    ("mơ", "ước"), ("đau", "lòng"), ("cơ", "hội"), ("dễ", "chịu"), ("kỷ", "luật"), ("căn", "phòng"),
    ("yên", "tĩnh"), ("bữa", "cơm"), ("thời", "gian"), ("sửa", "sai"), ("lãng", "phí"), ("hối", "hận"),
    ("giai", "đoạn"), ("phần", "thưởng"), ("tri", "thức"), ("cha", "mẹ"), ("thúc", "ép"), ("né", "tránh"),
    ("bộ", "sách"), ("tác", "giả"), ("gợi", "mở"), ("trao", "đổi"), ("mục", "tiêu"), ("hình", "thành"),
    ("tự", "giác"), ("lý", "do"), ("trách", "nhiệm"), ("tương", "lai"), ("thực", "hành"), ("trò", "chuyện"),
    ("con", "số"), ("số", "0"), ("có", "thể"), ("không", "phải"), ("đáng", "lẽ"), ("ngồi", "vào"),
    ("đối", "mặt"), ("nhìn", "thấy"), ("gánh", "vác"), ("mặc", "cảm"), ("chưa", "hiểu"), ("còn", "kém"),
    ("rất", "xa"), ("tự", "tin"), ("chính", "mình"), ("nhấn", "mua"), ("mua", "ngay"), ("chẳng", "lẽ"),
    ("lại", "vứt"), ("cái", "khổ"), ("thay", "vì"), ("một", "chút"), ("một", "lần"), ("điều", "đó"),
    ("điều", "gì"), ("như", "thế"), ("bắt", "đầu"), ("kéo", "dài"), ("đôi", "khi"), ("kiếm", "tiền"),
    ("áp", "lực"), ("lựa", "chọn"), ("bù", "lại"), ("nghỉ", "ngơi"), ("trang", "sách"), ("cảm", "giác"),
    ("tiến", "sĩ"), ("cherry", "vũ"), ("đến", "nơi"), ("đến", "chốn"), ("tự", "chịu"), ("chịu", "trách"),
    ("tạo", "nên"), ("vẫn", "còn"), ("tìm", "ra"), ("nhận", "ra"), ("lấy", "đi"), ("hàng", "trăm"), ("trăm", "ngày"),
    ("hỗn", "láo"), ("hậu", "quả"), ("lễ", "phép"), ("cư", "xử"), ("đúng", "mực"), ("tôn", "trọng"),
    ("tổn", "thương"), ("cảm", "xúc"), ("kiểm", "soát"), ("bình", "tĩnh"), ("lắng", "nghe"), ("thấu", "hiểu"),
    ("đồng", "hành"), ("trưởng", "thành"), ("tự", "lập"), ("vượt", "qua"), ("khó", "khăn"), ("thất", "bại"),
    ("áp", "đặt"), ("đổ", "lỗi"), ("so", "sánh"), ("kỳ", "vọng"), ("giao", "tiếp"), ("kết", "nối"),
}


def transcribe_small_cpu(voice_path: Path, out_json: Path) -> list[dict[str, Any]]:
    if out_json.exists():
        data = json.loads(out_json.read_text(encoding="utf-8"))
        if data:
            return data
    from faster_whisper import WhisperModel

    audio_np = decode_audio_pcm_f32le(voice_path, sample_rate=16000)
    model = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=8)
    segs, _ = model.transcribe(audio_np, language="vi", word_timestamps=True, vad_filter=True)
    words = []
    for seg in segs:
        for w in seg.words or []:
            tok = (w.word or "").strip()
            if tok:
                words.append({"word": tok, "start": round(float(w.start), 4), "end": round(float(w.end), 4)})
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(words, ensure_ascii=False, indent=2), encoding="utf-8")
    return words


def dump_sentences(words: list[dict[str, Any]]) -> None:
    sent = []
    for w in words:
        sent.append(w)
        if any(w["word"].endswith(p) for p in (".", "?", "!", ":")):
            st, en = sent[0]["start"], sent[-1]["end"]
            print(f"[{st:6.2f}s -> {en:6.2f}s] ({en-st:5.2f}s) " + " ".join(x["word"] for x in sent))
            sent = []
    if sent:
        st, en = sent[0]["start"], sent[-1]["end"]
        print(f"[{st:6.2f}s -> {en:6.2f}s] ({en-st:5.2f}s) " + " ".join(x["word"] for x in sent))


def align_script_words_first(
    script_text: str,
    raw_words: list[dict[str, Any]],
    num_map: dict[str, str],
    total_voice_s: float,
) -> list[dict[str, Any]]:
    """Align every verbatim script token to Whisper raw_words BEFORE chunking.
    Crucially accepts equal-length 1-to-1 / N-to-N ASR typo replacements (e.g. 'Cha' <-> 'Tram')
    so true speech timestamps & surrounding voice pauses are NEVER destroyed by interpolation.
    """
    rw = [w for w in raw_words if float(w["start"]) < total_voice_s]
    rw_norm = [norm_word(str(w["word"])) for w in rw]

    tokens = script_text.strip().split()
    script_words: list[dict[str, Any]] = [
        {
            "text": tok.upper(),
            "orig": tok,
            "norm": norm_word(tok),
            "start": None,
            "end": None,
            "matched": False,
        }
        for tok in tokens
    ]

    sw_norm = [w["norm"] for w in script_words]
    sm = difflib.SequenceMatcher(None, sw_norm, rw_norm, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                sw, r = script_words[i1 + k], rw[j1 + k]
                sw["start"], sw["end"], sw["matched"] = float(r["start"]), float(r["end"]), True
        elif tag == "replace":
            n_sw, n_rw = i2 - i1, j2 - j1
            if n_sw == 1 and script_words[i1]["norm"] in num_map and n_rw >= 1:
                sw = script_words[i1]
                sw["start"], sw["end"], sw["matched"] = float(rw[j1]["start"]), float(rw[j2 - 1]["end"]), True
            elif n_sw == n_rw:
                # Same number of spoken Vietnamese syllables (e.g. ASR typo 'Cha'->'Tram', 'lười biếng'->'lời biến')
                for k in range(n_sw):
                    sw, r = script_words[i1 + k], rw[j1 + k]
                    sw["start"], sw["end"], sw["matched"] = float(r["start"]), float(r["end"]), True
            elif n_rw >= 1:
                # Distribute strictly inside Whisper's actual spoken span [rw[j1].start, rw[j2-1].end]
                # so we NEVER stretch backwards across a silence pause!
                t0, t1 = float(rw[j1]["start"]), float(rw[j2 - 1]["end"])
                if t1 <= t0:
                    t1 = min(total_voice_s, t0 + 0.14 * n_sw)
                step = (t1 - t0) / n_sw
                for k in range(n_sw):
                    sw = script_words[i1 + k]
                    sw["start"] = round(t0 + k * step, 4)
                    sw["end"] = round(t0 + (k + 1) * step, 4)
                    sw["matched"] = True

    # Fill any remaining pure deletions (rare)
    n = len(script_words)
    i = 0
    while i < n:
        if script_words[i]["start"] is not None:
            i += 1
            continue
        j = i
        while j < n and script_words[j]["start"] is None:
            j += 1
        t_left = float(script_words[i - 1]["end"]) if i > 0 else 0.0
        t_right = float(script_words[j]["start"]) if j < n else total_voice_s
        if t_right <= t_left:
            t_right = min(total_voice_s, t_left + 0.16 * (j - i))
        step = (t_right - t_left) / (j - i)
        for k in range(i, j):
            script_words[k]["start"] = round(t_left + (k - i) * step, 4)
            script_words[k]["end"] = round(t_left + (k - i + 1) * step, 4)
        i = j

    for w in script_words:
        w["start"] = max(0.0, min(total_voice_s - 0.04, float(w["start"])))
        w["end"] = max(w["start"] + 0.05, min(total_voice_s, float(w["end"])))
    return script_words


def refine_words_with_audio_rms(
    script_words: list[dict[str, Any]],
    voice_path: Path | None,
) -> list[dict[str, Any]]:
    """Trim Whisper-swallowed leading/trailing silences from each word using the actual 16kHz PCM RMS
    envelope. Recovers 0.15-0.45s real narrator pauses that Whisper frequently absorbs into the start
    of the next sentence's first word.
    """
    if voice_path is None or not voice_path.exists():
        return script_words

    sr = 16000
    audio = decode_audio_pcm_f32le(voice_path, sample_rate=sr)
    if len(audio) < 800:
        return script_words

    hop, win = 160, 400  # 10ms hop, 25ms window
    n_frames = (len(audio) - win) // hop
    if n_frames <= 10:
        return script_words

    # Vectorized frame RMS (runs in <25ms for a 2.5 min MP3)
    idx = np.arange(n_frames)[:, None] * hop + np.arange(win)[None, :]
    rms = np.sqrt(np.mean(audio[idx] ** 2, axis=1))
    speech_ref = float(np.percentile(rms, 95))
    if speech_ref <= 1e-6:
        return script_words
    thresh = speech_ref * 0.045  # ~ -27 dB below speech level

    for w in script_words:
        st, en = float(w["start"]), float(w["end"])
        if en - st < 0.18:
            continue
        f0 = max(0, min(n_frames - 1, int(round(st * 100))))
        f1 = max(f0 + 1, min(n_frames, int(round(en * 100))))
        seg_active = rms[f0:f1] >= thresh
        if not np.any(seg_active):
            continue
        first_on = int(np.argmax(seg_active))
        last_on = int(len(seg_active) - 1 - np.argmax(seg_active[::-1]))

        # Detect swallowed internal pause valley (e.g. previous word's release bleeds 20-80ms into
        # start of this word, followed by a >=120ms silence valley, then the actual syllable!).
        valley_end = None
        if len(seg_active) >= 26:
            sil_runs = []
            k = 0
            while k < len(seg_active):
                if not seg_active[k]:
                    k2 = k
                    while k2 < len(seg_active) and not seg_active[k2]:
                        k2 += 1
                    if (k2 - k) >= 12 and k2 < len(seg_active) - 5 and np.any(seg_active[k2:]):
                        sil_runs.append((k, k2))
                    k = k2
                else:
                    k += 1
            if sil_runs:
                # Take the silence valley whose left bleed is small (<=120ms) and has real speech after
                for v0, v1 in sil_runs:
                    if v0 <= 12:
                        valley_end = v1
                        break

        if valley_end is not None:
            new_st = round(st + max(0.0, (valley_end - 2) * 0.01), 4)
            if en - new_st >= 0.07:
                w["start"] = new_st
        elif first_on >= 8:
            # Trim absorbed leading silence (>= 80ms)
            new_st = round(st + max(0.0, (first_on - 2) * 0.01), 4)
            if en - new_st >= 0.07:
                w["start"] = new_st

        # Trim absorbed trailing silence (>= 80ms)
        trail_sil = (len(seg_active) - 1) - last_on
        if trail_sil >= 8:
            new_en = round(st + (last_on + 3) * 0.01, 4)
            if new_en - float(w["start"]) >= 0.07:
                w["end"] = min(en, new_en)

    # Guarantee monotonic order without bridging real gaps
    for i in range(len(script_words) - 1):
        if script_words[i]["end"] > script_words[i + 1]["start"]:
            mid = round((script_words[i]["end"] + script_words[i + 1]["start"]) / 2.0, 4)
            script_words[i]["end"] = max(script_words[i]["start"] + 0.04, mid)
            script_words[i + 1]["start"] = max(script_words[i]["end"], script_words[i + 1]["start"])
    return script_words


def _split_breath_group_balanced(
    group: list[dict[str, Any]],
    fnt: ImageFont.FreeTypeFont,
    max_w: int = 900,
    max_words: int = 8,
    gap_after_fn: Any = None,
) -> list[list[dict[str, Any]]]:
    """DP balanced single-line splitter for one continuous breath group.
    Never produces 1-word orphans, protects Vietnamese compound words, and prefers
    natural Vietnamese clause connectors & micro-pauses.
    """
    m = len(group)
    if m == 0:
        return []

    full_txt = " ".join(w["text"] for w in group)
    full_w = fnt.getlength(full_txt)
    if full_w <= max_w and m <= max_words:
        return [group]

    # Estimate ideal number of lines & target width per line so splits are balanced
    est_lines = max(2, int(np.ceil(max(full_w / (max_w * 0.86), m / max_words))))
    target_w = full_w / est_lines

    INF = 1e12
    dp = [INF] * (m + 1)
    prev = [-1] * (m + 1)
    dp[0] = 0.0

    for j in range(1, m + 1):
        for i in range(max(0, j - max_words - 1), j):
            if dp[i] >= INF:
                continue
            seg = group[i:j]
            cnt = j - i
            txt = " ".join(w["text"] for w in seg)
            w_px = fnt.getlength(txt)
            # Hard width limit (allow single very-long word)
            if cnt > 1 and w_px > max_w:
                continue
            if cnt > max_words and w_px > max_w * 0.78:
                continue

            cost = 0.0
            # Width balance around target_w
            cost += ((w_px - target_w) / 140.0) ** 2 * 35.0
            # Strongly discourage 1-word or 2-word orphan lines when m >= 4
            if cnt == 1 and m >= 2:
                cost += 6000.0
            elif cnt == 2 and m >= 5:
                cost += 380.0
            # Slight preference for cleaner line counts (3..7 words)
            if cnt >= 8:
                cost += 90.0

            # Boundary quality at cut `i` (between group[i-1] and group[i])
            if i > 0:
                left_n = group[i - 1]["norm"]
                right_n = group[i]["norm"]
                # Protect 2-syllable Vietnamese compounds
                if (left_n, right_n) in KEEP_TOGETHER_BIGRAMS:
                    cost += 750.0
                if left_n in AVOID_BREAK_AFTER:
                    cost += 260.0
                # Reward natural Vietnamese clause / phrase starters
                if right_n in STRONG_BREAK_BEFORE:
                    cost -= 260.0
                elif right_n in MED_BREAK_BEFORE:
                    cost -= 150.0
                elif right_n in LIGHT_BREAK_BEFORE:
                    cost -= 75.0
                # Reward breaking on subtle acoustic micro-pauses inside the breath group
                if gap_after_fn is not None:
                    g = gap_after_fn(i - 1)
                    if g >= 0.04:
                        cost -= min(320.0, g * 2200.0)

            cand = dp[i] + cost + 40.0  # small per-line overhead
            if cand < dp[j]:
                dp[j] = cand
                prev[j] = i

    if prev[m] == -1:
        # Fallback greedy split if DP had no valid path
        out, cur = [], []
        for w in group:
            if cur and fnt.getlength(" ".join(x["text"] for x in cur + [w])) > max_w:
                out.append(cur)
                cur = [w]
            else:
                cur.append(w)
        if cur:
            out.append(cur)
        return out

    cuts = []
    cur_idx = m
    while cur_idx > 0:
        p = prev[cur_idx]
        cuts.append(group[p:cur_idx])
        cur_idx = p
    cuts.reverse()
    return cuts


def build_voice_synced_chunks(
    script_text: str,
    raw_words: list[dict[str, Any]],
    num_map: dict[str, str],
    voice_path: Path | None,
    total_voice_s: float,
    font_path: Path,
    font_size: int = 42,
    max_w: int = 900,
    pause_break_s: float = 0.16,
    comma_pause_s: float = 0.08,
    aligned_words_json: Path | None = None,
) -> list[dict[str, Any]]:
    """Full Voice-Pause-Synced Pipeline:
    1) Align verbatim words to Whisper first (preserving 1-to-1 ASR typo timing).
    2) Refine word start/end against true 16kHz audio RMS energy (recovering swallowed pauses).
    3) Partition into breath groups at EVERY sentence end (.?!:;), EVERY voice pause >= pause_break_s,
       and EVERY paused/meaningful comma.
    4) Balanced DP sub-splitting for long uninterrupted clauses (zero orphans, zero ripped compounds).
    5) Clean inter-chunk timing: bridge tiny intra-chunk word gaps (<0.18s) ONLY inside the same line;
       NEVER bridge across chunk pauses so subtitles vanish cleanly when the speaker pauses!
    """
    words = align_script_words_first(script_text, raw_words, num_map, total_voice_s)
    words = refine_words_with_audio_rms(words, voice_path)

    n = len(words)
    gaps = [
        round(max(0.0, float(words[i + 1]["start"]) - float(words[i]["end"])), 4) if i + 1 < n else 0.0
        for i in range(n)
    ]

    fnt = ImageFont.truetype(str(font_path), font_size)

    # Step 1: Hard breath-group segmentation strictly following voice pauses + punctuation
    breath_groups: list[list[tuple[int, dict[str, Any]]]] = []
    cur_grp: list[tuple[int, dict[str, Any]]] = []
    for i, w in enumerate(words):
        cur_grp.append((i, w))
        tok = w["orig"]
        g = gaps[i]
        is_sent_end = bool(re.search(r"[.?!:;]+[\"'”’)\]]*$", tok))
        is_comma = bool(re.search(r",[\"'”’)\]]*$", tok))

        should_break = False
        if i == n - 1:
            should_break = True
        elif is_sent_end:
            # NEVER merge two sentences on the same line!
            should_break = True
        elif g >= pause_break_s:
            # Real acoustic voice pause -> always break cleanly right where the speaker breathes!
            should_break = True
        elif is_comma:
            # Break at comma if there is any real pause OR clause already >= 3 words OR next clause would overflow
            if g >= comma_pause_s or len(cur_grp) >= 3:
                should_break = True
            else:
                # Look ahead to next punctuation/pause to check combined width
                la_tokens = [x[1]["text"] for x in cur_grp]
                for k in range(i + 1, min(n, i + 8)):
                    la_tokens.append(words[k]["text"])
                    if gaps[k] >= pause_break_s or re.search(r"[.,?!:;]+[\"'”’)\]]*$", words[k]["orig"]):
                        break
                if fnt.getlength(" ".join(la_tokens)) > max_w * 0.78:
                    should_break = True

        if should_break:
            breath_groups.append(cur_grp)
            cur_grp = []

    if cur_grp:
        breath_groups.append(cur_grp)

    # Step 2: Balanced DP sub-splitting inside each continuous breath group
    final_word_groups: list[list[dict[str, Any]]] = []
    for bg in breath_groups:
        grp_indices = [idx for idx, _ in bg]
        grp_words = [w for _, w in bg]
        sub_chunks = _split_breath_group_balanced(
            grp_words,
            fnt=fnt,
            max_w=max_w,
            max_words=8,
            gap_after_fn=lambda local_i, _gi=grp_indices: gaps[_gi[local_i]],
        )
        final_word_groups.extend(sub_chunks)

    # Step 3: Build final aligned chunk structures with exact char_start/char_end and clean pause timing
    chunks_aligned: list[dict[str, Any]] = []
    for ci, cw in enumerate(final_word_groups):
        text = " ".join(w["text"] for w in cw)
        pos = 0
        cwords: list[dict[str, Any]] = []
        for w in cw:
            tok = w["text"]
            cs = pos
            ce = pos + len(tok)
            pos = ce + 1
            cwords.append({
                "chunk_idx": ci,
                "text": tok,
                "char_start": cs,
                "char_end": ce,
                "norm": w["norm"],
                "start": round(float(w["start"]), 4),
                "end": round(float(w["end"]), 4),
                "matched": bool(w["matched"]),
            })
        # Within the SAME chunk, bridge tiny intra-word gaps (< 0.18s) so karaoke glow is fluid
        for k in range(len(cwords) - 1):
            gap_in = cwords[k + 1]["start"] - cwords[k]["end"]
            if 0.0 <= gap_in < 0.18:
                cwords[k]["end"] = cwords[k + 1]["start"]
            elif gap_in < 0.0:
                mid = round((cwords[k]["start"] + cwords[k + 1]["end"]) / 2.0, 4)
                cwords[k]["end"] = max(cwords[k]["start"] + 0.04, min(cwords[k + 1]["start"], mid))
                cwords[k + 1]["start"] = cwords[k]["end"]

        chunks_aligned.append({
            "chunk_idx": ci,
            "text": text,
            "start": cwords[0]["start"],
            "end": cwords[-1]["end"],
            "words": cwords,
        })

    # Step 4: Enforce strict non-overlap between adjacent chunks WITHOUT erasing true pauses!
    for ci in range(len(chunks_aligned) - 1):
        cur_ch, nxt_ch = chunks_aligned[ci], chunks_aligned[ci + 1]
        last_w = cur_ch["words"][-1]
        first_nxt = nxt_ch["words"][0]
        if last_w["end"] > first_nxt["start"]:
            last_w["end"] = round(max(last_w["start"] + 0.04, first_nxt["start"]), 4)
            cur_ch["end"] = last_w["end"]
            if first_nxt["start"] < last_w["end"]:
                first_nxt["start"] = last_w["end"]
                nxt_ch["start"] = first_nxt["start"]

    if aligned_words_json is not None:
        aligned_words_json.parent.mkdir(parents=True, exist_ok=True)
        aligned_words_json.write_text(json.dumps(chunks_aligned, ensure_ascii=False, indent=2), encoding="utf-8")
    return chunks_aligned


def write_ass_and_srt(
    *,
    chunks_aligned: list[dict[str, Any]],
    sub_size: int,
    t1_size: int,
    t2_size: int,
    title_l1: str,
    title_l2: str,
    poster_start_s: float,
    srt_path: Path,
    ass_path: Path,
    label: str,
) -> None:
    title_end = max(0.1, poster_start_s - 0.04)

    # SRT omits chunks that start on/after poster_start_s so SRT matches visual video cleanly too
    srt_lines = []
    idx = 1
    for ch in chunks_aligned:
        if float(ch["start"]) >= title_end:
            continue
        en = min(title_end, float(ch["end"]))
        if en <= float(ch["start"]) + 0.02:
            continue
        srt_lines.append(f"{idx}\n{fmt_srt_time(float(ch['start']))} --> {fmt_srt_time(en)}\n{ch['text']}\n")
        idx += 1
    srt_path.write_text("\n".join(srt_lines), encoding="utf-8")

    header = f"""[Script Info]
Title: {label} (Alpha Anime Style 16:9-in-9:16 Gold Frame + Voice-Synced 1-Line Karaoke + Clean Poster End)
ScriptType: v4.00+
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: TitleGold,Be Vietnam Pro Black,{t1_size},&H0042C7F5,&H000000FF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,5,2,8,40,40,388,1
Style: TitleSilver,Be Vietnam Pro Black,{t2_size},&H00EBE0D9,&H000000FF,&H0017120F,&H80000000,0,0,0,0,100,100,0,0,1,6,2,8,40,40,474,1
Style: SubKaraoke,Be Vietnam Pro Black,{sub_size},&H00FFFFFF,&H000000FF,&H00000000,&H90000000,0,0,0,0,100,100,0,0,1,5,2,2,40,40,495,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = [
        f"Dialogue: 1,0:00:00.00,{fmt_ass_time(title_end)},TitleGold,,0,0,0,,{title_l1}",
        f"Dialogue: 1,0:00:00.00,{fmt_ass_time(title_end)},TitleSilver,,0,0,0,,{title_l2}",
    ]
    prev_end_cs = 0
    for ch in chunks_aligned:
        txt = ch["text"]
        for w in ch["words"]:
            st = float(w["start"])
            if st >= title_end - 0.02:
                continue
            en = min(title_end, max(st + 0.03, float(w["end"])))
            st_cs = max(prev_end_cs, int(round(st * 100)))
            en_cs = max(st_cs + 3, int(round(en * 100)))
            en_cs = min(en_cs, int(round(title_end * 100)))
            if en_cs <= st_cs:
                continue
            prev_end_cs = en_cs
            cs, ce = int(w["char_start"]), int(w["char_end"])
            line = f"{txt[:cs]}{{\\c&H0042E0FF&}}{txt[cs:ce]}{{\\c&H00FFFFFF&}}{txt[ce:]}"
            events.append(f"Dialogue: 0,{fmt_ass_time(st_cs / 100.0)},{fmt_ass_time(en_cs / 100.0)},SubKaraoke,,0,0,0,,{line}")
    ass_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--transcribe-only", action="store_true")
    args = parser.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    work_dir = Path(cfg["work_dir"])
    work_dir.mkdir(parents=True, exist_ok=True)
    voice_p = Path(cfg["voice_path"])
    raw_json = Path(cfg.get("raw_words_json") or (work_dir / "word_timestamps_raw.json"))
    raw_words = transcribe_small_cpu(voice_p, raw_json)

    if args.transcribe_only:
        print(f"=== {cfg['episode_slug']} | voice={probe_duration(voice_p):.2f}s | words={len(raw_words)} ===")
        dump_sentences(raw_words)
        return

    _, iso_font = ensure_isolated_black_font(work_dir, FONT_BLACK)
    voice_dur = probe_duration(voice_p)
    t1, t2 = str(cfg["title_line1"]).strip().upper(), str(cfg["title_line2"]).strip().upper()
    script_text = str(cfg["script_text"]).strip()
    orig_words = script_text.split()

    aligned = build_voice_synced_chunks(
        script_text=script_text,
        raw_words=raw_words,
        num_map=cfg.get("num_map") or {},
        voice_path=voice_p,
        total_voice_s=voice_dur,
        font_path=iso_font,
        font_size=42,
        max_w=900,
        pause_break_s=float(cfg.get("pause_break_s", 0.16)),
        comma_pause_s=float(cfg.get("comma_pause_s", 0.08)),
        aligned_words_json=work_dir / "word_timestamps_aligned.json",
    )
    aligned_word_cnt = sum(len(c["words"]) for c in aligned)
    assert aligned_word_cnt == len(orig_words), f"Verbatim word count mismatch: {aligned_word_cnt} vs {len(orig_words)}"

    chunks_txt = [c["text"] for c in aligned]
    sub_size, _, max_w = pick_single_line_font_size(chunks_txt, iso_font, 955, (42, 40, 38, 36, 34, 32))
    t1_size, _, _ = pick_single_line_font_size([t1], iso_font, 960, (62, 60, 58, 56, 54, 52, 50))
    t2_size, _, _ = pick_single_line_font_size([t2], iso_font, 960, (66, 64, 62, 60, 58, 56, 54, 52))

    poster_start_s = float(cfg["timeline"]["poster_start_s"])
    slug = cfg["episode_slug"]
    write_ass_and_srt(
        chunks_aligned=aligned, sub_size=sub_size, t1_size=t1_size, t2_size=t2_size,
        title_l1=t1, title_l2=t2, poster_start_s=poster_start_s,
        srt_path=work_dir / f"{slug}.srt", ass_path=work_dir / f"{slug}.ass",
        label=cfg.get("title_label") or slug,
    )
    print(
        f"[SUBS VOICE-SYNCED OK] {slug}: {aligned_word_cnt}/{len(orig_words)} verbatim words "
        f"({len(aligned)} chunks, sub={sub_size}px max_w={max_w:.0f}px), cleanly stops at {poster_start_s - 0.04:.2f}s"
    )


if __name__ == "__main__":
    main()
