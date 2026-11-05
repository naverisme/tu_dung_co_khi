# Mô hình Dữ liệu Logic & Vật lý (Data Model & ERD)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Dự thảo kỹ thuật (Draft) |
| **Trụ cột DCA** | `05-architecture` |
| **Phạm vi áp dụng** | Cơ sở dữ liệu quan hệ SQLite quản lý hệ thống lưu trữ kho (`tools_storage.db`) |
| **Mã định danh liên quan** | `DATA-ERD-001`, `TBL-001` đến `TBL-009` |
| **Người chịu trách nhiệm** | Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Sơ đồ Thực thể Quan hệ (Entity-Relationship Diagram - ERD)

```mermaid
erDiagram
    ROLES ||--o{ USERS : "has"
    USERS ||--o{ SESSIONS : "starts"
    USERS ||--o{ AUDIT_LOGS : "performs"
    SESSIONS ||--o{ TRANSACTIONS : "contains"
    TRAYS ||--o{ COMPARTMENTS : "divided_into"
    TRAYS ||--o{ TRANSACTIONS : "accessed_in"
    ITEMS ||--o{ COMPARTMENTS : "assigned_to"
    ITEMS ||--o{ TRANSACTIONS : "transacted_in"
    TRANSACTIONS ||--o{ VERIFICATION_RECORDS : "evaluates"

    ROLES {
        string role_id PK
        string role_name
        string description
    }

    USERS {
        string user_id PK
        string employee_code UK
        string full_name
        string department
        string role_id FK
        blob face_embedding
        boolean is_active
        datetime created_at
        datetime updated_at
    }

    TRAYS {
        integer tray_id PK
        integer tray_number UK
        integer physical_slot_index
        string status
        float max_weight_kg
    }

    COMPARTMENTS {
        string compartment_id PK
        integer tray_id FK
        string compartment_code
        string bounding_box_json
        string item_id FK
    }

    ITEMS {
        string item_id PK
        string item_code UK
        string item_name
        string category
        integer default_tray_id FK
        integer current_stock
        integer total_stock
        string image_url
    }

    SESSIONS {
        string session_id PK
        string user_id FK
        datetime started_at
        datetime ended_at
        string status
        string failure_reason
    }

    TRANSACTIONS {
        string transaction_id PK
        string session_id FK
        integer tray_id FK
        string item_id FK
        string tx_type
        integer requested_qty
        integer verified_qty
        string pre_image_path
        string post_image_path
        string retry_image_path
        string status
        datetime created_at
    }

    VERIFICATION_RECORDS {
        integer record_id PK
        string transaction_id FK
        integer attempt_number
        string ai_result
        float confidence_score
        string details_json
        datetime created_at
    }

    AUDIT_LOGS {
        integer log_id PK
        string actor_id FK
        string event_type
        string details_json
        datetime timestamp
    }
```

---

## 2. Đặc tả Chi tiết các Bảng Dữ liệu (Physical Schema DDL)

### 2.1. Bảng `USERS` (Quản lý Hồ sơ & Dữ liệu Khuôn mặt)
* `user_id` (TEXT, PK): Mã định danh người dùng UUIDv4.
* `employee_code` (TEXT, UNIQUE, NOT NULL): Mã thẻ nhân viên cơ khí (ví dụ: `NV-102`).
* `full_name` (TEXT, NOT NULL): Họ và tên đầy đủ.
* `department` (TEXT, NOT NULL): Tên tổ/đội phân xưởng.
* `role_id` (TEXT, FK references `ROLES.role_id`): Vai trò (`WORKER`, `SUPERVISOR`, `MAINT_ENG`).
* `face_embedding` (BLOB, NOT NULL): Mảng byte biểu diễn vector đặc trưng khuôn mặt (512 chiều kiểu `float32`).
* `is_active` (BOOLEAN, DEFAULT TRUE): Cờ trạng thái tài khoản (**áp dụng Soft Delete theo `BR-008`**).
* `created_at` (DATETIME, DEFAULT CURRENT_TIMESTAMP): Thời điểm tạo.
* `updated_at` (DATETIME, DEFAULT CURRENT_TIMESTAMP): Thời điểm sửa đổi cuối.

