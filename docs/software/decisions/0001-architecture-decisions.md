# Quyết định Kiến trúc (Architecture Decision Records — ADR)

Ghi lại lý do kỹ thuật của các quyết định nền tảng để sau này mở rộng không vô tình sửa ngược lại thiết kế đúng.

---

## ADR-001: Modular Monolith 2 Chiều thay vì Microservices trên Raspberry Pi 4
- **Trạng thái:** Accepted (2026-12)
- **Bối cảnh:** Đề xuất tách từng phân hệ (AI, Người dùng, PLC, Vận hành) thành các dịch vụ HTTP/API có bảo mật riêng.
- **Quyết định:** Dùng **1 tiến trình Modular Monolith**, chỉ đặt **1 vành đai Bảo mật/API duy nhất**, bên trong giao tiếp qua Typed Command/Event Bus + Zero-Copy NumPy.
- **Lý do:** Microservices trên Pi 4 đốt thêm 400–500 MB RAM, mất 50–150 ms chi phí serialize ảnh qua HTTP, làm vỡ giao dịch SQLite ACID và nhân bản logic bảo mật dễ sinh lỗ hổng.

## ADR-002: Gộp 1 CSDL SQLite WAL (`synchronous = FULL`) thay vì tách DB người dùng & DB đồ vật
- **Trạng thái:** Accepted (2026-12)
- **Quyết định:** Gộp toàn bộ `users`, `trays/profiles`, `pockets`, `active_sessions`, `transactions`, `discrepancies`, `audit_logs` vào **1 file SQLite WAL duy nhất**, kèm khóa chủ sở hữu ghi đơn nhất (Single Table Ownership).
- **Lý do:** Tủ dụng cụ yêu cầu Chain of Custody nguyên tử (ACID). Tách 2 DB vật lý làm mất khóa ngoại và sinh giao dịch mồ côi nếu mất điện giữa 2 lần ghi.

## ADR-003: Hình học Xác định (Tầng 1) + AI Vật liệu chọn lọc (Tầng 2)
- **Trạng thái:** Accepted (2026-12)
- **Quyết định:** Xử lý lệch khung hình, tràn viền cơ khí (`MECHANICAL_HAZARD`) và dị vật (`FOD`) bằng hiệu chỉnh `(K, D)` + AprilTag + đo khoảng cách xác định ở Tầng 1. AI vật liệu (`MobileNetV3-Small INT8 ONNX`) chỉ chạy có chọn lọc trên hốc mới trả/đổi tráo để phủ quyết vật giả (`MATERIAL_SPOOF_SUSPECTED`).
- **Lý do:** Đo thật trên Pi 4: định vị & nắn phẳng hình học chỉ tốn `21.35 ms` và xác định 100%, không bị ảo giác AI ở quyết định an toàn cơ khí.

## ADR-004: RFID/PIN làm kênh xác thực chính; Face AI chỉ là tùy chọn tuần tự
- **Trạng thái:** Accepted (2026-12)
- **Quyết định:** Dùng **RFID/QR + PIN** làm chuẩn xác thực bắt buộc. Nếu bật Face AI, chỉ chạy tuần tự lúc cửa đóng và giải phóng tài nguyên trước khi kiểm tra khay.
- **Lý do:** Môi trường xưởng cơ khí có khẩu trang, kính bảo hộ, dầu mỡ và ngược sáng khiến Face AI dễ từ chối sai; chạy song song với Vision trên Pi 4 gây quá tải RAM và thermal throttling.

## ADR-005: PLC Single-Writer + Cổng AND An toàn Cứng
- **Trạng thái:** Accepted (2026-12)
- **Quyết định:** Phân tách cứng vùng ghi (`PLC → DI/IR`, `Pi → Coil/HR`), bắt tay bằng `CMD_SEQ → ACK_SEQ`, đọc ngược `Write-then-Readback` trước khi kích cờ, Watchdog 2 chiều `200 ms / 600 ms`, và đấu `E-Stop` / `Light Curtain` / `Thru-Beam Z` trực tiếp vào cổng AND phần cứng trong PLC.
- **Lý do:** Linux/Python trên Pi 4 không phải Safety PLC. Khi Pi treo hoặc đứt cáp mạng, phần cứng vẫn phải ngắt motor trong `< 20 ms`.
