---
name: alpha-anime-style
description: Quy trình sản xuất trọn gói video marketing sách phong cách Anime Nhật Bản hiện đại (Makoto Shinkai / Kyoto Animation) khung 16:9 viền vàng đồng đặt giữa khung dọc 9:16 + Mockup sách 3D chuẩn 16×24cm dùng gáy thật + 6–7 trang PDF tự căn đều 2 bên chỉ tô highlight vàng liên tục + Poster động cuối 1 khung kiểu Thuật Đọc Tâm cắt đúng câu "Nhấn mua ngay" (tắt sạch chữ trên/dưới) + xuất Master 1080p MP4 và CapCut Desktop v199 Draft. Dùng Google Flow omni-1.2-flash (--headed, 360p trước → kiểm lỗi tay/mặt → upscale 1080p sau). Kích hoạt khi người dùng gọi "/alpha-anime-style", "làm video anime sách", "dựng video kiểu Cherry Vũ", hoặc tiếp tục làm các KB tiếp theo theo form KB1 đã chốt.
---

# Alpha Anime Style (`alpha-anime-style`)

Quy chuẩn sản xuất đã kiểm chứng và chốt thực tế (chuẩn Master **Cherry Vũ KB1 V2**) cho dòng video **Anime Nhật Bản Kể Chuyện + Chứng Thực Sách 16×24cm & PDF Thật + Poster Động Thuật Đọc Tâm + CapCut Draft v199**.

> [!IMPORTANT]
> **Nguyên tắc vàng (rút từ toàn bộ các điểm đã tinh chỉnh thực tế):**
> 1. **Làm chỉn chu trọn vẹn từng video một (1 video xong 100% mới sang video tiếp theo)** — không chạy ồ ạt 5 video cùng lúc để tránh phải sửa hàng loạt.
> 2. **Tạo ảnh duyệt trước — chỉ tạo video khi người dùng đã chốt ảnh.**
> 3. **Cảnh Anime phải ngắn (`4–8s`/cảnh, khớp từng câu thoại)** — tuyệt đối không gộp nhiều câu vào 1 clip dài `12–15s` (tránh lệch nhịp thoại, tránh AI biến dạng mặt/mọc 3 tay; giá `omni-1.2-flash` tính theo giây nên chia ngắn không hề tốn thêm credits!).
> 4. **Phụ đề karaoke ngắt nghỉ chuẩn theo nhịp voice thực tế (RMS + Whisper)** — căn từng từ với voice + lọc khoảng lặng âm thanh thật (`16kHz RMS`) trước khi ngắt câu, tuyệt đối tách dòng tại mọi dấu kết câu (`.?!:;`) và mọi khoảng nghỉ giọng `>= 0.16s`, chia cân đối cụm dài theo ngữ nghĩa tiếng Việt (0 từ mồ côi, không xé đôi từ ghép), giữ khoảng trắng sạch giữa các nhịp nghỉ và không bao giờ để câu nọ trồng lên câu kia.
> 5. **Trang PDF chỉ tô highlight vàng duy nhất (`yellow_hl`)** — không trộn nhiều kiểu gạch chân đỏ/xanh/kép gây rối mắt; nhưng phải đủ **6–7 trang** và **tô liên tục 2–3 cụm/trang** để không có khoảng trống nhàm chán.
> 6. **Poster động cuối video chỉ giữ 1 khung viền vàng to bên ngoài** (bỏ khung kẻ nhỏ bên trong), **cắt sang Poster ngay đầu câu *"Nhấn mua ngay..."*** và **tắt sạch hoàn toàn 2 dòng tiêu đề trên + phụ đề karaoke dưới** tại mốc đó.

---

## 1. Bản Sắc Hình Ảnh & Quy Chuẩn Kỹ Thuật Đã Chốt

