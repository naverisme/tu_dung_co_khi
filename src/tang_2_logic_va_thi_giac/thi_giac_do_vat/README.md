# Đặc tả Thị giác Đồ vật (`src/tang_2_logic_va_thi_giac/thi_giac_do_vat/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Định vị khay xác định, kiểm đếm số lượng dụng cụ, phát hiện tràn viền cơ khí, dị vật (`FOD`), đổi tráo ngầm và vật giả đồng hình — **ưu tiên đo đạc hình học xác định, không giao an toàn cơ khí cho AI phỏng đoán**.
- **Ranh giới:** Module thuần thị giác; **cấm** import `thi_giac_khuon_mat/`, Tầng 1, Tầng 3, Tầng 4 hoặc FastAPI.

## 2. Đặc tính Vật lý, Hình học & Bảng Ngưỡng Xác thực từ Code
Mọi thông số dưới đây khớp trực tiếp với mã nguồn (`geometry.py`, `pocket_evaluator.py`, `change_detector.py`, `material_verifier.py`):

| Nhóm / Tham số | Giá trị thực tế trong code | Cơ sở vật lý & tác dụng |
| :--- | :--- | :--- |
| **Nắn phẳng (`geometry.py`)** | `reproj_err <= 2.0 px` (`800×400 @ 2 px/mm`), `area >= 100.0 px²` | Chặn tứ giác suy biến / lệch khung ảnh trong `21.35 ms` trên Pi 4 |
| **Bù sáng (`compensate_illumination_lab`)** | `gain ∈ [0.65, 1.55]`, `|l_offset| <= 45.0`, `max(|da|, |db|) <= 22.0`, `max_bg_p90_lab = 18.0` | Căn chỉnh độ sáng/sắc độ theo vùng nền ổn định (`>= 64 px`) |
| **Ngưỡng khác biệt từng hốc** | `T = max(22.0, 3.5 × MAD_sigma)`, `core_erode_px = 3`, `ring_dilate_px = 10` | Triệt nhiễu cảm biến & bụi thưa; cache `cv2.DIST_MASK_PRECISE` |
| **Trễ 3 vùng (Hysteresis)** | `VACANT` (`<= 0.015` & CC `< 24 px`), `OCCUPIED` (`>= 0.05`), giữa = `REVIEW_REQUIRED` | Tách rõ vật thật, bụi nhỏ và vùng không chắc chắn |
| **Tràn viền cơ khí (`HAZARD`)** | `ring_coverage >= 0.05` **AND** (`spillover > 0.18` **OR** `outside_mm > 4.0 mm`) | Chặn lỗi va quệt cơ khí khi xoay khay; không gộp 2 hốc cách `6 px` |
| **Dị vật (`FOD`)** | `area >= 25.0 mm²` **AND** `area >= 60 px` ngoài vùng hốc | Bắt ốc vít, chìa khóa, giẻ rơi trên mặt khay |
| **Lọc bóng đổ mềm + Lambertian** | `L_drop >= 8.0`, `chroma_delta <= 10.0`, `grad_inc <= 18.0`; `std_r <= 0.045` (RGB-ratio chỉ trên pixel đổi) | Loại bóng đổ thành khay trên nền màu & giữ nguyên dụng cụ crôm bị lóa |
| **Đặc trưng hình dáng & góc** | HOG `8` ngăn (`cos >= 0.65`), chiếu trục `16` ngăn (`L1 <= 0.38`), `|ΔL| <= 16%`, `|ΔW| <= 22%`, `|Δθ| <= 15°` | Phát hiện đặt sai kích cỡ / sai chiều dụng cụ |
| **Chống đổi tráo (`change_detector.py`)** | `pixel_lab_threshold = 20.0`, `swap_changed_ratio = 0.10` (chỉ hốc tĩnh `≠ VACANT`) | Bắt đổi tráo 1-1 không khai báo giữa ảnh `BEFORE` và `AFTER` |
| **Xác thực vật liệu Tầng 2** | `min_global_cosine = 0.88`, `min_patch_cosine = 0.78`, `max_bad_patch_fraction = 0.25` (lưới `4×4` patch) | Phủ quyết miếng bìa/nhựa giả cùng hình dáng (`MATERIAL_SPOOF_SUSPECTED`) |
| **Hốc linh kiện rời (`BULK_BIN`)** | `snapped = round((W - tare) / unit_g)`, `|raw - snapped| <= tolerance_fraction` (`0 < tol < 0.5`) | Lượng tử hóa số nguyên; nằm lơ lửng → `REVIEW_REQUIRED` |

