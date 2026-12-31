"""Data-driven 0-credit 1080p 16:9 book & poster renderer for alpha-anime-style:
- True physical-proportion 3D books (default 16x24cm) with real dewarped spines from mockup PNGs.
- Auto-centered PDF pages (100% symmetrical left-right margins from true ink bbox) using ONLY clean
  luminous yellow highlighter (no mixed underline clutter), running continuously across 2-3 phrases/page.
- Single-frame Thuat Doc Tam style Obsidian Gold Dynamic Poster (outer antique-gold border ONLY, no inner box).
"""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import time
from pathlib import Path
from typing import Any, Callable

import cv2
import numpy as np
import pymupdf
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT_BLACK = r"C:\Windows\Fonts\BeVietnamPro-Black.ttf"
FONT_BOLD = r"C:\Windows\Fonts\BeVietnamPro-Bold.ttf"
if not os.path.exists(FONT_BOLD):
    FONT_BOLD = FONT_BLACK

W, H = 1920, 1080
FPS = 30
BORDER_GOLD = (205, 166, 76)


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def ease_in_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 4 * t * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2


def add_gold_border(img: Image.Image) -> Image.Image:
    """Single continuous outer antique-gold double border matching all 16:9 clips."""
    d = ImageDraw.Draw(img, "RGBA")
    w, h = img.size
    d.rectangle([0, 0, w - 1, h - 1], outline=(*BORDER_GOLD, 255), width=9)
    d.rectangle([9, 9, w - 10, h - 10], outline=(74, 55, 24, 191), width=2)
    return img


def draw_centered_text(draw, text, font, cx, y, fill, stroke_w=0, stroke_fill=None):
    tw = font.getlength(text)
    draw.text((cx - tw / 2, y), text, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=stroke_fill)


def find_spine_quad(mockup_path: Path, spine_color: str = "yellow") -> list[tuple[float, float]]:
    """Auto-detect the exact spine quad on the left side of a 3D mockup PNG."""
    im = Image.open(mockup_path).convert("RGBA")
    arr = np.array(im)
    alpha = arr[:, :, 3] > 180
    rgb = arr[:, :, :3].astype(np.float32)

    if spine_color == "blue":
        is_spine = alpha & (rgb[:, :, 2] > 155) & (rgb[:, :, 0] < 150)
    elif spine_color == "yellow":
        is_spine = alpha & (rgb[:, :, 0] > 170) & (rgb[:, :, 1] > 130) & (rgb[:, :, 2] < 95)
    else:
        # Generic fallback: leftmost 7% strip of alpha bbox
        bb = im.getbbox() or (0, 0, im.width, im.height)
        x0, y0, x1, y1 = bb
        sw = max(30, int((x1 - x0) * 0.07))
        return [(x0 + 2, y0 + 8), (x0 + sw, y0 + 4), (x0 + sw, y1 - 4), (x0 + 2, y1 - 8)]

    ys_all = np.where(is_spine.any(axis=1))[0]
    y_min, y_max = int(ys_all[0]), int(ys_all[-1])
    sample_ys = np.linspace(y_min + int((y_max - y_min) * 0.12), y_max - int((y_max - y_min) * 0.12), 40).astype(int)
    left_pts, right_pts = [], []
    for y in sample_ys:
        xs_a = np.where(alpha[y])[0]
        xs_s = np.where(is_spine[y])[0]
        if len(xs_a) > 10 and len(xs_s) > 20:
            lx = int(xs_a[0])
            cand = xs_s[xs_s < lx + 160]
            if len(cand) > 10:
                left_pts.append((y, lx))
                right_pts.append((y, int(cand[-1])))

    ml, bl = np.polyfit([p[0] for p in left_pts], [p[1] for p in left_pts], 1)
    mr, br = np.polyfit([p[0] for p in right_pts], [p[1] for p in right_pts], 1)

    def edge_y(m, b, inset_x: int):
        ys = [y for y in range(im.height) if 0 <= int(round(m * y + b)) + inset_x < im.width and alpha[y, int(round(m * y + b)) + inset_x]]
        return ys[0], ys[-1]

    ly_t, ly_b = edge_y(ml, bl, +4)
    ry_t, ry_b = edge_y(mr, br, -4)
    return [
        (float(ml * ly_t + bl + 2), float(ly_t + 4)),
        (float(mr * ry_t + br - 2), float(ry_t + 4)),
        (float(mr * ry_b + br - 2), float(ry_b - 4)),
        (float(ml * ly_b + bl + 2), float(ly_b - 4)),
    ]


def dewarp_spine(mockup_path: Path, spine_color: str = "yellow", out_w: int = 120, out_h: int = 1200) -> Image.Image:
    quad = find_spine_quad(mockup_path, spine_color=spine_color)
    arr = np.array(Image.open(mockup_path).convert("RGB"), dtype=np.uint8)
    m = cv2.getPerspectiveTransform(
        np.float32(quad),
        np.float32([[0, 0], [out_w - 1, 0], [out_w - 1, out_h - 1], [0, out_h - 1]]),
    )
    return Image.fromarray(cv2.warpPerspective(arr, m, (out_w, out_h), flags=cv2.INTER_CUBIC), mode="RGB")