| Hạng mục | Quy chuẩn cố định |
| :--- | :--- |
| **Tỷ lệ tạo & ghép** | Tạo ảnh/video AI, cảnh sách & Poster ở **`16:9` (`1920×1080`)**, bọc **1 khung viền vàng đồng đôi duy nhất ở mép ngoài (`#CDA64C` `9px` + `#4A3718@0.75` `2px`)** xuyên suốt 100% video; khi ghép đặt giữa khung dọc **`9:16` (`1080×1920`, nền đen, `1080×608` tại `y=656`)**. |
| **Phong cách hình ảnh & Nhân vật** | Mặc định **Anime Nhật Bản hiện đại** (*Makoto Shinkai / Kyoto Animation*) hoặc **Phim điện ảnh người thật Việt Nam (`visual_style: "live_action"`, 35mm cinema)** khi người dùng yêu cầu. **QUY TẮC QUAN TRỌNG: Mỗi video/tập BẮT BUỘC tạo 1 Character Sheet riêng (`character_sheet_<slug>.jpg`, `16:9`) với dàn nhân vật, khuôn mặt, kiểu tóc và trang phục KHÁC NHAU giữa các tập** (chỉ giữ đồng nhất nhân vật xuyên suốt các cảnh *trong cùng 1 video*, tuyệt đối không dùng trùng 1 gia đình cho nhiều tập gây nhàm chán!). |
| **Độ dài & khóa giải phẫu clip AI** | Mỗi cảnh **`4–8s`** (tối đa `9s` cho đoạn độc thoại 1 ý), khớp chính xác mốc câu từ Whisper. Mọi prompt `i2v` **bắt buộc** đính kèm khóa giải phẫu 2 tay (`strict exact two-arm anatomy, keep both hands planted steadily in their exact starting positions, no extra arms, no extra hands, consistent face and outfit, no text, silent video`). |
| **Tiêu đề 2 dòng & Karaoke ngắt theo voice** | Font **`Be Vietnam Pro Black`** (cô lập file `BeVietnamPro-Black.ttf` riêng để `libass` không chọn nhầm Regular): 2 dòng tiêu đề ở viền đen trên (`Gold #F5C742` + `Silver #EBE0D9`) + 1 dòng phụ đề karaoke in hoa ở viền đen dưới (`max_w <= 900px`, từ đang đọc sáng vàng `#FFE600`), khớp **100% nguyên văn lời thoại (0 thiếu chữ)**. **Ngắt nghỉ hoàn toàn theo voice thực tế**: căn từ Whisper trước (giữ nguyên mốc với từ lỗi chính tả ASR 1-1), quét năng lượng sóng âm `16kHz RMS` để khôi phục các khoảng nghỉ bị Whisper nuốt (`0.16–0.45s`), ngắt dòng cứng tại mọi dấu kết câu & khoảng nghỉ voice `>= 0.16s`, chia cân đối cụm dài bằng quy hoạch động (0 từ lẻ mồ côi, bảo vệ từ ghép tiếng Việt), và giữ khoảng trống sạch khi giọng đọc dừng nghỉ (không kéo chữ câu trước đè sang câu sau). |
| **Mốc cắt Poster & ẩn chữ** | Tìm chính xác giây bắt đầu câu kêu gọi mua hàng (*"Nhấn mua ngay..."*) bằng Whisper (`cta_start_s`). Đặt **`poster_start_s = cta_start_s - 0.24s`**. Tại `poster_start_s - 0.04s`, **cả 2 dòng tiêu đề trên lẫn phụ đề karaoke dưới biến mất hoàn toàn**. |
| **Đoạn Sách 3D `16×24cm` (`0 cr`)** | Dựng 3 cuốn sách 3D đúng tỷ lệ vật lý **`16 × 24 cm` (`2:3`)**, tách **gáy sách thật** trực tiếp từ các file `mockup.png` gốc bằng perspective dewarp (cuốn trái xoay `+20°` lộ gáy thật, cuốn giữa `0°` chính diện, cuốn phải xoay `-20°` lộ mép trang giấy trắng) + phản chiếu sàn + ánh sáng quét + bụi vàng (`~4.0–4.5s`). |
| **Đoạn Trang PDF Thật (`0 cr`)** | **6–7 trang PDF** (ưu tiên 2 trang Mục lục + 4–5 trang nội dung từ đủ các cuốn trong bộ, mỗi trang `~3.0–3.5s`). Tự động **căn giữa tuyệt đối theo vùng chữ thực tế (`text bbox`)** nên 2 lề trái–phải luôn cân bằng 100%, không lệch gáy. **Chỉ dùng 1 kiểu tô highlight vàng (`yellow_hl`)**, chạy liên tục **2–3 cụm/trang từ `0.15s` đến `2.8s`**. |
| **Poster Động Cuối (`0 cr`)** | Kiểu **Thuật Đọc Tâm Option 2** (Obsidian Gold Spotlight, 3 cuốn 3D `16×24cm` thật, phản chiếu sàn, ánh sáng quét, bụi vàng, nút `ĐẶT TRỌN BỘ NGAY` viền vàng nhấp nháy, **`4.5s`**). **Chỉ giữ 1 khung viền vàng to ở ngoài cùng — tuyệt đối KHÔNG vẽ khung kẻ nhỏ bên trong `[28, 28, W-28, H-28]`.** |
| **Thành phẩm bàn giao** | 1) File **`FINAL_1080p.mp4`** (`1080×1920`, `30fps`, `CRF 17`, `AAC 192k`) + ảnh QA 6 khung; 2) **CapCut Desktop v199 Draft** (tách rời từng clip `1080p` viền vàng + voice + 2 track tiêu đề + track karaoke) tự đăng ký sẵn vào `root_meta_info.json`. |

