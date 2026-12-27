# Tầng 2 — Logic Vận hành & Thuật toán Kiểm đếm Đồ vật (`layer2_operation_logic/`)

Đây là nơi chứa **toàn bộ thuật toán thị giác kiểm đếm đồ vật**, đối soát bảo toàn 3 chiều và các quy trình vận hành. Các module trong `vision/` và `reconciliation.py` **cấm import Tầng 1, Tầng 3, Tầng 4 hoặc FastAPI**.

## Cấu trúc thư mục
- **`vision/` — Toàn bộ thuật toán kiểm đếm & chống gian lận đồ vật:**
  - [`geometry.py`](vision/geometry.py) — Hiệu chỉnh méo ống kính `(K, D)`, định vị 4 thẻ AprilTag `36h11` / ArUco sub-pixel và nắn phẳng `800×400`.
  - [`pocket_evaluator.py`](vision/pocket_evaluator.py) — Học nền đa ảnh (MAD), cache ROI từng hốc, lọc bóng đổ Lambertian, phát hiện tràn viền cơ khí (`MECHANICAL_HAZARD`) và quét dị vật (`FOD`).
  - [`change_detector.py`](vision/change_detector.py) — So khớp trực tiếp `before-vs-after` trên từng hốc tĩnh chống đổi tráo đồ.
  - [`material_verifier.py`](vision/material_verifier.py) — Tầng 2 xác thực vật liệu chống vật giả (`DeterministicTexturePatchBackend` 4×4 patch + `OnnxEmbeddingBackend` cho `MobileNetV3-Small INT8`).
- [`reconciliation.py`](reconciliation.py) — Đối soát bảo toàn 3 chiều (`Ledger ↔ Before ↔ After`) và lượng tử hóa `BULK_BIN` từ LoadCell.
- [`service.py`](service.py) — Điều phối dịch vụ kiểm soát số lượng (`QuantityControlServiceV2`).
- [`workflows/`](workflows/) — Khung mở rộng máy trạng thái `W1 Session FSM`, `W2 Setup & Commissioning`, `W3 Discrepancy`.

## Tài liệu liên quan
- [Quy trình Mượn/Trả & Ma trận xử lý lỗi](../../docs/software/02-operation-logic/workflows-borrow-return.md)
- [Quy trình Setup & Lõi Kiểm chứng đa tầng](../../docs/software/02-operation-logic/setup-and-vision.md)
