# Thành phần Con: Chẩn đoán Phần cứng Live I/O (`SCR-ENG-02`) (`src/tang_4_giao_dien/ky_su_setup_va_bao_tri/chan_doan_phan_cung/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Giúp kỹ sư kiểm tra đấu dây, độ nét camera, nhận diện AprilTag và đọc giá trị cân nhanh chóng khi lắp đặt hoặc xử lý sự cố tại tủ.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_4_giao_dien/ky_su_setup_va_bao_tri/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Bản chụp trạng thái `DI/IR`, luồng ảnh thử từ camera, giá trị LoadCell và lệnh test khi khay bảo trì.
- **Đầu ra:** Bảng giám sát thời gian thực (chỉ đọc mặc định) và lệnh test đơn lẻ có khóa an toàn.

## 3. Logic Cốt lõi (Sơ khai)
1. Mặc định chỉ đọc (`poll`) để tránh ảnh hưởng máy đang chạy thật.
2. Vô hiệu hóa mọi nút kích thử (nhả chốt, đèn LED, xoay thử) khi chưa bật chế độ bảo trì hoặc còn phiên mở.
3. Hiển thị trực tiếp trạng thái phát hiện từng AprilTag, sai số phẳng và độ lệch chuẩn cân.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Mở Live I/O (chỉ đọc)"] --> B["Xem DI/IR, Camera, Cân"]
    B --> C["Đang MAINTENANCE?"]
    C -->|"Có"| D["Cho phép test LED / cảm biến"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Test khi có người dùng` | Đang có phiên `W1`/`W4` giữ `lock_id=1` | Khóa cứng nút ghi thử, báo lỗi `E401` |
| `Đứt kết nối thiết bị` | PLC, camera hoặc cân mất phản hồi | Tô đỏ ô thiết bị kèm mã lỗi `E203`/`E205` |

## 6. Điểm Mở để Bạn Quyết định
- Tần suất làm tươi màn hình Live I/O (`250 ms`, `500 ms`, hay `1 s`) để vừa nhạy vừa nhẹ CPU?
- Có cần ghi nhanh luồng log sự kiện I/O trong 60 giây gần nhất để bắt lỗi chập chờn không?
- Những thao tác kích thử nào bạn tuyệt đối cấm thực hiện từ giao diện web mà chỉ cho bấm tay ở tủ điện?