---

## 2. Hạ Tầng, Google Flow & Quy Tắc An Toàn Tài Khoản

- **Python Venv:** `D:\Workflow AI\book-video-studio\.venv\Scripts\python.exe` (có sẵn `pymupdf`, `cv2`, `PIL`, `faster-whisper`, `backend.providers.gflow`).
- **Tạo ảnh Character Sheet & Keyframes (`16:9`, 0 tốn Flow credits):**
  - Ưu tiên dùng **Nano Banana tích hợp (`image-generator` subagent)** chạy **tuần tự từng ảnh 1 (1-by-1 sequential)** để tránh sóng quá tải `HTTP 503` (và giữ tài khoản Google Flow hoàn toàn sạch WAF cho bước dựng video!). Nếu 1 ảnh gặp 503, ghi nhận và đi tiếp ảnh kế tiếp trong danh sách rồi quét bù các ảnh thiếu.
- **Dựng video trên Google Flow (`omni-1.2-flash`):**
  - Luôn tách **2 pha độc lập** và bật chế độ **Chrome hiện cửa sổ (`--headed`, `GFLOW_CLI_BROWSER_VISIBILITY=headed`)** + giãn nhịp **`20–35s`/clip** + tái sử dụng 1 `--project` cố định:
    - **Pha 1 (`--phase i2v`):** Chạy hết **`360p`** trước (`~1.0–1.2 cr/s`), lưu ngay `media_id` vào `video_manifest.json` ngay sau mỗi clip (chống double-spend 100%).
    - **Kiểm định trung gian (`audit_clips.py`):** Bắt buộc xuất ảnh Start / Mid / End của toàn bộ clip `360p` để soi lỗi 3 tay / biến dạng mặt **trước khi upscale**!
    - **Pha 2 (`--phase upscale`):** Upscale toàn bộ clip sạch từ `media_id` đã lưu lên **`1080p`** (`~1 cr/clip`, không tạo lại video).
  - **Báo cáo Google Flow Credits (bắt buộc):** Gọi `gflow_credit_report(phase="before")` trước mỗi pha và `gflow_credit_report(phase="after")` ngay sau khi hoàn tất + ghi rõ số credits tiêu thụ & số dư còn lại trong chat.
  - **Gặp `WafRejectionError` (exit 10):** Dừng ngay lập tức (`charged=no`), nghỉ cooldown **30–45 phút** rồi mới chạy tiếp.

---

## 3. Quy Trình 7 Bước Trọn Gói Cho Mỗi Tập Video

> Luôn điền đầy đủ cấu hình tập theo mẫu [references/episode_config.example.json](references/episode_config.example.json) — **không hardcode** tên sách, bìa, số trang hay lời thoại vào code.

### Bước 1 — Tách mốc từng câu từ Voice bằng Whisper (`0 credits`)
Chạy `scripts/anime_subtitles.py --config <episode.json> --transcribe-only` để lấy `word_timestamps_raw.json` và in bảng mốc thời gian từng câu, xác định chính xác:
- `book_start_s`: giây bắt đầu giới thiệu bộ sách (*"Trong bộ sách..."* / *"Bộ sách..."*).
- `poster_start_s`: giây ngay trước câu kêu gọi mua hàng (*"Nhấn mua ngay..."*, lấy `start_s - 0.24s`).

