# Tầng 2 — Quy trình Setup Khay & Lõi Kiểm chứng Đa tầng

- **Mã tham chiếu hiện có:** [`src/layer2_operation_logic/`](../../../src/layer2_operation_logic/) (`vision/geometry.py`, `vision/pocket_evaluator.py`, `vision/change_detector.py`, `vision/material_verifier.py`, `reconciliation.py`) và [`src/layer3_data_security/profile_store.py`](../../../src/layer3_data_security/profile_store.py)

---

## 1. Quy trình Setup & Hiệu chỉnh Khay (`W2 — Commissioning Workflow`)

Tuyệt đối **không** ghi đè trực tiếp lên cấu hình `ACTIVE` đang vận hành. Mọi thay đổi bắt buộc đi qua chuỗi cổng kiểm duyệt có phiên bản:

```mermaid
flowchart LR
    MAINT["1. MAINTENANCE_MODE (Khoa tam khay)"] --> DRAFT["2. DRAFT (K,D + Polygon + Nen + Mau)"]
    DRAFT --> DRY["3. DRY-RUN (Anh rong + co do + thu loi)"]
    DRY -->|"PASS"| VER["4. VERIFIED"]
    DRY -->|"FAIL"| DRAFT
    VER -->|"Re-Auth Admin"| PUB["5. PUBLISH vN (Atomic Swap)"]
    PUB -->|"Loi thuc dia"| RB["ROLLBACK ve v(N-1)"]
```

1. **Bật `MAINTENANCE_MODE`:** khóa tạm khay cần chỉnh để không ai mượn giữa lúc kỹ sư đang thao tác.
2. **Tạo bản nháp `DRAFT`:** hiệu chỉnh ống kính `(K, D)`, xác minh 4 thẻ AprilTag `36h11`, vẽ/gán mã từng hốc (`pocket_id`, `tool_code`, `tool_group`), chụp nền rỗng đa ảnh (`MAD baseline`), và học mẫu vật liệu cho Tầng 2.
3. **Bắt buộc `DRY-RUN`:** chạy kiểm chứng bản nháp trên bộ ảnh thực tế (khay rỗng, khay đủ đồ, thử 1 ca đặt lệch). Đạt hết sai số tái chiếu và không báo động giả mới chuyển `VERIFIED`.
4. **Hoán đổi nguyên tử `PUBLISH vN`:** yêu cầu **Re-Auth Admin**, lưu `arrays.npz` + `profile.json` + SHA-256 manifest, chuyển bản cũ sang `ARCHIVED`.
5. **Rollback tức thì:** chỉ 1 thao tác để lùi về `v(N-1)` nếu bản mới phát sinh lỗi tại xưởng.

---

## 2. Lõi Kiểm chứng Đa tầng (Physical-First Deterministic Core)

| Tầng kiểm chứng | Công nghệ / Thuật toán | Vai trò & Quyền hạn | Hiệu năng đo thật trên Pi 4 |
| :--- | :--- | :--- | :--- |
| **Tầng 1 — Hình học Xác định** | Hiệu chỉnh méo `(K, D)` → 4 AprilTag sub-pixel → Rectify `800×400 @ 2 px/mm` → `cv2.DIST_MASK_PRECISE` core/ring → Lọc bóng đổ Lambertian RGB-ratio (chỉ trên pixel đổi) → Quét dị vật `FOD` → Chống đổi tráo trực tiếp `before-vs-after` | **Quyền phủ quyết cơ khí tuyệt đối** (`MECHANICAL_HAZARD`, `FOD_DETECTED`, `UNDECLARED_SWAP_DETECTED`, `REVIEW_REQUIRED`) | `rect ≈ 21.35 ms`<br>`diff ≈ 71.11 ms`<br>`insp ≈ 185.05 ms` |
| **Tầng 2 — AI Vật liệu (Chọn lọc)** | `DeterministicTexturePatchBackend` (4×4 patch) hoặc `OnnxEmbeddingBackend` (`MobileNetV3-Small INT8`) | **Chỉ chạy trên hốc mới trả / nghi đổi tráo** để phủ quyết vật giả (`MATERIAL_SPOOF_SUSPECTED`). Không bao giờ ghi đè cảnh báo Tầng 1 | Tích hợp theo sự kiện (chưa chạy mọi khung) |
| **Tầng 3 — Đối soát 3 chiều** | Bảo toàn `Ledger ↔ Before ↔ After` (+ LoadCell integer snapping cho `BULK_BIN`) | Đưa ra quyết định chốt giao dịch & cờ `carousel_rotation_allowed` gửi xuống PLC | `< 1 ms` |
| **Optical Drift Monitor** *(lộ trình)* | Theo dõi độ sáng nền LED, sai số tái chiếu AprilTag (mm) và độ sắc nét theo tuần | Cảnh báo sớm *"Ống kính bẩn / Đèn LED suy giảm"* trước khi phát sinh báo lỗi giả | Chạy nền định kỳ |

### Lưu ý thực nghiệm trên Raspberry Pi 4 (ARM64)
- Cấu hình thắng cuộc: **`800×400 @ 2 px/mm`, `t=4`**: **`p50 = 550.25 ms` cho cả cặp 2 khung**, `~277 ms` cho khung `after`, **`RSS = 143.6 MB`**.
- Không dùng `1600×800 @ 4 px/mm` trên Pi 4 vì băng thông RAM LPDDR4 bị bão hòa (`p50 ≈ 2121 ms`, `RSS ≈ 210 MB`).
- Lệch khung hình **tuyệt đối không giao cho AI phỏng đoán** — giải quyết xác định bằng AprilTag + `(K, D)` trong `< 22 ms`.
