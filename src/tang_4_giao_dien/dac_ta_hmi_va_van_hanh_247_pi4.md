# Đặc tả con: Giao diện HMI & Vận hành Thiết bị 24/7 trên Raspberry Pi 4 (`tang_4_giao_dien/`)

> Tiêu chuẩn triển khai thiết bị công nghiệp (Embedded Industrial Appliance) cho toàn bộ Tầng 4 trên Raspberry Pi 4 chạy 24/7 không người trông.

---

## 1. Cấu hình `systemd` Service Chuẩn (`toolcabinet.service`)
```ini
[Unit]
Description=Smart Mechanical Tool Cabinet (4-Layer Appliance)
After=network.target time-sync.target
StartLimitIntervalSec=60
StartLimitBurst=5

[Service]
Type=notify
User=cabinet
Group=cabinet
WorkingDirectory=/opt/cabinet/current
ExecStart=/opt/cabinet/current/.venv/bin/python /opt/cabinet/current/run_server.py
Restart=always
RestartSec=3
WatchdogSec=15
MemoryMax=512M
CPUQuota=350%
Environment=VISION_RUNTIME_DIR=/var/lib/cabinet/runtime
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=/var/lib/cabinet
SupplementaryGroups=video dialout gpio

[Install]
WantedBy=multi-user.target
```

## 2. Hardening Hệ điều hành Raspberry Pi 4 (5 Lớp Chống hỏng 24/7)
| Hạng mục | Cấu hình chuẩn | Mục đích |
| :--- | :--- | :--- |
| **Chống hỏng OS khi mất điện** | `OverlayFS` Read-Only `/` + phân vùng RW riêng `/var/lib/cabinet` | Rút điện ngang không bao giờ làm hỏng Linux |
| **Hardware Watchdog** | Kích hoạt `/dev/watchdog` (`BCM2711`, `RuntimeWatchdogSec=10s`) | Kernel treo cứng → phần cứng tự reset sạch |
| **Chuẩn thời gian ngoại tuyến** | Module **RTC `DS3231`** + `chrony` | Mất mạng 100% vẫn giữ giờ đúng cho `audit_logs` |
| **Khóa cổng USB & Mạng** | `USBGuard` (chỉ nhận Camera + RFID đã whitelist), `nftables` mặc định `DROP` mọi kết nối ngoài vào | Chống cắm USB lạ / tấn công từ LAN xưởng |
| **Tách user OS** | `cabinet` chạy dịch vụ (không `sudo`), `kiosk` chỉ mở màn hình | Màn hình Kiosk không đọc được DB hay file khóa |

## 3. Gói Chẩn đoán Hộp đen (`Black-Box .zip` tại `SCR-ENG-04`)
- **Bao gồm:** `system_metrics.json`, `systemd_journal_last_500.log`, `plc_state_edges.log`, `health_ready.json`, `10` ảnh lỗi gần nhất (đã che mặt nếu bật Face AI), và bản sao `profile.json` đang active.
- **Danh sách BẮT BUỘC tẩy bỏ (Secret Scrubbing):** `pin`, `pin_hash`, `password_hash`, `totp_secret_enc`, `token_hash`, `/etc/cabinet/master.key`, biến môi trường chứa `KEY|SECRET|TOKEN|PASS`.

## 4. Cập nhật Ký số A/B & Tự Hoàn nguyên (`Signed Update + Auto-Rollback`)
```mermaid
flowchart LR
    PKG["Goi update_vN.tar.gz + update.sig (Ed25519)"] --> VER{"Xac minh chu ky cong khai"}
    VER -->|"Sai"| REJ["Tu choi (E502), giu nguyen ban cu"]
    VER -->|"Dung"| SLOT["Giai nen vao khe du phong (/opt/cabinet/slot_b)"]
    SLOT --> SW["Doi symlink current -> slot_b & restart systemd"]
    SW --> POST{"Qua POST /health/ready trong 30s?"}
    POST -->|"Co"| OK["Chot ban moi, giu slot_a de du phong"]
    POST -->|"Khong"| RB["Tu dong lui symlink ve slot_a & restart"]
```

## 5. Ma trận Kiểm thử Nghiệm thu (`TC-OPS-*`)
| Mã TC | Kịch bản | Kết quả bắt buộc |
| :---: | :--- | :--- |
| `TC-OPS-01` | Rút điện đột ngột khi `/` ở chế độ `OverlayFS RO` | Khởi động lại sạch, OS và DB nguyên vẹn |
| `TC-OPS-02` | Treo cứng tiến trình app `> 15s` | `systemd` tự khởi động lại nhờ `WatchdogSec=15s` |
| `TC-OPS-03` | Rút mạng Internet rồi khởi động lại Pi 4 | Giờ hệ thống đúng theo RTC `DS3231` (không về 1970) |
| `TC-OPS-04` | Cắm USB flash lạ khi tủ đang chạy | `USBGuard` chặn mount, ghi log bảo mật |
| `TC-OPS-05` | Xuất gói hộp đen `.zip` và quét từ khóa nhạy cảm | `0` chuỗi secret/hash/PIN bị lọt |
| `TC-OPS-06` | Nạp gói update sai chữ ký `Ed25519` | Từ chối `E502`, tủ không dừng |
| `TC-OPS-07` | Nạp gói update hợp lệ nhưng cố tình fail `POST` | Tự lùi về `slot_a` trong `<= 35s` |
| `TC-OPS-08` | Chạy soak test liên tục `24h` với giả lập `1 tx/phút` | `RSS` không tăng rò rỉ (`delta < 30 MB`), `SoC < 75°C` |