### Bước 2 — Lập Storyboard cảnh ngắn (`4–8s`/cảnh) & chọn 6–7 trang PDF thật
1. Chia toàn bộ phần Story (`0.00s → book_start_s`) thành các cảnh ngắn **`4–8s`** khớp đúng từng câu/ý thoại (ví dụ video ~110s Story → **14–16 cảnh ngắn**, không gộp cảnh `12–15s`!).
2. Chọn **6–7 trang PDF thật** (gồm 1–2 trang Mục lục + 4–5 trang nội dung từ đủ các cuốn), chọn **2–3 cụm từ liên tục/trang** và kiểm tra `search_for()` đạt **100% khớp** bằng `--verify-phrases`.

### Bước 3 — Tạo & duyệt Character Sheet riêng cho tập + Bộ Keyframe `16:9`
1. **Mỗi tập luôn tạo 1 `character_sheet_<slug>.jpg` mới hoàn toàn** (`16:9`, nền sạch, dàn nhân vật đứng cách đều, không chữ) với khuôn mặt, kiểu tóc, độ tuổi và trang phục **khác hẳn tập trước** (nhưng giữ đồng nhất 100% trong toàn bộ cảnh của tập đó!).
2. Tạo tuần tự 1-by-1 toàn bộ ảnh keyframe `16:9` (khóa rõ tư thế 2 tay tự nhiên, không chữ, không viền) tham chiếu trực tiếp `character_sheet_<slug>.jpg`.
3. Ghép bảng duyệt contact sheet có viền vàng đôi và **DỪNG XIN NGƯỜI DÙNG DUYỆT** trước khi chạy video.

### Bước 4 — Dựng cục bộ Mockup `16×24cm`, 6–7 Trang PDF Tô Vàng, Poster 1 Khung & Phụ Đề (`0 credits`)
```powershell
& "D:\Workflow AI\book-video-studio\.venv\Scripts\python.exe" "C:\Users\Alpha\.gemini\config\skills\alpha-anime-style\scripts\anime_book_renderer.py" --config <episode.json>
& "D:\Workflow AI\book-video-studio\.venv\Scripts\python.exe" "C:\Users\Alpha\.gemini\config\skills\alpha-anime-style\scripts\anime_subtitles.py" --config <episode.json>
```
- Kiểm tra log xác nhận **0 cảnh báo thiếu cụm từ PDF**, **100% nguyên văn lời thoại**, **0 dòng lẻ 1 từ mồ côi**, ngắt nghỉ khớp nhịp voice thật (không gộp câu qua khoảng lặng), và dừng sạch trước `poster_start_s`.

### Bước 5 — Chạy Google Flow Pha 1 (`360p`, `--headed`) & Kiểm Tra Lỗi Tay/Mặt
1. Gọi `gflow_credit_report(phase="before")`.
2. Chạy Pha 1 (`360p` only, giãn nhịp `22–32s`, tự động gắn `ANATOMY_LOCK`):
   ```powershell
   & "D:\Workflow AI\book-video-studio\.venv\Scripts\python.exe" "C:\Users\Alpha\.gemini\config\skills\alpha-anime-style\scripts\anime_gflow_runner.py" --config <episode.json> --phase i2v --min-gap 22 --max-gap 32
   ```
3. Gọi `gflow_credit_report(phase="after")`.
4. **BẮT BUỘC chạy QA kiểm tra Start / Mid / End toàn bộ clip `360p`** trước khi upscale:
   ```powershell
   & "D:\Workflow AI\book-video-studio\.venv\Scripts\python.exe" "C:\Users\Alpha\.gemini\config\skills\alpha-anime-style\scripts\audit_clips.py" --config <episode.json> --tier 360p
   ```
   - Soi kỹ ảnh `clips_audit_360p.jpg`: nếu có clip nào mọc thêm tay hoặc biến dạng mặt nhân vật, **chỉ dựng lại đúng clip lỗi đó** (`--only-scenes <id>`) với prompt khóa tay/mặt chặt hơn trước khi qua Bước 6!

