# Tổng quan Kiến trúc Hệ thống (4 Tầng Cốt lõi & 8 Mặt phẳng Tủ Công nghiệp)

Mục tiêu kiến trúc: vận hành **24/7 ổn định trên Raspberry Pi 4 (ARM64 Linux)**, không phụ thuộc HTTP loopback nội bộ, dễ tách nhỏ để phát triển/kiểm thử từng phần nhưng khóa chặt liên kết bằng hợp đồng cứng.

- **Sơ đồ gốc có thể chỉnh sửa (.drawio):**
  - [industrial_cabinet_architecture.drawio](diagrams/industrial_cabinet_architecture.drawio) — Trang 1: Tổng thể 8 Mặt phẳng; Trang 2: Phân quyền, Session FSM & PLC Single-Writer.
  - [plc_layer_architecture.drawio](diagrams/plc_layer_architecture.drawio) — Trang 1: Tầng PLC (Bảo mật • Logic • Lựa chọn); Trang 2: 4 tầng mở rộng thêm 1 cấp.

---

## 1. Bản đồ Tổng thể (Modular Monolith 2 Chiều)

```mermaid
flowchart TB
    subgraph L4["TẦNG 4 — GIAO DIỆN TƯƠNG TÁC (HMI / Kiosk / Optional Web LAN)"]
        UI_OP["Operator HMI (Tại tủ / Local-Only)"]
        UI_SUP["Supervisor HMI (Sai lệch & Báo cáo)"]
        UI_ADM["Engineer HMI (Setup & Live I/O)"]
    end

    subgraph L2["TẦNG 2 — LOGIC VẬN HÀNH & KIỂM ĐỊNH"]
        W1["W1: Quy trình Mượn/Trả (Session FSM)"]
        W2["W2: Quy trình Setup (Draft -> Active / Rollback)"]
        W3["W3: Ngoại lệ & Kiểm toán (Discrepancy)"]
        VIS["Lõi Kiểm chứng: Hình học T1 + AI Vật liệu T2 + Đối soát T3"]
    end

    subgraph IPC["XƯƠNG SỐNG NỘI BỘ (Internal IPC — < 1 ms, Không cần HTTP)"]
        BUS["Typed Command Bus | Event Pub/Sub | Zero-Copy Frame Channel"]
    end

    subgraph L1["TẦNG 1 — ĐIỀU KHIỂN PHẦN CỨNG (HAL & Drivers)"]
        PLC["PLC Modbus Worker (Single-Writer)"]
        CAM["Camera & LED Driver (Locked AE/AWB/AF)"]
        ID["RFID / QR / PIN (+ Face tùy chọn tuần tự)"]
        IO["LoadCell / Đèn tháp / Còi / UPS / SIM"]
    end

    subgraph L3["TẦNG 3 — LƯU TRỮ, BẢO MẬT & 24/7 OPS (Duy nhất)"]
        SEC["Vành đai Bảo mật & RBAC (Argon2id / TOTP / Re-Auth)"]
        DB["1 SQLite WAL (synchronous=FULL) + Hash-Chained Audit"]
        STOR["Evidence Store (SHA-256 + Retention) & Profile Store vN"]
    end

    UI_OP --> SEC
    UI_SUP --> SEC
    UI_ADM --> SEC
    SEC --> W1
    SEC --> W2
    SEC --> W3

    W1 --> BUS
    W2 --> BUS
    W3 --> BUS
    BUS --> VIS
    BUS --> PLC
    BUS --> CAM
    BUS --> ID
    BUS --> IO

    W1 --> DB
    W2 --> STOR
    W3 --> DB
    VIS --> STOR
```

---

## 2. Ánh xạ từ 4 Tầng Cốt lõi sang 8 Mặt phẳng Tủ Công nghiệp

| Tầng cốt lõi | Mặt phẳng tủ công nghiệp tương ứng | Trách nhiệm chính |
| :--- | :--- | :--- |
| **Tầng 1 — Phần cứng & Thiết bị** | Mặt phẳng 1 (Embedded Appliance OS) + Mặt phẳng 2 (HAL & Drivers) | OverlayFS RO, HW Watchdog, RTC DS3231, USBGuard, PLC Worker, Camera/LED, RFID, LoadCell, UPS, Full SIM |
| **Tầng 2 — Logic Vận hành & Kiểm định** | Mặt phẳng 3 (Internal IPC) + Mặt phẳng 4 (Master FSM & 3 Workflows) + Mặt phẳng 5 (Verification & Drift) | Command/Event Bus nội bộ, POST, W1/W2/W3, Tầng 1 Hình học, Tầng 2 AI Vật liệu, Đối soát 3 chiều, Optical Drift |
| **Tầng 3 — Lưu trữ & Bảo mật** | Mặt phẳng 7 (Unified Data, Security & Forensics) | 1 SQLite WAL duy nhất, RBAC/Re-Auth/No Self-Approval, Append-Only Audit chuỗi băm, Evidence/Profile Store |
| **Tầng 4 — Giao diện & Vòng đời** | Mặt phẳng 6 (Industrial HMI) + Mặt phẳng 8 (24/7 Lifecycle & Northbound) | 3 màn hình vai trò, Housekeeping, Online Backup, Black-Box `.zip`, OTA/USB A/B, Outbox ERP/OPC-UA (tùy chọn) |

---

## 3. Sáu Luật Liên kết Cứng (Linking Constitution)

1. **Phụ thuộc 1 chiều, cấm vòng tròn:** `HMI → Security → Workflows (W1/W2/W3) → Core Modules → Data/Ops`. Các module lõi (Vision, PLC, Identity, Ledger) **cấm gọi chéo nhau**; chỉ tầng Workflow nối chúng lại.
2. **Chỉ giao tiếp qua Mặt tiền Công khai (`contract.py` + `service.py`):** cấm import trực tiếp vào thư mục `_internal/` của phân hệ khác.
3. **Chủ sở hữu dữ liệu đơn nhất (Single Table Ownership):** dùng chung 1 file SQLite WAL để bảo toàn ACID, nhưng mỗi bảng chỉ đúng 1 phân hệ được quyền ghi (`users` → Identity; `active_sessions` → W1; `trays/profiles` → W2; `pockets/transactions/discrepancies` → Custody; `audit_logs` → Audit Spine).
4. **Hợp đồng bất biến & Mã lỗi thống nhất:** cấm truyền `dict` tự do giữa các tầng; bắt buộc dùng `@dataclass(frozen=True)` và bảng mã lỗi `E1xx–E5xx` ([error-codes.md](../03-data-and-security/error-codes.md)).
5. **Thứ bậc Quyền Phủ quyết An toàn (Safety Dominance):**
   1. An toàn cứng PLC (`E-Stop`, `Light Curtain`, `Thru-Beam Z`, `Watchdog`) — *quyền chặn tối thượng*.
   2. Vision Tầng 1 Hình học xác định (`MECHANICAL_HAZARD`, `FOD_DETECTED`, `REVIEW_REQUIRED`) — *khóa xoay cơ khí*.
   3. Vision Tầng 2 AI Vật liệu (`MATERIAL_SPOOF_SUSPECTED`) — *phủ quyết vật giả, sinh phiếu sai lệch*.
   4. Nghiệp vụ người dùng (`W1`/`W3`) — *không bao giờ được đè cấp 1 và cấp 2*.
6. **Kiểm tra tự động bằng AST:** mọi vi phạm import chéo hoặc thiếu ranh giới an toàn phải bị chặn ngay trong `pytest` qua [`tests/test_architecture_boundaries.py`](../../../tests/test_architecture_boundaries.py).
