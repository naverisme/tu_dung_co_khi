# Thành phần Con: Phân quyền RBAC, Local-Only & Re-Auth (`src/tang_3_du_lieu_bao_mat/bao_mat/phan_quyen_rbac/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Thực thi toàn bộ luật phân quyền ngay tại biên backend (không dựa vào việc ẩn nút giao diện) để chặn thao tác sai quyền hoặc gian lận nội bộ.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_3_du_lieu_bao_mat/bao_mat/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Phiên người dùng hiện tại, hành động yêu cầu, tài nguyên đích, IP nguồn và `reauth_token` nếu có.
- **Đầu ra:** Quyết định cho phép hoặc từ chối rõ mã lỗi (`E302`, `E303`, `E304`).

## 3. Logic Cốt lõi (Sơ khai)
1. Kiểm tra nghiêm ngặt vai trò (`OPERATOR`/`SUPERVISOR`/`ADMIN`) và phạm vi nhóm dụng cụ được phép mượn.
2. Chặn tuyệt đối các lệnh cơ khí mở cửa/nhập hàng gọi từ mạng LAN (`Local-Only`).
3. Ép `Re-Auth` dùng một lần cho thao tác nguy hiểm và cấm người dùng tự duyệt lỗi do chính mình gây ra.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Yêu cầu nghiệp vụ"] --> B["Kiểm mạng + vai trò"]
    B --> C["Kiểm Re-Auth & No Self-Approval"]
    C --> D["Cho phép hoặc chặn E302-E304"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Vi phạm Local-Only` | Gửi lệnh mở cửa/xoay khay từ máy tính mạng LAN | Chặn ngay `E303`, ghi cảnh báo an ninh vào log |
| `Thiếu Re-Auth / tự duyệt` | Hết hạn xác nhận lại hoặc tự giải tỏa phiếu mình | Từ chối (`E302` / `E304`), giữ nguyên trạng thái khóa |

## 6. Điểm Mở để Bạn Quyết định
- Bạn muốn phân quyền mượn dụng cụ theo nhóm đồ (`allowed_tool_groups`) hay chi tiết đến từng mã dụng cụ?
- Có cần tách vai trò kỹ sư bảo trì (`ENGINEER`) ra khỏi quản trị viên tài khoản (`ADMIN`) không?
- Thời hạn sống của mã xác thực lại một lần (`reauth_token`) là `60s` hay bạn muốn dài hơn cho thao tác nhập hàng?
