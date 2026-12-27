# Ma trận Phân quyền & Kiểm soát Truy cập (RBAC Matrix)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Dự thảo kỹ thuật (Draft) |
| **Trụ cột DCA** | `03-requirements` |
| **Phạm vi áp dụng** | Kiểm soát quyền truy cập tài nguyên phần mềm và cơ cấu cơ điện |
| **Mã định danh liên quan** | `PERM-001` đến `PERM-004` |
| **Người chịu trách nhiệm** | Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Mục đích tài liệu

Tài liệu này xác lập ma trận phân quyền chi tiết theo vai trò người dùng (Role-Based Access Control - RBAC) kết hợp các điều kiện an toàn cơ điện tử, đảm bảo người vận hành chỉ được phép thực thi đúng tác vụ trong phạm vi trách nhiệm.

---

## 2. Bảng Ma trận Phân quyền Chi tiết (Actor × Resource × Action × Condition)

| Tài nguyên / Chức năng hệ thống | Khách vãng lai (`GUEST`) | Công nhân cơ khí (`WORKER`) | Quản đốc phân xưởng (`SUPERVISOR`) | Kỹ sư cơ điện / Admin (`MAINT_ENG`) | Điều kiện ràng buộc kỹ thuật |
|---|:---:|:---:|:---:|:---:|---|
| **Xem màn hình chờ & Chạm Bắt đầu** | Cho phép | Cho phép | Cho phép | Cho phép | Hệ thống ở trạng thái `SYSTEM_READY` |
| **Xác thực khuôn mặt (Camera 1)** | Cho phép | Cho phép | Cho phép | Cho phép | Đứng trong vùng nhận diện, timeout 3s |
| **Mượn vật tư (Borrow Tools)** | Từ chối | **Cho phép** | **Cho phép** | Cho phép | Tài khoản `is_active = TRUE`, tồn kho khả dụng $> 0$ |
| **Trả vật tư (Return Tools)** | Từ chối | **Cho phép** | **Cho phép** | Cho phép | Người dùng có vật tư đang nợ trong CSDL |
| **Mở cửa buồng thao tác** | Từ chối | Tự động | Tự động | Tự động | Chỉ mở khi khay dừng đúng vị trí, ảnh Pre đã chụp |
| **Nhấn nút HOÀN TẤT đóng cửa** | Từ chối | **Cho phép** | **Cho phép** | Cho phép | Cửa đang mở, mành quang thông suốt |
| **Thực hiện 01 lượt sửa sai khi lệch** | Từ chối | **Cho phép** | **Cho phép** | Cho phép | Chỉ áp dụng 01 lần duy nhất ngay sau khi AI báo lệch |
| **Đăng ký tài khoản & Mẫu mặt mới** | Từ chối | Từ chối | **Cho phép** | Cho phép | Bắt buộc nhập đầy đủ mã NV, vai trò, chụp 3 ảnh |
| **Thu hồi quyền người dùng** | Từ chối | Từ chối | **Cho phép** | Cho phép | Chỉ cập nhật `is_active = FALSE`, cấm xóa vật lý |
| **Tra soát & Duyệt CHỜ XÁC MINH** | Từ chối | Từ chối | **Cho phép** | Cho phép | Phải xem ảnh Pre/Post và xác nhận số lượng |
| **Nhấn nút E-STOP ngắt nguồn động lực** | **Cho phép** | **Cho phép** | **Cho phép** | **Cho phép** | Tác động cơ học tức thì, không cần đăng nhập |
| **Reset lỗi E-STOP & Căn chỉnh Home** | Từ chối | Từ chối | Từ chối | **Cho phép** | Có chìa khóa tủ điện, kiểm tra an toàn cơ khí |
| **Chạy Servo chế độ JOG bằng tay** | Từ chối | Từ chối | Từ chối | **Cho phép** | Tủ ở chế độ Manual/Bảo trì, cửa đã đóng 100% |

---

## 3. Chính sách Kiểm soát Phiên (Session Lifecycle Policy)

```mermaid
stateDiagram-v2
    [*] --> Idle: Hệ thống Ready
    Idle --> Authenticating: Chạm "Bắt đầu xác thực"
    Authenticating --> Idle: Timeout 3s / Không thấy mặt
    Authenticating --> Locked: Nhận diện sai 3 lần liên tiếp
    Locked --> Idle: Hết 60s khóa tạm

    Authenticating --> WorkerSession: Khớp khuôn mặt Worker
    Authenticating --> SupervisorSession: Khớp khuôn mặt Supervisor

    state WorkerSession {
        [*] --> SelectAction
        SelectAction --> CallingTray: Chọn Mượn/Trả
        CallingTray --> OperatingTray: Khay đến, cửa mở
        OperatingTray --> Verifying: Nhấn HOÀN TẤT, cửa đóng
        Verifying --> SelectAction: Kết quả KHỚP (còn khay)
        Verifying --> SessionEnded: Kết quả KHỚP (hết khay)
        Verifying --> Retrying: Kết quả SAI LỆCH (Lần 1)
        Retrying --> Verifying: Nhấn HOÀN TẤT LẠI
        Verifying --> SessionSuspended: Vẫn SAI LỆCH lần 2 (Phương án A)
    }

    state SupervisorSession {
        [*] --> AdminMenu
        AdminMenu --> ManageUsers: Quản lý nhân sự
        AdminMenu --> VerifyIncidents: Xác minh sai lệch
        AdminMenu --> WorkerSession: Thực hiện Mượn/Trả
        ManageUsers --> AdminMenu: Hoàn tất
        VerifyIncidents --> AdminMenu: Hoàn tất duyệt
    }

    WorkerSession --> Idle: Hết khay / Hủy phiên / Đăng xuất
    SupervisorSession --> Idle: Đăng xuất chủ động / Timeout 120s
    SessionSuspended --> Idle: Tủ khóa an toàn, lưu CHỜ XÁC MINH
```

---

## 4. Ma trận tham chiếu & Truy vết liên quan

| Mã Phân quyền | Quy tắc nghiệp vụ | Yêu cầu kỹ thuật | Ca kiểm chứng |
|:---:|---|---|---|
| `PERM-001` (Worker Access) | `[BR-001]`, `[BR-007]` | `[REQ-FR-001]`, `[REQ-FR-003]` | `[TC-AUTH-001]` |
| `PERM-002` (Supervisor Access) | `[BR-008]`, `[BR-009]` | `[REQ-FR-002]`, `[REQ-FR-009]` | `[TC-AUTH-002]` |
| `PERM-003` (Maintainer Access) | `[BR-002]`, `[BR-010]` | `[REQ-FR-010]`, `[REQ-NFR-002]` | `[TC-SAF-002]` |
| `PERM-004` (Emergency Access) | `[BR-002]`, `[BR-010]` | `[REQ-FR-010]` | `[TC-SAF-001]` |