def build_true_scale_3d_book(
    cover_path: Path,
    spine_img: Image.Image | None,
    *,
    width_cm: float = 16.0,
    height_cm: float = 24.0,
    yaw_deg: float = 20.0,
    cover_h: int = 960,
    thickness_cm: float = 2.4,
    edge_tint: tuple[int, int, int] = (238, 232, 220),
) -> Image.Image:
    src = Image.open(cover_path).convert("RGBA")
    bb = src.getbbox()
    if bb:
        src = src.crop(bb)
    rgb = Image.alpha_composite(Image.new("RGBA", src.size, (255, 255, 255, 255)), src).convert("RGB")
    px_per_cm = cover_h / height_cm
    real_w = width_cm * px_per_cm
    real_thick = thickness_cm * px_per_cm
    front = rgb.resize((int(round(real_w)), cover_h), Image.Resampling.LANCZOS)

    fw, fh = front.size
    xn = np.linspace(0.0, 1.0, fw, dtype=np.float32)
    yn = np.linspace(0.0, 1.0, fh, dtype=np.float32)
    crease = np.exp(-((xn - 0.022) / 0.008) ** 2) * 0.14
    ridge = np.exp(-((xn - 0.034) / 0.010) ** 2) * 0.04
    shade = 1.01 - 0.032 * yn[:, None] - (0.035 * xn[None, :] if yaw_deg >= 0 else 0.035 * (1 - xn[None, :])) - crease[None, :] + ridge[None, :]
    front = Image.fromarray(np.clip(np.array(front, dtype=np.float32) * shade[:, :, None], 0, 255).astype(np.uint8))

    if abs(yaw_deg) < 0.5:
        b = front.convert("RGBA")
        ImageDraw.Draw(b).rectangle([0, 0, b.width - 1, b.height - 1], outline=(160, 150, 132, 200), width=2)
        return b

    ang = math.radians(abs(yaw_deg))
    proj_front_w = max(40, int(round(real_w * math.cos(ang))))
    proj_side_w = max(14, int(round(real_thick * math.sin(ang) * 1.48)))
    pad = 36
    tilt_y = cover_h * 0.024 * math.sin(ang) / max(0.25, math.sin(math.radians(20)))
    side_drop = cover_h * 0.014 * math.sin(ang) / max(0.25, math.sin(math.radians(20)))
    total_w = proj_front_w + proj_side_w + pad * 2 + 12
    total_h = cover_h + pad * 2

    def warp_quad(src_rgb: Image.Image, dst_pts):
        sw, sh = src_rgb.size
        src_rgba = np.dstack([np.array(src_rgb, dtype=np.uint8), np.full((sh, sw), 255, dtype=np.uint8)])
        m = cv2.getPerspectiveTransform(np.float32([[0, 0], [sw - 1, 0], [sw - 1, sh - 1], [0, sh - 1]]), np.float32(dst_pts))
        warped = cv2.warpPerspective(src_rgba, m, (total_w, total_h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
        return Image.fromarray(warped, mode="RGBA")

    canvas = Image.new("RGBA", (total_w, total_h), (0, 0, 0, 0))
    if yaw_deg >= 0:
        assert spine_img is not None
        sp = spine_img.resize((max(20, proj_side_w), cover_h), Image.Resampling.LANCZOS)
        sx = np.linspace(0.0, 1.0, sp.width, dtype=np.float32)
        sp = Image.fromarray(np.clip(np.array(sp, dtype=np.float32) * (0.80 + 0.22 * np.sin(sx * math.pi))[None, :, None], 0, 255).astype(np.uint8))
        sp_pts = [(pad, pad + side_drop), (pad + proj_side_w, pad), (pad + proj_side_w, pad + cover_h), (pad, pad + cover_h - side_drop * 0.7)]
        fr_pts = [(pad + proj_side_w - 1, pad), (pad + proj_side_w + proj_front_w, pad + tilt_y), (pad + proj_side_w + proj_front_w, pad + cover_h - tilt_y * 0.9), (pad + proj_side_w - 1, pad + cover_h)]
        canvas = Image.alpha_composite(canvas, warp_quad(sp, sp_pts))
        canvas = Image.alpha_composite(canvas, warp_quad(front, fr_pts))
    else:
        pg_w = max(24, proj_side_w)
        pages = Image.new("RGB", (pg_w, cover_h), edge_tint)
        pd = ImageDraw.Draw(pages)
        for px in range(2, pg_w - 3, 2):
            v = int(224 + 14 * math.sin(px * 1.7))
            pd.line([(px, 0), (px, cover_h)], fill=(v, v - 4, v - 9), width=1)
        pd.rectangle([pg_w - 4, 0, pg_w - 1, cover_h], fill=(220, 215, 205))
        px_n = np.linspace(0.0, 1.0, pg_w, dtype=np.float32)
        pages = Image.fromarray(np.clip(np.array(pages, dtype=np.float32) * (0.78 + 0.20 * np.sin(px_n * math.pi))[None, :, None], 0, 255).astype(np.uint8))
        fr_pts = [(pad, pad + tilt_y), (pad + proj_front_w, pad), (pad + proj_front_w, pad + cover_h), (pad, pad + cover_h - tilt_y * 0.9)]
        pg_pts = [(pad + proj_front_w - 1, pad + 3), (pad + proj_front_w + proj_side_w, pad + side_drop + 3), (pad + proj_front_w + proj_side_w, pad + cover_h - side_drop * 0.7 - 3), (pad + proj_front_w - 1, pad + cover_h - 3)]
        canvas = Image.alpha_composite(canvas, warp_quad(pages, pg_pts))
        canvas = Image.alpha_composite(canvas, warp_quad(front, fr_pts))

    bb = canvas.getbbox()
    return canvas.crop(bb) if bb else canvas


def make_motes(count: int = 38, seed: int = 23) -> list[tuple[float, ...]]:
    rng = np.random.default_rng(seed)
    return [
        (float(rng.uniform(80, W - 80)), float(rng.uniform(60, H - 80)), float(rng.uniform(2.0, 5.0)), float(rng.uniform(16.0, 38.0)), float(rng.uniform(0.0, 6.28)))
        for _ in range(count)
    ]


def draw_motes_rgba(canvas: Image.Image, motes: list[tuple[float, ...]], t: float) -> None:
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for bx, by, r, spd, ph in motes:
        x = bx + math.sin(t * 0.9 + ph) * 16.0
        y = 50 + ((by - 50 - t * spd) % (H - 120))
        pulse = 0.55 + 0.45 * math.sin(t * 2.3 + ph)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 224, 130, int(110 * pulse)))
    canvas.alpha_composite(ov)