### Bước 6 — Chạy Google Flow Pha 2 (Upscale `1080p`, `--headed`)
1. Gọi `gflow_credit_report(phase="before")`.
2. Chạy Pha 2 upscale từ `media_id` đã lưu (`~1 cr/clip`):
   ```powershell
   & "D:\Workflow AI\book-video-studio\.venv\Scripts\python.exe" "C:\Users\Alpha\.gemini\config\skills\alpha-anime-style\scripts\anime_gflow_runner.py" --config <episode.json> --phase upscale --min-gap 20 --max-gap 30
   ```
3. Gọi `gflow_credit_report(phase="after")`.

### Bước 7 — Ghép Master `1080p` (`9:16`), QA 6 Khung & Xuất CapCut Draft v199
```powershell
& "D:\Workflow AI\book-video-studio\.venv\Scripts\python.exe" "C:\Users\Alpha\.gemini\config\skills\alpha-anime-style\scripts\anime_assemble_and_capcut.py" --config <episode.json>
```
- Tự động:
  1. Bọc khung viền vàng đôi `#CDA64C` (`9px` + `2px`) cho toàn bộ clip AI `1080p` (khớp 100% với Mockup, PDF, Poster).
  2. Ghép toàn bộ timeline (`Anime 1080p` → `Mockup 3D 16×24cm` → `6–7 Trang PDF tô vàng` → `Poster động 1 khung 4.5s`) vào khung dọc `1080×1920`, đốt phụ đề `Be Vietnam Pro Black` tắt sạch trước Poster, xuất **`<output_name>_FINAL_1080p.mp4`** + ảnh **QA 6 khung**.
  3. Xuất **CapCut Desktop v199 Draft** vào `D:\Capcut Du Lieu\CapCut Drafts\<draft_name>\` và tự đăng ký lên đầu `root_meta_info.json` (nếu CapCut đang mở, lưu `.root_entry.json` và nhắc đóng CapCut chạy `register_capcut_draft.py`).
- Mở xem ảnh QA 6 khung để xác nhận đạt 100%: 2 tay chuẩn, 1 dòng karaoke không tràn, PDF căn đều 2 bên chỉ tô vàng, Poster cuối 1 khung sạch chữ — rồi bàn giao cho người dùng trước khi sang tập tiếp theo!

---

## 4. Checklist Tránh Lỗi Lặp Lại (Mandatory Pitfalls)

1. **Không bao giờ gộp nhiều ý thoại vào 1 clip `12–15s`** → luôn cắt `4–8s` theo đúng mốc câu Whisper.
2. **Không bao giờ chạy `i2v` + `upscale` xen kẽ ở chế độ `headless`** → luôn dùng `--headed`, tách riêng `--phase i2v` rồi mới `--phase upscale`, giãn nhịp `20–35s`.
3. **Không bao giờ bỏ qua `audit_clips.py` trước khi upscale** → luôn soi Start/Mid/End của bản `360p` để loại 100% lỗi mọc tay/biến mặt.
4. **Không bao giờ dùng nhiều kiểu gạch chân/màu khác nhau trên trang PDF** → cố định duy nhất **`yellow_hl`** (tô sáng vàng sạch) chạy liên tục 2–3 cụm/trang.
5. **Không bao giờ vẽ thêm khung kẻ nhỏ bên trong Poster động** → chỉ giữ 1 khung viền vàng to ở ngoài cùng (`add_gold_border`) đồng nhất xuyên suốt video.
6. **Không bao giờ để chữ tiêu đề hoặc phụ đề còn hiện trong đoạn *"Nhấn mua ngay..."* trên Poster** → luôn đặt `poster_start_s` ngay trước tiếng *"Nhấn mua ngay..."* và cắt toàn bộ ASS + CapCut text tại `poster_start_s - 0.04s`.
7. **Không bao giờ cắt dòng phụ đề mù bằng text trước khi đối chiếu nhịp voice** → luôn dùng `anime_subtitles.py` (căn từ + quét khoảng lặng `16kHz RMS` + ngắt dòng tại mọi nhịp nghỉ `>= 0.16s` + chia cân đối DP tránh từ ghép/từ mồ côi) để chữ biến mất sạch theo từng hơi thở, không bao giờ bị câu nọ trồng lên câu kia.
8. **CapCut đang mở:** nếu `CapCut.exe` đang chạy, tuyệt đối không ghi đè `root_meta_info.json`; lưu `.root_entry.json` và hướng dẫn đóng CapCut rồi chạy `register_capcut_draft.py`.
