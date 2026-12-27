# Thành phần Con: Quy trình Mượn & Trả Dụng cụ (`src/tang_2_logic_va_thi_giac/quy_trinh/muon_tra/`)

> **Trạng thái:** Khung sơ khai (để bạn tự rà soát và chốt quyết định chi tiết trước khi cài đặt mã nguồn).

## 1. Mục đích & Phạm vi
- **Nhiệm vụ riêng:** Điều phối trọn vẹn một lượt mượn/trả dụng cụ theo nguyên tắc khóa 1 phiên duy nhất, đối chiếu 3 chiều (`Sổ cái ↔ BEFORE ↔ AFTER`) và tự sửa lỗi an toàn.
- **Ranh giới:** Giữ đúng ranh giới tầng của thư mục mẹ `tang_2_logic_va_thi_giac/quy_trinh/`; không bỏ qua lớp hợp đồng dữ liệu chung hoặc gọi ngược tầng trên.

## 2. Đặc tính Đầu vào / Đầu ra
- **Đầu vào:** Danh tính đã xác thực (`RFID+PIN`), khay/hốc mong muốn, ảnh `BEFORE`/`AFTER` và tín hiệu cửa/tia Z.
- **Đầu ra:** Quyết định giao dịch (`PASS`, `SELF_FIX`, `LOCKED`), bản ghi sổ cái và lệnh cho phép xoay PLC.

## 3. Logic Cốt lõi (Sơ khai)
1. Chỉ cho phép 1 phiên mở tủ tại 1 thời điểm và kiểm tra trạng thái khay đang hoạt động bình thường.
2. Chụp `BEFORE` trước khi nhả chốt cửa; đóng cửa + thông tia Z mới chụp `AFTER` để đối soát.
3. Chỉ cho phép tự mở sửa lại với lỗi đặt kênh/dị vật trong số lượt giới hạn; lỗi vật giả/đổi tráo khóa ngay.

## 4. Quy trình Xử lý
```mermaid
flowchart LR
    A["Xác thực + chọn khay"] --> B["Chụp BEFORE & mở cửa"]
    B --> C["Đóng cửa + chụp AFTER"]
    C --> D["PASS / Tự sửa / Khóa W3"]
```

## 5. Xử lý Lỗi Dự kiến
| Tình huống lỗi | Điều kiện kích hoạt | Hướng xử lý an toàn (dự kiến) |
| :--- | :--- | :--- |
| `Tủ đang bận / quá giờ` | Phiên thứ 2 chen ngang (`E401`) hoặc mở cửa quá hạn (`E402`) | Từ chối phiên mới; bật đèn vàng + còi nhắc đóng cửa |
| `Lỗi cơ khí / vật giả` | Tràn viền (`E104`) hoặc nghi vật giả (`E103`) | Khóa xoay PLC; tự sửa có giới hạn với `E104`, khóa ngay với `E103` |

## 6. Điểm Mở để Bạn Quyết định
- Bạn muốn giới hạn thời gian mở cửa (`120s`) và số lượt tự sửa tối đa (`2` lượt) là bao nhiêu?
- Công nhân có cần chọn trước đúng danh sách món định mượn (`DECLARED`) hay cho lấy tự do rồi hệ thống tự nhận diện (`AUTO_DETECT`)?
- Sau khi hoàn tất `PASS`, màn hình giữ kết quả mấy giây trước khi tự đăng xuất?