### 2.2. Bảng `ITEMS` (Danh mục Dụng cụ Cơ khí)
* `item_id` (TEXT, PK): Mã UUID hoặc SKU vật tư.
* `item_code` (TEXT, UNIQUE, NOT NULL): Mã hiển thị công cụ (ví dụ: `TL-SCREW-PH2`).
* `item_name` (TEXT, NOT NULL): Tên công cụ (ví dụ: `Tua vít Bake PH2 x 150mm`).
* `category` (TEXT, NOT NULL): Nhóm công cụ (`Tua vít`, `Cờ lê`, `Kìm`, `Đo lường`).
* `default_tray_id` (INTEGER, FK references `TRAYS.tray_id`): Khay lưu trữ cố định.
* `current_stock` (INTEGER, NOT NULL, CHECK current_stock >= 0): Số lượng thực tế trong tủ.
* `total_stock` (INTEGER, NOT NULL): Tổng số lượng thuộc sở hữu phân xưởng.

### 2.3. Bảng `TRAYS` & `COMPARTMENTS` (Cấu trúc Khay & Hộc định hình)
* `TRAYS.tray_id` (INTEGER, PK): Số thứ tự khay vật lý (ví dụ: 1 đến 16).
* `COMPARTMENTS.bounding_box_json` (TEXT, NOT NULL): Tọa độ hình học cố định $[x, y, w, h]$ của hộc khay trên mặt phẳng ảnh của Camera 2, phục vụ thuật toán cắt vùng ROI (Region of Interest) để đối soát quang học độc lập.

### 2.4. Bảng `TRANSACTIONS` (Nhật ký Giao dịch Khay & Xử lý Ngoại lệ)
* `transaction_id` (TEXT, PK): Mã giao dịch dạng `TX-YYYYMMDD-XXXX`.
* `session_id` (TEXT, FK references `SESSIONS.session_id`): Thuộc phiên làm việc nào.
* `tx_type` (TEXT, CHECK tx_type IN ('BORROW', 'RETURN')): Loại thao tác.
* `requested_qty` (INTEGER, NOT NULL): Số lượng người dùng đăng ký thao tác.
* `verified_qty` (INTEGER, DEFAULT NULL): Số lượng thực tế do AI kiểm đếm hoặc Quản đốc chốt.
* `pre_image_path` (TEXT, NOT NULL): Đường dẫn lưu ảnh trước khi mở cửa.
* `post_image_path` (TEXT, NOT NULL): Đường dẫn lưu ảnh sau khi đóng cửa lần 1.
* `retry_image_path` (TEXT, DEFAULT NULL): Đường dẫn lưu ảnh sau lượt sửa sai lần 2.
* `status` (TEXT, NOT NULL): Trạng thái giao dịch (`SUCCESS`, `MISMATCH_RETRYING`, `PENDING_VERIFICATION`, `RESOLVED`, `CANCELLED`).

### 2.5. Bảng `VERIFICATION_RECORDS` (Chi tiết Đánh giá AI Thị giác)
* `record_id` (INTEGER, PK AUTOINCREMENT): Mã bản ghi.
* `transaction_id` (TEXT, FK): Liên kết giao dịch.
* `attempt_number` (INTEGER, NOT NULL): Lần kiểm tra (1 hoặc 2).
* `ai_result` (TEXT, NOT NULL): `MATCH`, `MISMATCH` hoặc `UNDETERMINED`.
* `confidence_score` (FLOAT, NOT NULL): Điểm số tin cậy từ $0.00$ đến $1.00$.
* `details_json` (TEXT): Chuỗi JSON phân tích từng hộc khay (`{ "compartment_A1": "PRESENT", "compartment_A2": "EMPTY" }`).

---

## 3. Ràng buộc Toàn vẹn & Chỉ mục Hiệu năng (Indexes)

1. `CREATE UNIQUE INDEX idx_users_emp_code ON USERS(employee_code);`
2. `CREATE INDEX idx_transactions_session ON TRANSACTIONS(session_id);`
3. `CREATE INDEX idx_transactions_status ON TRANSACTIONS(status);`
4. `CREATE INDEX idx_items_tray ON ITEMS(default_tray_id);`
5. Bật chế độ khóa ngoại bắt buộc trong SQLite khi khởi tạo kết nối: `PRAGMA foreign_keys = ON;`.
