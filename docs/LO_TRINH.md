# Lộ trình Phát triển Phần mềm (ROADMAP)

Theo dõi trạng thái thực tế của từng đầu việc từ **lõi đã kiểm chứng (`src/tang_2_logic_va_thi_giac/`)** đến **hệ thống tủ công nghiệp chạy 24/7 trên Raspberry Pi 4**.

> Cập nhật trạng thái `[x]` chỉ khi đã có kiểm thử tự động hoặc bằng chứng đo đạc thực nghiệm.

---

## Giai đoạn 0 — Nền tảng & Lõi Vision V2 (Đã hoàn thành)

- [x] Chuẩn hóa cấu trúc dự án, `pyproject.toml`, `requirements.txt`, `requirements-rpi4.txt`.
- [x] Tách và đồng vị trí toàn bộ mã nguồn `src/` thành 4 thư mục tầng tiếng Việt (`tang_1_phan_cung`, `tang_2_logic_va_thi_giac` gồm tách riêng `thi_giac_do_vat/` và `thi_giac_khuon_mat/`, `tang_3_du_lieu_bao_mat`, `tang_4_giao_dien`) + `dung_chung/`, gom gọn `tests/`, `scripts/`, cấu hình mẫu vào đúng thư mục sở hữu và khớp 1-1 với `docs/`.
- [x] Lõi kiểm soát số lượng xác định [`src/tang_2_logic_va_thi_giac/thi_giac_do_vat/`](../src/tang_2_logic_va_thi_giac/thi_giac_do_vat/README.md) (Tầng 1 Hình học, chống bóng đổ Lambertian, chống đổi tráo trực tiếp `before-vs-after`, Tầng 2 AI vật liệu Veto, Đối soát 3 chiều, `BULK_BIN` LoadCell snapping).
- [x] `CustodyLedgerV2` (SQLite WAL), `ProfileStore` nguyên tử (SHA-256), `LockedCameraCapturer`, `PlcInterlockBridge` (Watchdog 500 ms, Nonce, Thru-Beam Z, Write-then-Readback).
- [x] Đóng gói & chạy thật trên **Raspberry Pi 4 ARM64**: đạt `11/11` kịch bản giả lập (`p50 = 471.2 ms`), cấu hình tối ưu `800×400 @ 2 px/mm` (`p50 = 550.25 ms / 2 khung`, `rect = 21.35 ms`, `RSS = 143.6 MB`).
- [x] Khóa ranh giới kiến trúc bằng `src/dung_chung/tests/test_ranh_gioi_kien_truc.py`.

---

## Giai đoạn 1 — Tầng 1: Điều khiển Phần cứng & PLC (`01-hardware-layer/`)

- [ ] Mở rộng `PlcInterlockBridge` thành `PlcWorker` 1 luồng duy nhất (đọc gộp `DI 0..7` + `IR 0..5` mỗi `50 ms`, bắt tay `CMD_SEQ → ACK_SEQ`, nhịp tim 2 chiều `200 ms / 600 ms`, reconnect giãn dần `0.5s → 5s`).
- [ ] Hoàn thiện `SimPlcTransport` có độ trễ vật lý + bơm sự cố (`E_STOP`, `LIGHT_CURTAIN`, `THRU_BEAM_Z`, `corrupt_readback`, `drop_connection`).
- [ ] Tách toàn bộ IP, cổng, baudrate và bảng ánh xạ thanh ghi Modbus ra file cấu hình `config/plc_map.json`.
- [ ] Xây dựng `IdentityAdapter` chuẩn cho đầu đọc thẻ **RFID / QR + PIN** (và adapter Face AI tùy chọn chạy tuần tự, tắt khi Vision chạy).
- [ ] Hoàn thiện driver `Camera & LED` cho V4L2/libcamera thật trên Pi 4 (khóa AE/AWB/AF/Gain) và driver LoadCell (`NAU7802`/`HX711`).

---

## Giai đoạn 2 — Tầng 3: Dữ liệu Hợp nhất & Bảo mật (`03-data-and-security/`)

- [ ] Hợp nhất schema SQLite WAL (`synchronous = FULL`, `foreign_keys = ON`) gồm: `users`, `auth_sessions`, `trays`, `tray_profile_versions`, `pockets`, `evidence_files`, `active_sessions (lock_id=1)`, `transactions`, `discrepancies`, `audit_logs`.
- [ ] Kích hoạt Trigger `APPEND_ONLY` cấm `UPDATE`/`DELETE` trên `transactions` và `audit_logs` + chuỗi băm `prev_hash → row_hash` kèm lệnh `verify-chain`.
- [ ] Triển khai xác thực `Argon2id` cho PIN/Password, `TOTP` offline cho Admin, khóa tạm sau 5 lần sai, `Re-Auth` 60s cho lệnh nhạy cảm, luật `No Self-Approval`.
- [ ] Xây dựng `EvidenceStore` ngoài đĩa kèm SHA-256 và chính sách tự dọn đĩa (`PASS_30D`, `INCIDENT_180D`, `LEGAL_HOLD`).

---

## Giai đoạn 3 — Tầng 2: Logic Vận hành, Setup & Tối ưu Pi 4 (`02-operation-logic/`)

- [ ] Xây dựng `Operational Session FSM` hoàn chỉnh (`BOOT_RECOVERY`, `Single-Flight Lock`, `Retry-Once`, `SELF_FIX_LOOP ≤ 2`, `DOOR_TIMEOUT`, phục hồi sập nguồn).
- [ ] Xây dựng `Setup & Commissioning Workflow` (`MAINTENANCE_MODE` → `DRAFT` → `DRY-RUN` → `VERIFIED` → `PUBLISH vN` / `ROLLBACK`).
- [ ] Xây dựng `Optical Drift Monitor` (theo dõi độ sáng nền LED, sai số tái chiếu AprilTag và độ sắc nét theo tuần).
- [ ] Tối ưu hàm kiểm định hốc `insp` trên Pi 4 từ `~185 ms` xuống `< 80 ms` (loại `sqrt` thừa, lấy mẫu độ sáng theo bước nhảy).
- [ ] Nạp model `MobileNetV3-Small INT8` thật (`.onnx`) vào `OnnxEmbeddingBackend` và đánh giá trên mẫu vật giả thực tế.

---

## Giai đoạn 4 — Tầng 4: Giao diện Công nghiệp & Vận hành 24/7 (`04-user-interface/`)

- [ ] Chốt phương án HMI (Native `PySide6/Qt6` tại tủ hoặc `Kiosk + Admin LAN` có cổng quản trị riêng).
- [ ] Xây dựng 3 màn hình tách biệt: `Operator` (Local-Only), `Supervisor` (Hàng đợi sai lệch + giải tỏa), `Engineer/Admin` (Setup Wizard + Live I/O PLC Diagnostics).
- [ ] Cấu hình Raspberry Pi 4 chạy 24/7: `OverlayFS` Read-Only RootFS, Hardware Watchdog (`/dev/watchdog`), `RTC DS3231` + `chrony`, `USBGuard`, `nftables`, `systemd` services.
- [ ] Xây dựng tác vụ nền `Housekeeping` (`WAL checkpoint`, online `sqlite3.backup()`, kiểm tra nhiệt độ/đĩa), nút xuất hộp đen lỗi `.zip`, và cập nhật ký số `Ed25519` A/B tự hoàn nguyên.
- [x] Đã bọc `pytest.importorskip` cho test bundle Desktop trong `src/tang_4_giao_dien/bang_kiem_chung_va_mo_phong/tests/test_giao_dien_va_mo_phong.py` để bộ test gói Pi 4 chạy sạch 100% pass.