def paste_book_anim(canvas: Image.Image, bk: Image.Image, cx: float, by: float, target_h: float, *, alpha: float = 1.0, sheen_prog: float | None = None, rim_color=None, reflect: bool = True) -> None:
    if alpha <= 0.01 or target_h <= 10:
        return
    sc = target_h / bk.height
    nw, nh = max(1, int(round(bk.width * sc))), max(1, int(round(bk.height * sc)))
    b = bk.resize((nw, nh), Image.Resampling.LANCZOS)

    if sheen_prog is not None and 0.0 <= sheen_prog <= 1.0:
        sx = int(-nw * 0.35 + (nw * 1.7) * sheen_prog)
        sheen = Image.new("RGBA", (nw, nh), (0, 0, 0, 0))
        ImageDraw.Draw(sheen).polygon([(sx - 55, 0), (sx + 40, 0), (sx - 75, nh), (sx - 170, nh)], fill=(255, 244, 196, 56))
        sheen = sheen.filter(ImageFilter.GaussianBlur(16))
        sa = Image.fromarray((np.array(sheen.split()[3], dtype=np.float32) * (np.array(b.split()[3], dtype=np.float32) / 255.0)).astype(np.uint8))
        sheen.putalpha(sa)
        b = Image.alpha_composite(b, sheen)

    if alpha < 0.999:
        r, g, bl, a = b.split()
        b = Image.merge("RGBA", (r, g, bl, a.point(lambda v: int(v * alpha))))

    x0, y0 = int(round(cx - b.width / 2)), int(round(by - b.height))
    if reflect:
        ref = b.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        ra = np.array(ref.split()[3], dtype=np.float32)
        fade = np.linspace(0.22 * alpha, 0.0, ref.height, dtype=np.float32)[:, None] ** 1.6
        ref.putalpha(Image.fromarray(np.clip(ra * fade, 0, 255).astype(np.uint8)))
        ref = ref.crop((0, 0, ref.width, min(ref.height, 115))).filter(ImageFilter.GaussianBlur(2.5))
        canvas.alpha_composite(ref, (x0, int(by) - 4))

    sw, sh = int(b.width * 0.94), max(20, int(target_h * 0.062))
    shl = Image.new("RGBA", (sw + 70, sh + 44), (0, 0, 0, 0))
    ImageDraw.Draw(shl).ellipse([35, 22, 35 + sw, 22 + sh], fill=(0, 0, 0, int(205 * alpha)))
    canvas.alpha_composite(shl.filter(ImageFilter.GaussianBlur(15)), (int(cx - shl.width / 2), int(by - shl.height * 0.52)))

    if rim_color:
        glow = Image.new("RGBA", (b.width + 50, b.height + 50), (0, 0, 0, 0))
        solid = Image.new("RGBA", b.size, (*rim_color, int(120 * alpha)))
        solid.putalpha(b.split()[3].point(lambda v: int(v * 0.34 * alpha)))
        glow.alpha_composite(solid, (25, 25))
        canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(16)), (x0 - 25, y0 - 25))

    canvas.alpha_composite(b, (x0, y0))


def write_mp4(out_path: Path, dur_s: float, frame_fn: Callable[[float, float], Image.Image]) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    n_frames = max(1, int(round(dur_s * FPS)))
    proc = subprocess.Popen(
        [
            "ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-c:v", "libx264", "-preset", "medium", "-crf", "17",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_path),
        ],
        stdin=subprocess.PIPE,
    )
    assert proc.stdin is not None
    try:
        for i in range(n_frames):
            img = frame_fn(i / FPS, dur_s)
            add_gold_border(img)
            proc.stdin.write(img.tobytes())
    finally:
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError(f"FFmpeg writer failed for {out_path}")


