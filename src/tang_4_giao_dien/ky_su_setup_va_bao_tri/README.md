# Giao diện Kỹ sư Setup & Bảo trì (`ky_su_setup_va_bao_tri/`)

**Đối tượng:** `ADMIN / ENGINEER` — cài đặt khay mới, chẩn đoán phần cứng trực tiếp và vận hành tủ 24/7.

- **Kênh mạng:** Admin VLAN / allowlist IP quản trị (HTTPS) hoặc tại tủ.
- **4 màn hình chính:**
  1. Setup Wizard có cổng kiểm duyệt (`MAINTENANCE_MODE → DRAFT → DRY-RUN → VERIFIED → PUBLISH vN / ROLLBACK`).
  2. Chẩn đoán trực tiếp I/O (`DI0..DI7`, `IR0..IR5`, test bật đèn LED, live camera + 4 AprilTag).
  3. Quản trị người dùng, cấp/đổi thẻ RFID và phân quyền RBAC.
  4. Sức khỏe Pi 4 (CPU, nhiệt độ SoC, RAM, đĩa trống), Backup/Restore và xuất hộp đen sự cố `.zip`.
- **Bảo mật:** `Password + TOTP offline + Re-Auth`, idle timeout `10 phút`.
- **Trạng thái hiện tại:** khung chờ triển khai (Giai đoạn 4 trong [LO_TRINH.md](../../../docs/LO_TRINH.md)).
