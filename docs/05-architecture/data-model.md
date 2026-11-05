# Mô hình Dữ liệu Logic & Vật lý (Data Model & ERD)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Đã chuẩn hóa kỹ thuật (Approved Specification) |
| **Trụ cột DCA** | `05-architecture` |
| **Phạm vi áp dụng** | Cơ sở dữ liệu quan hệ quản lý hệ thống tủ lưu trữ (`tools_storage.db` - SQLite / PostgreSQL) |
| **Mã định danh liên quan** | `DATA-ERD-001`, `TBL-001` đến `TBL-011` |
| **Tệp DBML nguồn** | [`database.dbml`](file:///D:/WORKSPACE/PROJECT/MY_PROJECT/source_tucokhi/docs/05-architecture/database.dbml) (Dùng cho dbdiagram.io) |
| **Người chịu trách nhiệm** | Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Sơ đồ Thực thể Quan hệ Chuẩn hóa (Entity-Relationship Diagram - ERD)

```mermaid
erDiagram
    ROLES ||--o{ USERS : "has"
    USERS ||--o{ SESSIONS : "starts"
    USERS ||--o{ ACTIVE_BORROWS : "held_by"
    USERS ||--o{ AUDIT_LOGS : "performed_by"
    USERS ||--o{ TRAY_TRANSACTIONS : "resolved_by"

    SESSIONS ||--o{ TRAY_TRANSACTIONS : "executes"

    TRAYS ||--o{ COMPARTMENTS : "divided_into"
    TRAYS ||--o{ ITEMS : "default_for"
    TRAYS ||--o{ TRAY_TRANSACTIONS : "serviced_in"

    COMPARTMENTS ||--o{ TRANSACTION_ITEMS : "target_compartment"
    COMPARTMENTS ||--o{ VERIFICATION_DISCREPANCIES : "flagged_in"
    COMPARTMENTS ||--o{ ACTIVE_BORROWS : "sourced_from"

    ITEMS ||--o{ COMPARTMENTS : "assigned_to"
    ITEMS ||--o{ TRANSACTION_ITEMS : "included_in"
    ITEMS ||--o{ ACTIVE_BORROWS : "borrowed_item"

    TRAY_TRANSACTIONS ||--o{ TRANSACTION_ITEMS : "contains"
    TRAY_TRANSACTIONS ||--o{ VERIFICATION_RECORDS : "evaluated_by"
    TRAY_TRANSACTIONS ||--o{ HARDWARE_COMMAND_LOGS : "commands"

    VERIFICATION_RECORDS ||--o{ VERIFICATION_DISCREPANCIES : "identifies"
```

---

## 2. Các điểm cải tiến cốt lõi so với thiết kế ban đầu

1. **Phân tách Khay (Tray Cycle) và Danh mục Dòng hàng (Transaction Line Items):**
   - Loại bỏ quan hệ 1:1 sai lầm giữa lệnh quay khay và từng vật tư. Một lần gọi khay (`TRAY_TRANSACTIONS`) cho phép thao tác nhiều dụng cụ (`TRANSACTION_ITEMS`) cùng lúc trên khay đó.
2. **Bổ sung Sổ cái Mượn - Trả theo thời gian thực (`ACTIVE_BORROWS`):**
   - Truy vết trực tiếp công nhân nào đang chịu trách nhiệm cho công cụ nào, ngăn chặn hành vi trả khống hoặc báo mất mà không có dữ liệu đối chiếu.
3. **Mô hình hóa Biên bản Xử lý Ngoại lệ Quản đốc (Supervisor Resolution):**
   - Ghi nhận `supervisor_id`, `resolution_notes`, `resolved_at` khi xử lý giao dịch rơi vào `PENDING_VERIFICATION` theo Phương án A (`BR-007`).
4. **Chuẩn hóa Kiểm đếm Bất thường mức Hộc (`VERIFICATION_DISCREPANCIES`):**
   - Tách biệt rõ ràng giữa kết quả tổng quan (`VERIFICATION_RECORDS`) và chi tiết sai lệch từng hộc (crop ROI, expected state, detected state).
5. **Đồng bộ Nonce Truyền thông PLC (`HARDWARE_COMMAND_LOGS`):**
   - Lưu trữ `command_nonce` Modbus TCP để đảm bảo tính Idempotency và truy vết trôi bước servo hoặc lỗi kẹt cơ cấu chấp hành.

---

## 3. Đặc tả Mã DBML (Database Markup Language)

Mã nguồn DBML hoàn chỉnh được lưu trữ tại file:  
👉 **[database.dbml](file:///D:/WORKSPACE/PROJECT/MY_PROJECT/source_tucokhi/docs/05-architecture/database.dbml)**

Bạn có thể sao chép trực tiếp nội dung file này và dán vào [dbdiagram.io](https://dbdiagram.io) để trực quan hóa sơ đồ thực thể tương tác cao.
