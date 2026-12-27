# Đặc tả Thị giác Đồ vật (`src/tang_2_logic_va_thi_giac/thi_giac_do_vat/`)

## 1. Mục đích & Ranh giới
- **Mục đích:** Giải quyết toàn bộ bài toán **định vị khay, kiểm đếm số lượng dụng cụ, phát hiện tràn viền nguy hiểm cơ khí, dị vật (`FOD`), đổi tráo ngầm và vật giả đồng hình**.
- **Ranh giới:** Module thuần toán học thị giác; **cấm** import `thi_giac_khuon_mat/`, Tầng 1, Tầng 3, Tầng 4 hoặc FastAPI.

## 2. Đặc tính Vật lý, Hình học & Bề mặt Nhận diện Bất biến
| Nhóm đặc tính | Biểu diễn kỹ thuật trong code | Ý nghĩa vật lý chống nhiễu thực địa |
| :--- | :--- | :--- |
| **Hình học ống kính & khay** | Ma trận nội tại `(K, D)` + 4 thẻ AprilTag `36h11` / ArUco sub-pixel → Homography `800×400 @ 2 px/mm` | Triệt lệch khung ảnh, xoay/lệch khay và méo ống kính trong `21.35 ms` trên Pi 4 |
| **Nền rỗng tham chiếu** | `baseline_lab_f32` + độ lệch chuẩn bền vững **MAD** qua đa khung hình rỗng | Chống báo lỗi giả do bụi thưa và nhiễu cảm biến |
| **Vùng lõi & vành hốc** | `PocketMaskCache` cắt ROI sát hốc + khoảng cách Euclid chính xác **`cv2.DIST_MASK_PRECISE`** (`ring_dilate_px=10`, `min_spillover_ring_coverage=0.05`) | Tách biệt dụng cụ nằm cách nhau chỉ `6 px` (không `dilate` toàn cục gây gộp nhầm) |
| **Chống bóng đổ & lóa crôm** | Chuyển không gian `CIE Lab` (tính 1 lần dùng chung) + lọc bóng đổ **Lambertian RGB-ratio** (`std_r ≤ 0.045`) chỉ trên pixel thay đổi | Loại bóng đổ mềm của thành khay trên nền màu và giữ nguyên thân dụng cụ crôm bị lóa sáng thành 1 khối |
| **Đặc trưng hình dáng cục bộ** | HOG 8 hướng + chiếu trục 16 ngăn (16-bin axis profiles) + so khớp trực tiếp `before-vs-after` | Bắt đổi tráo 1-1 trên các hốc không khai báo mà vẫn chống trôi ánh sáng |
| **Đặc trưng bề mặt / vật liệu** | `DeterministicTexturePatchBackend` (lưới `4×4` patch) + tùy chọn `OnnxEmbeddingBackend` (`MobileNetV3-Small INT8`) | Phủ quyết miếng bìa/nhựa giả có cùng đường bao hình học (`MATERIAL_SPOOF_SUSPECTED`) |

## 3. Logic Cốt lõi
1. **Tầng 1 Hình học Xác định (Quyền phủ quyết cơ khí):** đánh giá từng hốc độc lập (`VACANT`, `OCCUPIED`, `HAZARD`), quét vật lạ `FOD` ngoài vùng hốc, và phát hiện đổi tráo trực tiếp `before-vs-after` trên các hốc tĩnh **khác `VACANT`**.
2. **Tầng 2 AI Vật liệu có chọn lọc:** **chỉ chạy** trên hốc vừa có vật mới trả (`VACANT → OCCUPIED`) hoặc nghi đổi tráo — không đốt CPU trên các hốc đứng yên.
3. **Không bao giờ để Tầng 2 đè Tầng 1:** nếu đã có `MECHANICAL_HAZARD` hoặc `FOD_DETECTED` → khóa xoay ngay bất kể điểm vật liệu.
4. **Cấu hình tối ưu đã đo thật trên Pi 4:** `800×400 @ 2 px/mm`, `t=4` → `p50 = 550.25 ms / 2 khung`, `rect = 21.35 ms`, `diff = 71.11 ms`, `insp = 185.05 ms`, `RSS = 143.6 MB`.

## 4. Quy trình Hoạt động
```mermaid
flowchart LR
    RAW["Anh BEFORE / AFTER"] --> RECT["geometry.py: Undistort + AprilTag + 800x400"]
    RECT --> LAB["Chuyen CIE Lab 1 lan duy nhat"]
    LAB --> INSP["pocket_evaluator.py: Core/Ring + Shadow Filter + FOD"]
    LAB --> DIFF["change_detector.py: Before-vs-After hocs tinh"]
    INSP --> MAT["material_verifier.py: Chi chay hoc moi tra / trao"]
    DIFF --> MAT
    MAT --> OUT["TrayInspectionV2 + StaticPocketDiff"]
```

## 5. Xử lý Lỗi & Chế độ An toàn
| Mã lỗi | Tình huống | Hành động |
| :---: | :--- | :--- |
| `E103` | `MATERIAL_SPOOF_SUSPECTED` / `UNDECLARED_SWAP_DETECTED` | Đẩy phiếu sai lệch lên Supervisor, giữ ảnh `INCIDENT_180D` |
| `E104` | Vật tràn viền (`MECHANICAL_HAZARD`) hoặc vật lạ (`FOD_DETECTED`) | **Khóa xoay PLC (`0`)** |
| `E105` | Không bắt đủ 4 AprilTag hoặc thiếu file model `.onnx` | Fails closed (`REVIEW_REQUIRED` / ném lỗi rõ ràng) |

## 6. Cấu trúc File & Kiểm chứng
- `geometry.py` · `pocket_evaluator.py` · `change_detector.py` · `material_verifier.py`
- `scripts/`: `benchmark_desktop.py`, `benchmark_rpi4.py`
- `tests/test_thi_giac_do_vat.py` (15 ca kiểm thử: bụi, 6px, lóa crôm, bóng đổ, FOD, tràn viền, đổi tráo, vật giả, AprilTag, `LoadCell`, ảnh thật `test1`).
- Tài liệu chi tiết: [quy_trinh_setup_va_thi_giac.md](../../../docs/02_tang_2_logic_va_thi_giac/quy_trinh_setup_va_thi_giac.md).