def make_obsidian_stage_clean(seed: int = 22) -> Image.Image:
    """Obsidian Gold Spotlight stage WITHOUT any inner rectangle frame (single outer gold border only)."""
    y_grid, x_grid = np.mgrid[0:H, 0:W].astype(np.float32)
    xn, yn = x_grid / W, y_grid / H
    rng = np.random.default_rng(seed)
    dx = (xn - 0.5) / (0.18 + 0.54 * yn)
    spot = np.exp(-(dx ** 2) * 1.75) * np.exp(-((yn - 0.45) / 0.65) ** 2)
    r = 8 + 94 * spot + rng.normal(0, 1.3, (H, W))
    g = 10 + 70 * spot + rng.normal(0, 1.3, (H, W))
    b = 14 + 34 * spot + rng.normal(0, 1.3, (H, W))
    bg = Image.fromarray(np.clip(np.stack([r, g, b], -1), 0, 255).astype(np.uint8)).convert("RGBA")

    geo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(geo)
    gd.ellipse([W // 2 - 395, 540 - 395, W // 2 + 395, 540 + 395], outline=(225, 185, 92, 34), width=2)
    gd.ellipse([W // 2 - 445, 540 - 445, W // 2 + 445, 540 + 445], outline=(225, 185, 92, 20), width=1)
    for _ in range(60):
        mx, my = int(rng.integers(240, W - 240)), int(rng.integers(120, 860))
        mr = int(rng.integers(2, 5))
        gd.ellipse([mx - mr, my - mr, mx + mr, my + mr], fill=(255, 224, 134, int(rng.integers(55, 165))))
    bg = Image.alpha_composite(bg, geo)

    fl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fl)
    fd.rectangle([0, 822, W, H], fill=(10, 11, 15, 238))
    fd.line([(160, 822), (W - 160, 822)], fill=(216, 174, 78, 185), width=3)
    return Image.alpha_composite(bg, fl)


def render_dynamic_poster(books: list[Image.Image], book_cfg: dict[str, Any], out_mp4: Path, dur_s: float = 4.5) -> None:
    stage_base = make_obsidian_stage_clean(22)
    motes = make_motes(46, seed=99)
    f_pill = ImageFont.truetype(FONT_BLACK, 22)
    f_h1 = ImageFont.truetype(FONT_BLACK, 58)
    f_sub = ImageFont.truetype(FONT_BOLD, 24)
    f_btn = ImageFont.truetype(FONT_BLACK, 36)

    pill_txt = str(book_cfg.get("poster_pill") or "COMBO 3 CUỐN • ƯU ĐÃI ĐỘC QUYỀN")
    h1_txt = str(book_cfg.get("poster_headline") or "BỘ SÁCH ALPHA BOOKS")
    sub_txt = str(book_cfg.get("poster_subtitle") or "")
    btn_txt = str(book_cfg.get("poster_button") or "ĐẶT TRỌN BỘ NGAY")

    def frame_fn(t: float, dur: float) -> Image.Image:
        canvas = stage_base.copy()
        draw_motes_rgba(canvas, motes, t + 4.0)
        p_hdr = ease_out_cubic(t / 0.45)
        p_mid = ease_out_cubic(max(0.0, t - 0.12) / 0.55)
        p_side = ease_out_cubic(max(0.0, t - 0.25) / 0.55)
        zoom = 1.0 + 0.032 * ease_in_out_cubic(t / dur)
        sheen = (t - 0.55) / 1.4

        book_h, by = 530.0 * zoom, 856.0
        if len(books) >= 3:
            paste_book_anim(canvas, books[0], 555.0 - (1 - p_side) * 45, by + (1 - p_side) * 28, book_h, alpha=p_side, sheen_prog=sheen - 0.12, rim_color=(212, 174, 82))
            paste_book_anim(canvas, books[2], 1365.0 + (1 - p_side) * 45, by + (1 - p_side) * 28, book_h, alpha=p_side, sheen_prog=sheen + 0.12, rim_color=(212, 174, 82))
            paste_book_anim(canvas, books[1], 960.0, by + 10 + (1 - p_mid) * 34, book_h + 12.0, alpha=p_mid, sheen_prog=sheen, rim_color=(250, 212, 110))
        elif len(books) == 2:
            paste_book_anim(canvas, books[0], 710.0, by + (1 - p_side) * 28, book_h + 25, alpha=p_side, sheen_prog=sheen - 0.1, rim_color=(235, 192, 92))
            paste_book_anim(canvas, books[1], 1210.0, by + (1 - p_side) * 28, book_h + 25, alpha=p_side, sheen_prog=sheen + 0.1, rim_color=(235, 192, 92))
        else:
            paste_book_anim(canvas, books[0], 960.0, by + (1 - p_mid) * 30, book_h + 45, alpha=p_mid, sheen_prog=sheen, rim_color=(250, 212, 110))

        if p_hdr > 0.02:
            ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(ov)
            a, dy = int(255 * p_hdr), int((1 - p_hdr) * -18)
            d.rounded_rectangle([W // 2 - 235, 44 + dy, W // 2 + 235, 84 + dy], radius=20, fill=(24, 20, 14, int(235 * p_hdr)), outline=(235, 192, 88, int(225 * p_hdr)), width=2)
            draw_centered_text(d, pill_txt, f_pill, W // 2, 51 + dy, (245, 208, 108, a))
            draw_centered_text(d, h1_txt, f_h1, W // 2, 98 + dy, (248, 244, 234, a), stroke_w=5, stroke_fill=(12, 10, 6, a))
            d.line([(W // 2 - 300, 180 + dy), (W // 2 + 300, 180 + dy)], fill=(216, 174, 78, int(175 * p_hdr)), width=2)
            if sub_txt:
                draw_centered_text(d, sub_txt, f_sub, W // 2, 198 + dy, (235, 198, 102, a))
            canvas.alpha_composite(ov)

        p_btn = ease_out_cubic(max(0.0, t - 0.55) / 0.45)
        if p_btn > 0.02:
            pulse = 1.0 + 0.028 * math.sin(max(0.0, t - 0.8) * 5.8)
            bw, bh = int(round(470 * pulse)), int(round(82 * pulse))
            bx0, by0 = W // 2 - bw // 2, 967 - bh // 2
            bx1, by1 = bx0 + bw, by0 + bh
            gl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(gl).rounded_rectangle([bx0 - 8, by0 - 6, bx1 + 8, by1 + 6], radius=18, fill=(245, 202, 86, int(75 * p_btn)))
            canvas.alpha_composite(gl.filter(ImageFilter.GaussianBlur(14)))
            bov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            bd = ImageDraw.Draw(bov)
            a = int(255 * p_btn)
            bd.rounded_rectangle([bx0, by0, bx1, by1], radius=14, fill=(18, 18, 22, int(245 * p_btn)), outline=(245, 202, 86, a), width=4)
            bsheen = ((t - 0.9) % 1.6) / 0.9
            if 0.0 <= bsheen <= 1.0:
                sx = bx0 - 40 + int((bw + 80) * bsheen)
                sl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                ImageDraw.Draw(sl).polygon([(sx - 24, by0 + 4), (sx + 24, by0 + 4), (sx - 10, by1 - 4), (sx - 58, by1 - 4)], fill=(255, 238, 170, int(70 * p_btn)))
                bov.alpha_composite(sl.filter(ImageFilter.GaussianBlur(6)))
            draw_centered_text(bd, btn_txt, f_btn, W // 2, by0 + (bh - 42) // 2, (245, 202, 86, a))
            canvas.alpha_composite(bov)
        return canvas.convert("RGB")

    write_mp4(out_mp4, dur_s, frame_fn)


def render_mockup_showcase(books: list[Image.Image], book_cfg: dict[str, Any], out_mp4: Path, dur_s: float) -> None:
    y_grid, x_grid = np.mgrid[0:H, 0:W].astype(np.float32)
    xn, yn = x_grid / W, y_grid / H
    rng = np.random.default_rng(77)
    glow = np.exp(-(((xn - 0.5) / 0.56) ** 2 + ((yn - 0.44) / 0.52) ** 2) * 1.35)
    bg = Image.fromarray(np.clip(np.stack([22 + 88 * glow + rng.normal(0, 1.3, (H, W)), 15 + 56 * glow + rng.normal(0, 1.3, (H, W)), 11 + 24 * glow + rng.normal(0, 1.3, (H, W))], -1), 0, 255).astype(np.uint8)).convert("RGBA")
    bokeh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bokeh)
    for _ in range(22):
        bx, by_ = int(rng.integers(80, W - 80)), int(rng.integers(80, int(H * 0.72)))
        br = int(rng.integers(40, 120))
        bd.ellipse([bx - br, by_ - br, bx + br, by_ + br], fill=(255, 206, 110, int(rng.integers(14, 32))))
    bg = Image.alpha_composite(bg, bokeh.filter(ImageFilter.GaussianBlur(30)))
    fl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fl)
    fd.rectangle([0, 845, W, H], fill=(32, 20, 13, 232))
    fd.line([(0, 845), (W, 845)], fill=(*BORDER_GOLD, 165), width=3)
    stage = Image.alpha_composite(bg, fl)

    motes = make_motes(34, seed=41)
    f_h1 = ImageFont.truetype(FONT_BLACK, 52)
    f_sub = ImageFont.truetype(FONT_BOLD, 26)
    h1_txt = str(book_cfg.get("mockup_headline") or "BỘ SÁCH ALPHA BOOKS")
    sub_txt = str(book_cfg.get("mockup_subtitle") or "")

    def frame_fn(t: float, dur: float) -> Image.Image:
        canvas = stage.copy()
        draw_motes_rgba(canvas, motes, t + 1.0)
        p = ease_out_cubic(t / 0.55)
        zh = 1.0 + 0.036 * ease_in_out_cubic(t / dur)
        sh = (t - 0.5) / 2.2
        book_h, by = 600.0 * zh, 935.0
        if len(books) >= 3:
            paste_book_anim(canvas, books[0], 515.0, by + (1 - p) * 35, book_h, alpha=p, sheen_prog=sh - 0.14, rim_color=(235, 192, 92))
            paste_book_anim(canvas, books[2], 1405.0, by + (1 - p) * 35, book_h, alpha=p, sheen_prog=sh + 0.14, rim_color=(235, 192, 92))
            paste_book_anim(canvas, books[1], 960.0, by + 12 + (1 - p) * 42, book_h + 16.0, alpha=p, sheen_prog=sh, rim_color=(255, 224, 125))
        elif len(books) == 2:
            paste_book_anim(canvas, books[0], 700.0, by + (1 - p) * 35, book_h + 25, alpha=p, sheen_prog=sh - 0.1, rim_color=(235, 192, 92))
            paste_book_anim(canvas, books[1], 1220.0, by + (1 - p) * 35, book_h + 25, alpha=p, sheen_prog=sh + 0.1, rim_color=(235, 192, 92))
        else:
            paste_book_anim(canvas, books[0], 960.0, by + (1 - p) * 35, book_h + 45, alpha=p, sheen_prog=sh, rim_color=(255, 224, 125))
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        a = int(255 * p)
        draw_centered_text(d, h1_txt, f_h1, W // 2, 62, (248, 212, 102, a), stroke_w=5, stroke_fill=(20, 12, 6, a))
        if sub_txt:
            draw_centered_text(d, sub_txt, f_sub, W // 2, 142, (238, 234, 224, a))
        canvas.alpha_composite(ov)
        return canvas.convert("RGB")

    write_mp4(out_mp4, dur_s, frame_fn)


def _norm_tok(s: str) -> str:
    return "".join(ch for ch in s.lower() if ch.isalnum())


def _find_rects(page: pymupdf.Page, phrase: str, scale: float, ox: float, oy: float) -> list[tuple[float, float, float, float]]:
    rects = page.search_for(phrase)
    if not rects:
        words = page.get_text("words")
        q_toks = [_norm_tok(t) for t in phrase.split() if _norm_tok(t)]
        w_toks = [_norm_tok(w[4]) for w in words]
        for i in range(len(w_toks) - len(q_toks) + 1):
            if all(w_toks[i + k] == q_toks[k] or w_toks[i + k].startswith(q_toks[k]) for k in range(len(q_toks))):
                mws = words[i : i + len(q_toks)]
                lines: dict[tuple[int, int], list[float]] = {}
                for w in mws:
                    key = (w[5], w[6])
                    if key not in lines:
                        lines[key] = [w[0], w[1], w[2], w[3]]
                    else:
                        lines[key][0] = min(lines[key][0], w[0])
                        lines[key][1] = min(lines[key][1], w[1])
                        lines[key][2] = max(lines[key][2], w[2])
                        lines[key][3] = max(lines[key][3], w[3])
                rects = [pymupdf.Rect(*b) for b in lines.values()]
                break
    return [(r.x0 * scale - ox, r.y0 * scale - oy, r.x1 * scale - ox, r.y1 * scale - oy) for r in rects]


def prepare_centered_pdf_asset(spec: dict[str, Any], docs: dict[str, pymupdf.Document], pdf_map: dict[str, Path]) -> dict[str, Any]:
    vol = spec["vol"]
    if vol not in docs:
        docs[vol] = pymupdf.open(str(pdf_map[vol]))
    page = docs[vol][int(spec["page"]) - 1]
    scale = 4.0
    pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
    raw = np.array(Image.frombytes("RGB", [pix.width, pix.height], pix.samples), dtype=np.uint8)

    # Auto-center horizontally based on true ink/text bbox -> 100% symmetric left & right margins!
    blocks = [b for b in page.get_text("blocks") if b[4].strip()]
    tx0 = min(b[0] for b in blocks) * scale
    tx1 = max(b[2] for b in blocks) * scale
    ty0 = min(b[1] for b in blocks) * scale
    ty1 = max(b[3] for b in blocks) * scale
    text_w = tx1 - tx0
    pad_x = max(72.0, text_w * 0.13)
    cx = (tx0 + tx1) / 2.0
    cw = int(round(text_w + pad_x * 2))
    cy0 = max(0, int(round(ty0 - 55)))
    cy1 = min(raw.shape[0], int(round(ty1 + 55)))
    ch = cy1 - cy0
    crop_x0 = int(round(cx - cw / 2.0))

    canvas_arr = np.full((ch, cw, 3), 255, dtype=np.uint8)
    src_x0, src_x1 = max(0, crop_x0), min(raw.shape[1], crop_x0 + cw)
    dst_x0 = src_x0 - crop_x0
    canvas_arr[:, dst_x0 : dst_x0 + (src_x1 - src_x0)] = raw[cy0:cy1, src_x0:src_x1]

    arr = canvas_arr.astype(np.float32) * np.array([251 / 255.0, 246 / 255.0, 234 / 255.0], dtype=np.float32)
    xn = np.linspace(0.0, 1.0, cw, dtype=np.float32)
    edge = np.clip((0.035 - xn) / 0.035, 0, 1) ** 1.5 + np.clip((xn - 0.965) / 0.035, 0, 1) ** 1.5
    page_arr = np.clip(arr * (1.0 - 0.07 * edge)[None, :, None], 0, 255).astype(np.float32)

    # YELLOW-ONLY clean highlight annotations (zero visual clutter!)
    anns = []
    for h in spec.get("highlights") or []:
        rects = _find_rects(page, h["phrase"], scale, crop_x0, cy0)
        if not rects:
            print(f"  [WARN] Phrase NOT FOUND on {vol} p.{spec['page']}: {h['phrase']!r}", flush=True)
        anns.append({"rects": rects, "t0": float(h.get("t0", 0.15)), "t1": float(h.get("t1", 1.2))})

    return {
        "page_arr": page_arr, "cw": cw, "ch": ch, "anns": anns,
        "badge": str(spec.get("badge") or ""), "cy_norm": float(spec.get("cy_norm", 0.40)),
        "dur_s": float(spec.get("dur_s", 3.2)),
    }


def render_pdf_sequence(pdf_specs: list[dict[str, Any]], pdf_map: dict[str, Path], total_dur: float, out_mp4: Path, seed: int = 17) -> None:
    docs: dict[str, pymupdf.Document] = {}
    try:
        assets = [prepare_centered_pdf_asset(p, docs, pdf_map) for p in pdf_specs]
    finally:
        for d in docs.values():
            d.close()

    raw_sum = sum(a["dur_s"] for a in assets) or 1.0
    scale_t = total_dur / raw_sum
    bounds, cur = [], 0.0
    for a in assets:
        seg = a["dur_s"] * scale_t
        bounds.append((cur, cur + seg))
        cur += seg
    trans_s = min(0.35, min((b - a) * 0.22 for a, b in bounds))

    y_g, x_g = np.mgrid[0:H, 0:W].astype(np.float32)
    glow = np.exp(-(((x_g / W - 0.5) / 0.55) ** 2 + ((y_g / H - 0.45) / 0.55) ** 2) * 1.4)
    stage_bg = Image.fromarray(np.clip(np.stack([18 + 52 * glow, 14 + 38 * glow, 11 + 19 * glow], -1), 0, 255).astype(np.uint8)).convert("RGBA")
    motes = make_motes(30, seed=seed)
    f_badge = ImageFont.truetype(FONT_BLACK, 23)
    hl_rgb = np.array([1.0, 226 / 255.0, 72 / 255.0], dtype=np.float32)

    def render_one(asset: dict[str, Any], t_l: float, d_l: float, t_g: float, x_off: float = 0.0) -> Image.Image:
        base = asset["page_arr"].copy()
        cw, ch = asset["cw"], asset["ch"]
        for ann in asset["anns"]:
            if t_l < ann["t0"] or not ann["rects"]:
                continue
            prog = ease_out_cubic((t_l - ann["t0"]) / max(0.08, ann["t1"] - ann["t0"]))
            rem = sum(max(1.0, x1 - x0) for x0, _, x1, _ in ann["rects"]) * prog
            for x0, y0, x1, y1 in ann["rects"]:
                if rem <= 0:
                    break
                rw = max(1.0, x1 - x0)
                dw = min(rw, rem)
                rem -= rw
                ix0, ix1 = max(0, int(x0 - 8)), min(cw, int(x0 + dw + 8))
                iy0, iy1 = max(0, int(y0 - 5)), min(ch, int(y1 + 5))
                if ix1 > ix0 and iy1 > iy0:
                    base[iy0:iy1, ix0:ix1] = base[iy0:iy1, ix0:ix1] * 0.14 + (base[iy0:iy1, ix0:ix1] * hl_rgb) * 0.86

        page_done = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), mode="RGB")
        prog_t = ease_in_out_cubic(t_l / max(0.1, d_l))
        zoom = 1.0 + 0.035 * prog_t
        card_w, card_h = 1340, 880
        win_w = int(round(cw / zoom))
        win_h = min(ch, int(round(win_w * (card_h / card_w))))
        vx0 = max(0, (cw - win_w) // 2)
        cy_cur = asset["cy_norm"] + (prog_t - 0.5) * 0.03
        py_c = max(win_h / 2.0, min(ch - win_h / 2.0, cy_cur * ch))
        vy0 = int(round(py_c - win_h / 2.0))
        card = page_done.crop((vx0, vy0, vx0 + win_w, vy0 + win_h)).resize((card_w, card_h), Image.Resampling.LANCZOS)

        canvas = stage_bg.copy()
        draw_motes_rgba(canvas, motes, t_g)
        cx_p, cy_p = int(round((W - card_w) // 2 + x_off)), 118
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([cx_p + 12, cy_p + 16, cx_p + card_w + 18, cy_p + card_h + 22], radius=12, fill=(0, 0, 0, 200))
        canvas.alpha_composite(sh.filter(ImageFilter.GaussianBlur(18)))
        sd = ImageDraw.Draw(canvas)
        for k in (10, 6, 3):
            sd.rounded_rectangle([cx_p + k, cy_p + k // 3, cx_p + card_w + k, cy_p + card_h + k // 3], radius=10, fill=(215 - k * 4, 202 - k * 4, 178 - k * 4, 255))
        canvas.paste(card.convert("RGBA"), (cx_p, cy_p))
        sd.rounded_rectangle([cx_p, cy_p, cx_p + card_w, cy_p + card_h], radius=10, outline=(*BORDER_GOLD, 240), width=4)
        if asset["badge"]:
            tw = f_badge.getlength(asset["badge"])
            bx0, bx1 = int((W - tw) / 2 - 28), int((W + tw) / 2 + 28)
            sd.rounded_rectangle([bx0, 34, bx1, 82], radius=22, fill=(20, 17, 13, 235), outline=(*BORDER_GOLD, 235), width=2)
            draw_centered_text(sd, asset["badge"], f_badge, W // 2, 44, (245, 204, 88))
        return canvas.convert("RGB")

    def frame_fn(t: float, _dur: float) -> Image.Image:
        idx = len(bounds) - 1
        for i, (st, en) in enumerate(bounds):
            if t < en:
                idx = i
                break
        st, en = bounds[idx]
        lt, ld = max(0.0, t - st), max(0.1, en - st)
        if idx > 0 and lt < trans_s:
            tp = ease_in_out_cubic(lt / trans_s)
            pst, pen = bounds[idx - 1]
            im1 = render_one(assets[idx - 1], pen - pst, pen - pst, t, x_off=-42.0 * tp)
            im2 = render_one(assets[idx], lt, ld, t, x_off=42.0 * (1.0 - tp))
            return Image.blend(im1, im2, tp)
        return render_one(assets[idx], lt, ld, t)

    write_mp4(out_mp4, total_dur, frame_fn)


def main() -> None:
    parser = argparse.ArgumentParser(description="Render 16x24cm 3D Book Mockup, Auto-Centered Yellow-Only PDFs, and Single-Frame Dynamic Poster.")
    parser.add_argument("--config", required=True, help="Path to episode JSON config.")
    parser.add_argument("--verify-phrases", action="store_true", help="Only verify all PDF highlight phrases exist (0 render).")
    parser.add_argument("--skip-poster", action="store_true", help="Skip re-rendering shared poster if already exists.")
    args = parser.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    book_cfg = cfg["books"]
    vols = book_cfg["volumes"]
    pdf_map = {v["key"]: Path(v["pdf_path"]) for v in vols if v.get("pdf_path")}

    if args.verify_phrases:
        docs = {k: pymupdf.open(str(p)) for k, p in pdf_map.items()}
        missing = 0
        for pspec in cfg["pdf_pages"]:
            pg = docs[pspec["vol"]][int(pspec["page"]) - 1]
            for h in pspec.get("highlights") or []:
                rects = _find_rects(pg, h["phrase"], 1.0, 0.0, 0.0)
                status = f"OK ({len(rects)})" if rects else "MISSING!"
                if not rects:
                    missing += 1
                print(f"  [{pspec['vol']} p.{pspec['page']}] {status} | {h['phrase']}")
        for d in docs.values():
            d.close()
        raise SystemExit(1 if missing else 0)

    t0 = time.time()
    w_cm, h_cm = book_cfg.get("physical_cm", [16.0, 24.0])
    books_3d = []
    for v in vols:
        yaw = float(v.get("yaw_deg", 0.0))
        sp = dewarp_spine(Path(v["mockup_path"]), spine_color=str(v.get("spine_color", "yellow"))) if yaw > 0.5 else None
        books_3d.append(
            build_true_scale_3d_book(
                Path(v["cover_path"]), sp,
                width_cm=float(w_cm), height_cm=float(h_cm),
                yaw_deg=yaw, thickness_cm=float(v.get("thickness_cm", 2.4)),
            )
        )

    work_dir = Path(cfg["work_dir"])
    shared_dir = Path(cfg.get("shared_dir") or work_dir)
    bdir = work_dir / "clips_book_16x9"
    bdir.mkdir(parents=True, exist_ok=True)
    shared_dir.mkdir(parents=True, exist_ok=True)

    tl = cfg["timeline"]
    poster_dur = float(tl.get("poster_dur_s", 4.5))
    poster_mp4 = shared_dir / f"poster_cta_{poster_dur:.1f}s_1080p.mp4"
    if not (args.skip_poster and poster_mp4.exists()):
        print(f"Rendering single-frame Dynamic Poster ({poster_dur:.2f}s) -> {poster_mp4}", flush=True)
        render_dynamic_poster(books_3d, book_cfg, poster_mp4, dur_s=poster_dur)

    mock_dur = float(tl.get("mockup_dur_s", 4.2))
    mock_mp4 = bdir / "book_mockup_16x24_1080p.mp4"
    print(f"Rendering 3D Book Mockup ({mock_dur:.2f}s) -> {mock_mp4}", flush=True)
    render_mockup_showcase(books_3d, book_cfg, mock_mp4, dur_s=mock_dur)

    pdf_total_dur = round(float(tl["poster_start_s"]) - float(tl["book_start_s"]) - mock_dur, 3)
    pdf_mp4 = bdir / "book_pdf_pages_yellow_1080p.mp4"
    print(f"Rendering {len(cfg['pdf_pages'])} Auto-Centered Yellow-Only PDF Pages ({pdf_total_dur:.2f}s) -> {pdf_mp4}", flush=True)
    render_pdf_sequence(cfg["pdf_pages"], pdf_map, pdf_total_dur, pdf_mp4)
    print(f"ALL_BOOK_ASSETS_DONE in {time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