## 3. Logic Cốt lõi
1. **Tính `CIE Lab` và `Sobel` đúng 1 lần** rồi dùng chung cho cả kiểm định hốc và `change_detector.py`.
2. **Tầng 2 chạy có chọn lọc:** chỉ kích hoạt `MaterialVerifierV2` trên hốc mới trả (`VACANT → OCCUPIED`) hoặc nghi đổi tráo — không tốn CPU trên hốc đứng yên.
3. **Thứ tự ưu tiên cứng:** cảnh báo Tầng 1 (`HAZARD`, `FOD`, `REVIEW`) luôn thắng Tầng 2.
4. **Đo thực tế Raspberry Pi 4 (ARM64):** `800×400 @ 2 px/mm`, `t=4` → `p50 = 550.25 ms / 2 khung`, `rect = 21.35 ms`, `diff = 71.11 ms`, `insp = 185.05 ms`, `RSS = 143.6 MB`.

## 4. Quy trình Hoạt động
```mermaid
flowchart LR
    RAW["Anh BEFORE / AFTER"] --> RECT["geometry.py: Undistort + AprilTag + 800x400"]
    RECT --> LAB["Chuyen CIE Lab 1 lan duy nhat"]
    LAB --> INSP["pocket_evaluator.py: Core/Ring + Shadow + FOD"]
    LAB --> DIFF["change_detector.py: Before-vs-After hocs tinh"]
    INSP --> MAT["material_verifier.py: Chi chay hoc tra / trao"]
    DIFF --> MAT
    MAT --> OUT["TrayInspectionV2 + StaticPocketDiff"]
```

## 5. Xử lý Lỗi & Chế độ An toàn
| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `E103` | `MATERIAL_SPOOF_SUSPECTED` / `UNDECLARED_SWAP_DETECTED` | Sinh phiếu sai lệch, giữ ảnh `INCIDENT_180D` |
| `E104` | `MECHANICAL_HAZARD` / `FOD_DETECTED` | **Khóa xoay PLC (`0`)** |
| `E105` | `reproj_err > 2.0 px`, thiếu tag, thiếu file `.onnx`, hoặc cân lơ lửng | Fail-closed (`REVIEW_REQUIRED` / ném lỗi rõ ràng) |

## 6. Cấu trúc File & Kiểm chứng
- `geometry.py` · `pocket_evaluator.py` · `change_detector.py` · `material_verifier.py`
- `scripts/`: `benchmark_desktop.py`, `benchmark_rpi4.py`
- `tests/test_thi_giac_do_vat.py` (15 ca kiểm thử: bụi, 6px, lóa crôm, bóng đổ, FOD, tràn viền, đổi tráo, vật giả, AprilTag, LoadCell, ảnh thật `test1`).
- Tài liệu chi tiết: [quy_trinh_setup_va_thi_giac.md](../../../docs/02_tang_2_logic_va_thi_giac/quy_trinh_setup_va_thi_giac.md).
- Đặc tả con mức phát triển: [`dac_ta_toi_uu_pi4_va_optical_drift.md`](dac_ta_toi_uu_pi4_va_optical_drift.md) (`TC-VIS-01..06`).

### Thành phần con (khung sơ khai để bạn hoàn thiện chi tiết)
- [`dinh_vi_va_nan_phang/`](dinh_vi_va_nan_phang/README.md) — Phát hiện marker/AprilTag, nắn phẳng khay và chuẩn hóa tọa độ thực.
- [`kiem_dem_va_an_toan_hoc/`](kiem_dem_va_an_toan_hoc/README.md) — Xác định có/không từng hốc, phát hiện tràn viền cơ khí và dị vật (FOD).
- [`phat_hien_doi_trao/`](phat_hien_doi_trao/README.md) — So sánh trước–sau trên hốc tĩnh để phát hiện đổi tráo không khai báo.
- [`xac_thuc_vat_lieu/`](xac_thuc_vat_lieu/README.md) — Kiểm tra bề mặt/vật liệu trên hốc trả lại nhằm chặn vật giả đồng hình.
