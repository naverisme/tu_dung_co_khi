# Bản đồ Tài liệu · Tủ Dụng cụ Cơ khí Thông minh (Raspberry Pi 4)

Đây là **điểm vào duy nhất** của toàn bộ tài liệu kỹ thuật dự án. Để tránh phân tán và lạc hướng khi mở rộng, tài liệu phần mềm được tổ chức chặt chẽ theo **4 tầng cốt lõi**, mỗi tầng tách rõ **lý thuyết → quy trình → xử lý lỗi → cấu hình**.

---

## 1. Tài liệu Kiến trúc Phần mềm (Chính — `docs/software/`)

| Tầng / Nhóm | Tài liệu | Nội dung cốt lõi |
| :--- | :--- | :--- |
| **Theo dõi tiến độ** | [ROADMAP.md](ROADMAP.md) | Checklist đầu việc đã xong và cần xây dựng theo từng tầng |
| **00. Kiến trúc tổng thể** | [system-overview.md](software/00-architecture/system-overview.md) | Bản đồ 4 tầng + 8 mặt phẳng tủ công nghiệp, 6 luật liên kết cứng, sơ đồ Mermaid |
| **00. Sơ đồ gốc (.drawio)** | [industrial_cabinet_architecture.drawio](software/00-architecture/diagrams/industrial_cabinet_architecture.drawio)<br>[plc_layer_architecture.drawio](software/00-architecture/diagrams/plc_layer_architecture.drawio) | File gốc mở/sửa trực tiếp trên [app.diagrams.net](https://app.diagrams.net/) |
| **01. Tầng Thiết bị & PLC** | [plc-communication.md](software/01-hardware-layer/plc-communication.md)<br>[camera-sensors-rfid.md](software/01-hardware-layer/camera-sensors-rfid.md) | Bảo mật/Logic/Lựa chọn PLC, bản đồ thanh ghi Single-Writer, Camera, RFID, LoadCell, Cabinet I/O |
| **02. Tầng Logic Vận hành** | [workflows-borrow-return.md](software/02-operation-logic/workflows-borrow-return.md)<br>[setup-and-vision.md](software/02-operation-logic/setup-and-vision.md) | Máy trạng thái mượn/trả, ma trận xử lý mọi lỗi, quy trình Setup `DRAFT → ACTIVE`, Vision đa tầng |
| **03. Dữ liệu & Bảo mật** | [database-and-rbac.md](software/03-data-and-security/database-and-rbac.md)<br>[error-codes.md](software/03-data-and-security/error-codes.md) | Schema SQLite WAL (`synchronous=FULL`), phân quyền 4 vai trò, Audit chuỗi băm, mã lỗi `E1xx–E5xx` |
| **04. Giao diện & 24/7 Ops** | [hmi-and-ops.md](software/04-user-interface/hmi-and-ops.md) | HMI công nghiệp 3 vai trò (Qt6 vs Kiosk), vận hành 24/7 trên Pi 4 (OverlayFS, Watchdog, Backup, OTA A/B) |
| **Quyết định Kiến trúc** | [0001-architecture-decisions.md](software/decisions/0001-architecture-decisions.md) | 5 quyết định kỹ thuật (`ADR-001` đến `ADR-005`) ghi rõ lý do chọn/loại phương án |

---

## 2. Quy ước Lưu trữ Sơ đồ & Tài liệu

- **Sơ đồ để xem nhanh trên GitHub:** nhúng trực tiếp bằng khối `mermaid` trong các file `.md`.
- **Sơ đồ kỹ thuật chi tiết để chỉnh sửa:** lưu file gốc `.drawio` trong [`software/00-architecture/diagrams/`](software/00-architecture/diagrams/).
- **Quyết định thay đổi kiến trúc:** luôn ghi thêm một mục ADR mới vào `software/decisions/` thay vì sửa ngầm thiết kế.
- **Bảo vệ ranh giới module:** mọi luật liên kết được khóa tự động bởi [`tests/test_architecture_boundaries.py`](../tests/test_architecture_boundaries.py).

---

## 3. Lưu trữ Nguyên mẫu Cũ

Bộ tài liệu phân tích nhóm 8 trụ cột DCA cũ (`docs/dca/` & `docs-clarifications.md`) đã được cất gọn khỏi cây làm việc chính vào `.archive/legacy_v1_prototype/docs_dca/` (local) và vẫn lưu giữ nguyên vẹn trong lịch sử Git (commit `e8bc0eb` và `4d4a7e7`) để tránh gây nhầm lẫn với kiến trúc 4 tầng hiện hành.
