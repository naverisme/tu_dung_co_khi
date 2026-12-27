# Tủ Dụng cụ Cơ khí Thông minh (Smart Vertical Carousel — Raspberry Pi 4)

Hệ thống phần mềm điều khiển, kiểm định thị giác xác định và truy vết trách nhiệm cho tủ dụng cụ cơ khí công nghiệp, tối ưu chạy **24/7 trên Raspberry Pi 4 (ARM64 Linux, Python 3.11–3.12)**.

Cả **mã nguồn (`src/`)** lẫn **tài liệu (`docs/software/`)** đều được chia thành **4 thư mục tầng rành mạch, khớp 1-1**:

```text
src/                                  docs/software/
├── shared/                           ├── 00-architecture/   (tổng quan + 2 file .drawio)
├── layer1_hardware/     <─── 1-1 ───>├── 01-hardware-layer/ (PLC, Camera, RFID, LoadCell)
├── layer2_operation_logic/ <─ 1-1 ──>├── 02-operation-logic/ (Mượn/Trả FSM, Setup, Vision/AI)
├── layer3_data_security/  <── 1-1 ──>├── 03-data-and-security/ (SQLite WAL, RBAC, Mã lỗi)
└── layer4_interface/      <── 1-1 ──>├── 04-user-interface/ (HMI 3 vai trò, 24/7 Ops)
                                      └── decisions/         (ADR-001 → ADR-005)
```

---

## Tìm nhanh từng phần

| Bạn muốn xem gì? | Mở trực tiếp |
| :--- | :--- |
| **Thuật toán kiểm đếm đồ vật & chống vật giả** | [`src/layer2_operation_logic/vision/`](src/layer2_operation_logic/vision/) · [setup-and-vision.md](docs/software/02-operation-logic/setup-and-vision.md) |
| **Giao tiếp PLC (Bảo mật • Logic • Lựa chọn)** | [`src/layer1_hardware/plc/plc_bridge.py`](src/layer1_hardware/plc/plc_bridge.py) · [plc-communication.md](docs/software/01-hardware-layer/plc-communication.md) |
| **Camera, đèn LED, RFID/PIN, cảm biến** | [`src/layer1_hardware/`](src/layer1_hardware/README.md) · [camera-sensors-rfid.md](docs/software/01-hardware-layer/camera-sensors-rfid.md) |
| **Quy trình Mượn/Trả & Xử lý mọi lỗi** | [`src/layer2_operation_logic/`](src/layer2_operation_logic/README.md) · [workflows-borrow-return.md](docs/software/02-operation-logic/workflows-borrow-return.md) |
| **CSDL SQLite WAL, phân quyền RBAC, bảo mật** | [`src/layer3_data_security/`](src/layer3_data_security/README.md) · [database-and-rbac.md](docs/software/03-data-and-security/database-and-rbac.md) |
| **Giao diện web offline & bộ giả lập Pi 4** | [`src/layer4_interface/`](src/layer4_interface/README.md) · [hmi-and-ops.md](docs/software/04-user-interface/hmi-and-ops.md) |
| **Dữ liệu dùng chung & mã lỗi E1xx–E5xx** | [`src/shared/`](src/shared/) · [error-codes.md](docs/software/03-data-and-security/error-codes.md) |
| **Bản đồ tài liệu & lộ trình việc cần làm** | [docs/README.md](docs/README.md) · [docs/ROADMAP.md](docs/ROADMAP.md) |

---

## Số liệu Đo thực tế trên Raspberry Pi 4 (ARM64)

- **Kiểm thử 11 kịch bản giả lập + ảnh thật `test1`:** **`11 / 11` đạt** (`p50 = 471.2 ms`, `p95 = 500.01 ms`).
- **Cấu hình tối ưu cho Pi 4 (`800×400 @ 2 px/mm`, `t=4`):**
  - `p50 = 550.25 ms` cho cả cặp 2 khung (`~277 ms` cho khung `after`)
  - Định vị AprilTag + nắn phẳng: **`21.35 ms`** | So khớp trực tiếp: `71.11 ms` | Kiểm định hốc: `185.05 ms`
  - RAM thường trú: **`RSS = 143.6 MB`**

---

## Cài đặt & Chạy Kiểm thử

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -q
python scripts/kiem_toan_src.py
```

Chạy máy chủ FastAPI độc lập (`http://127.0.0.1:8000` và `/v2-quantity`):

```powershell
python run_server.py
```

Thư mục dữ liệu runtime của setup mặc định là `runtime_data/vision_setup_profiles` và có thể ghi đè qua biến môi trường `VISION_RUNTIME_DIR`.

> **An toàn & lưu trữ:** Toàn bộ nguyên mẫu cũ v1 (trước khi tách 4 tầng) đã được cất an toàn tại `.archive/legacy_v1_prototype/` trên máy cục bộ và **vẫn còn trong lịch sử Git (`4d4a7e7`)**. Không commit `data/custody.db*`, `data/evidence/`, `data/images_data/`, `scratch_crops/`, `runtime_data/`, `.archive/`.
