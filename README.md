# Tủ Dụng cụ Cơ khí Thông minh (Smart Vertical Carousel — Raspberry Pi 4)

Hệ thống phần mềm điều khiển, kiểm định thị giác xác định và truy vết trách nhiệm cho tủ dụng cụ cơ khí công nghiệp, tối ưu chạy **24/7 trên Raspberry Pi 4 (ARM64 Linux, Python 3.11–3.12)**.

> **Bắt đầu từ đây:** Mở [Bản đồ Tài liệu (`docs/README.md`)](docs/README.md) hoặc [Lộ trình phát triển (`docs/ROADMAP.md`)](docs/ROADMAP.md).

---

## Kiến trúc 4 Tầng Phần mềm

| Tầng | Tài liệu chính | Mô tả ngắn |
| :--- | :--- | :--- |
| **00. Kiến trúc & Sơ đồ** | [system-overview.md](docs/software/00-architecture/system-overview.md) | 4 tầng + 8 mặt phẳng tủ công nghiệp, 6 luật liên kết cứng, 2 file `.drawio` gốc |
| **01. Thiết bị & PLC** | [plc-communication.md](docs/software/01-hardware-layer/plc-communication.md) · [camera-sensors-rfid.md](docs/software/01-hardware-layer/camera-sensors-rfid.md) | PLC Single-Writer (Bảo mật • Logic • Lựa chọn), Camera khóa AE/AWB/AF, RFID/PIN, LoadCell |
| **02. Logic Vận hành** | [workflows-borrow-return.md](docs/software/02-operation-logic/workflows-borrow-return.md) · [setup-and-vision.md](docs/software/02-operation-logic/setup-and-vision.md) | FSM Mượn/Trả, ma trận xử lý mọi lỗi, Setup `DRAFT → ACTIVE`, Vision đa tầng |
| **03. Dữ liệu & Bảo mật** | [database-and-rbac.md](docs/software/03-data-and-security/database-and-rbac.md) · [error-codes.md](docs/software/03-data-and-security/error-codes.md) | 1 SQLite WAL (`synchronous=FULL`), RBAC 4 vai trò, Audit chuỗi băm, mã lỗi `E1xx–E5xx` |
| **04. Giao diện & 24/7 Ops** | [hmi-and-ops.md](docs/software/04-user-interface/hmi-and-ops.md) | HMI 3 vai trò (Qt6 vs Kiosk), OverlayFS RO, HW Watchdog, RTC, Backup, Update A/B |
| **Quyết định kỹ thuật** | [0001-architecture-decisions.md](docs/software/decisions/0001-architecture-decisions.md) | `ADR-001` đến `ADR-005` |

---

## Số liệu Đo thực tế trên Raspberry Pi 4 (ARM64)

Bản lõi đối chứng [`src/vision_v2/`](src/vision_v2/) đã chạy thật trên Raspberry Pi 4 (Release `v2-rpi4-sim-1`):
- **Kiểm thử kịch bản giả lập + ảnh thật `test1`:** **`11 / 11` đạt** (`p50 = 471.2 ms`, `p95 = 500.01 ms`).
- **Cấu hình tối ưu cho Pi 4 (`800×400 @ 2 px/mm`, `t=4`):**
  - `p50 = 550.25 ms` cho cả cặp 2 khung (`~277 ms` cho khung `after`)
  - Định vị AprilTag + nắn phẳng: **`21.35 ms`** | So khớp trực tiếp: `71.11 ms` | Kiểm định hốc: `185.05 ms`
  - RAM thường trú: **`RSS = 143.6 MB`**

---

## Cấu trúc Thư mục

```text
├── docs/
│   ├── README.md                      # Bản đồ tài liệu duy nhất
│   ├── ROADMAP.md                     # Theo dõi tiến độ theo 4 giai đoạn
│   ├── software/                      # Tài liệu 4 tầng + sơ đồ .drawio + ADR
│   └── dca/                           # Lưu trữ hồ sơ nhóm 8 trụ cột DCA cũ
├── src/
│   ├── vision_v2/                     # Lõi kiểm soát số lượng xác định (tham chiếu Pi 4)
│   ├── core/                          # Thành phần kiểm định cũ
│   ├── ai_vision/                     # Thuật toán thị giác & setup runner
│   └── system/                        # FastAPI server, Modbus cũ & giao diện web offline
├── config/                            # Hồ sơ khay & cấu hình hiệu chuẩn
├── scripts/                           # 7 script vận hành, benchmark & kiểm toán mã
└── tests/                             # Kiểm thử tự động + test ranh giới kiến trúc
```

---

## Cài đặt & Chạy Kiểm thử

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -q
python scripts/kiem_toan_src.py
```

Chạy máy chủ FastAPI nội bộ (`http://127.0.0.1:8000` và `/v2-quantity`):

```powershell
python run_server.py
```

Thư mục dữ liệu runtime của setup mặc định là `runtime_data/vision_setup_profiles` và có thể ghi đè qua biến môi trường `VISION_RUNTIME_DIR`.

> **An toàn dữ liệu:** Không commit `data/custody.db*`, `data/evidence/`, `data/images_data/`, `scratch_crops/`, `runtime_data/`, `.archive/`, hoặc thông tin đăng nhập. Toàn bộ đã được chặn trong `.gitignore`.
