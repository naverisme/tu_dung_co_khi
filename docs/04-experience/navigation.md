# Luồng Điều hướng Giao diện (Navigation Flow)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Dự thảo kỹ thuật (Draft) |
| **Trụ cột DCA** | `04-experience` |
| **Phạm vi áp dụng** | Bản đồ điều hướng các màn hình ứng dụng Kiosk Web UI |
| **Mã định danh liên quan** | `NAV-001` đến `NAV-008` |
| **Người chịu trách nhiệm** | Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Bản đồ Điều hướng Tổng thể (Screen Navigation Wireflow)

```mermaid
graph TD
    SCR_IDLE["UI-SCR-001: Màn hình Chờ / Nhận diện Face"]
    SCR_WORKER["UI-SCR-002: Menu Chính Công nhân"]
    SCR_SUPERVISOR["UI-SCR-007: Cổng Quản trị Quản đốc"]
    
    SCR_BORROW_SEL["UI-SCR-003: Chọn Vật tư Mượn"]
    SCR_RETURN_SEL["UI-SCR-003b: Chọn Vật tư Trả"]
    
    SCR_TRAY_OP["UI-SCR-004: Thao tác Khay & Cửa Mở"]
    
    SCR_MISMATCH["UI-SCR-005: Cảnh báo Sai lệch & Sửa sai"]
    SCR_INCIDENT["UI-SCR-006: Dừng phiên CHỜ XÁC MINH (Phương án A)"]
    SCR_FINISH["UI-SCR-008: Tổng kết & Hoàn tất Phiên"]

    %% Luồng xác thực
    SCR_IDLE -->|"Face match: Worker"| SCR_WORKER
    SCR_IDLE -->|"Face match: Supervisor"| SCR_SUPERVISOR
    SCR_IDLE -->|"Face timeout 3s / Fail"| SCR_IDLE

    %% Luồng công nhân
    SCR_WORKER -->|"Chọn Mượn"| SCR_BORROW_SEL
    SCR_WORKER -->|"Chọn Trả"| SCR_RETURN_SEL
    SCR_WORKER -->|"Đăng xuất"| SCR_IDLE

    SCR_BORROW_SEL -->|"Xác nhận giỏ / Gọi khay"| SCR_TRAY_OP
    SCR_RETURN_SEL -->|"Xác nhận trả / Gọi khay"| SCR_TRAY_OP
    SCR_BORROW_SEL -->|"Hủy"| SCR_WORKER
    SCR_RETURN_SEL -->|"Hủy"| SCR_WORKER

    %% Thao tác khay & Kiểm đếm
    SCR_TRAY_OP -->|"Nhấn HOÀN TẤT -> AI báo KHỚP -> Còn khay"| SCR_TRAY_OP
    SCR_TRAY_OP -->|"Nhấn HOÀN TẤT -> AI báo KHỚP -> Hết khay"| SCR_FINISH
    SCR_TRAY_OP -->|"Nhấn HOÀN TẤT -> AI báo SAI LỆCH (Lần 1)"| SCR_MISMATCH

    %% Sửa sai & Ngoại lệ
    SCR_MISMATCH -->|"Mở cửa sửa -> Nhấn HOÀN TẤT LẠI -> AI báo KHỚP"| SCR_FINISH
    SCR_MISMATCH -->|"Mở cửa sửa -> Nhấn HOÀN TẤT LẠI -> Vẫn SAI LỆCH (Lần 2)"| SCR_INCIDENT

    SCR_INCIDENT -->|"Nhấn Đóng phiên -> Thoát ra chờ Quản đốc"| SCR_IDLE
    SCR_FINISH -->|"Tự động đăng xuất sau 5s"| SCR_IDLE

    %% Quản đốc
    SCR_SUPERVISOR -->|"Duyệt giải tỏa sai lệch"| SCR_SUPERVISOR
    SCR_SUPERVISOR -->|"Chuyển sang mượn/trả"| SCR_WORKER
    SCR_SUPERVISOR -->|"Đăng xuất"| SCR_IDLE
```

---

## 2. Bảng Ma trận Điều hướng Chi tiết (Navigation Matrix)

| Mã | Màn hình Nguồn | Hành động Kích hoạt | Điều kiện Kiểm tra | Màn hình Đích | Mô tả chuyển tiếp |
|:---:|---|---|---|---|---|
| `NAV-001` | `UI-SCR-001` (Idle) | Chạm "Bắt đầu xác thực" | `SYSTEM_READY = TRUE` | `UI-SCR-001` (Active CAM1) | Bật camera 1, quét nhận diện |
| `NAV-002` | `UI-SCR-001` (Auth) | Nhận diện thành công | Role = `WORKER` | `UI-SCR-002` (Worker Dash) | Mở phiên công nhân |
| `NAV-003` | `UI-SCR-001` (Auth) | Nhận diện thành công | Role = `SUPERVISOR` | `UI-SCR-007` (Supervisor) | Mở phiên quản trị |
| `NAV-004` | `UI-SCR-002` (Dash) | Chọn "Mượn vật tư" | Tài khoản hợp lệ | `UI-SCR-003` (Borrow Select) | Tải danh mục tồn kho |
| `NAV-005` | `UI-SCR-003` (Select)| Chạm "Xác nhận gọi khay"| Giỏ hàng $> 0$ món | `UI-SCR-004` (Tray Op) | Khay di chuyển, mở cửa |
| `NAV-006` | `UI-SCR-004` (Tray Op)| Chạm "HOÀN TẤT" | AI kiểm đếm = `KHỚP` | `UI-SCR-008` (Finish) | Chuyển khay tiếp hoặc kết thúc |
| `NAV-007` | `UI-SCR-004` (Tray Op)| Chạm "HOÀN TẤT" | AI kiểm đếm = `SAI LỆCH`| `UI-SCR-005` (Mismatch) | Báo còi, cảnh báo lệch |
| `NAV-008` | `UI-SCR-005` (Mismatch)| Chạm "HOÀN TẤT LẠI" | AI kiểm đếm vẫn `SAI LỆCH`| `UI-SCR-006` (Incident Hold)| Dừng phiên Phương án A |
