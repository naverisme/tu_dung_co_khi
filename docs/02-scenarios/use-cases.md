# Danh mục Ca sử dụng Chi tiết (Use Cases)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Dự thảo kỹ thuật (Draft) |
| **Trụ cột DCA** | `02-scenarios` |
| **Phạm vi áp dụng** | Toàn bộ quy trình nghiệp vụ và điều khiển của Tủ Vertical Carousel |
| **Mã định danh liên quan** | `UC-001` đến `UC-008` |
| **Người chịu trách nhiệm** | Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Sơ đồ Tổng quan Ca sử dụng (UML Use Case Diagram)

```mermaid
graph TD
    WORKER(("Công nhân cơ khí<br/>[ACT-001]"))
    SUPERVISOR(("Quản đốc phân xưởng<br/>[ACT-002]"))
    MAINT_ENG(("Kỹ sư cơ điện<br/>[ACT-003]"))

    subgraph SYSTEM_BOUNDARY["Ranh giới Hệ thống Tủ Vertical Carousel"]
        UC001["UC-001: Khởi động & Kiểm tra Ready/Home"]
        UC002["UC-002: Xác thực khuôn mặt & Phân quyền"]
        UC003["UC-003: Mượn vật tư"]
        UC004["UC-004: Trả vật tư"]
        UC005["UC-005: Đăng ký người dùng mới"]
        UC006["UC-006: Thu hồi quyền người dùng"]
        UC007["UC-007: Xử lý sai lệch theo Phương án A"]
        UC008["UC-008: Dừng khẩn cấp & Khôi phục sự cố"]
    end

    MAINT_ENG --> UC001
    MAINT_ENG --> UC008
    WORKER --> UC002
    WORKER --> UC003
    WORKER --> UC004
    SUPERVISOR --> UC002
    SUPERVISOR --> UC005
    SUPERVISOR --> UC006
    SUPERVISOR --> UC007

    UC003 -.->|"include"| UC007
    UC004 -.->|"include"| UC007
```

---

## 2. Đặc tả Chi tiết từng Ca sử dụng

### `UC-001` · Khởi động hệ thống & Kiểm tra trạng thái sẵn sàng (System Ready & Homing)
* **Tác nhân:** Kỹ sư cơ điện (`ACT-003`) hoặc Công nhân vận hành (`ACT-001`).
* **Tiền điều kiện:** Nguồn điện 220VAC/380VAC và 24VDC đã được cấp; nút E-STOP ở trạng thái nhả; tủ điện đóng kín.
* **Kích hoạt:** Người vận hành nhấn nút vật lý `START` màu xanh trên bảng điều khiển.
* **Luồng chính (Happy Path):**
  1. PLC kích hoạt chu trình tự kiểm tra khởi động (Power-On Self-Test - POST): kiểm tra mạch dừng khẩn cấp E-STOP, trạng thái sẵn sàng của driver Servo A5, cảm biến hành trình cửa vít me.
  2. Raspberry Pi khởi động xong ứng dụng Kiosk Web UI, thiết lập kết nối truyền thông Modbus TCP với PLC.
  3. PLC kiểm tra cờ vị trí Home: Nếu cờ Home hợp lệ và cảm biến Home đang tích cực, PLC chuyển cờ trạng thái `SYSTEM_READY = 1`.
  4. Raspberry Pi nhận cờ `SYSTEM_READY`, hiển thị màn hình chờ xác thực: *"Hệ thống sẵn sàng - Vui lòng nhấn Bắt đầu để xác thực"*.
* **Nhánh rẽ & Ngoại lệ:**
  - *1a. Phát hiện lỗi phần cứng (Servo Alarm, hở mạch E-STOP, cửa chưa đóng hoàn toàn):* PLC từ chối bật `SYSTEM_READY`, phát còi cảnh báo ngắt quãng, gửi mã lỗi lên Pi để hiển thị nguyên nhân chi tiết.
  - *3a. Chưa xác lập vị trí Home (sau khi mất nguồn hoặc tắt máy):* PLC kiểm tra cửa đã đóng hết, kích hoạt chu trình tìm Home ở tốc độ JOG chậm theo chiều an toàn cho đến khi chạm cảm biến Home và bắt xung Z-phase của encoder; sau đó xác lập toạ độ gốc và chuyển sang `SYSTEM_READY`. Nếu quá timeout 30s mà không thấy Home, dừng khẩn cấp và báo lỗi `ERR_HOMING_TIMEOUT`.

---

### `UC-002` · Xác thực khuôn mặt & Khởi tạo phiên làm việc (Face Authentication & Session)
* **Tác nhân:** Công nhân (`ACT-001`) hoặc Quản đốc (`ACT-002`).
* **Tiền điều kiện:** Hệ thống ở trạng thái `SYSTEM_READY`, buồng thao tác đóng.
* **Kích hoạt:** Người dùng chạm nút *"Bắt đầu xác thực"* trên màn hình Kiosk.
* **Luồng chính (Happy Path):**
  1. Raspberry Pi bật Camera 1 (CAM-01), thu nhận luồng hình ảnh khuôn mặt người đứng trước tủ.
  2. Phân hệ AI nhận diện khuôn mặt trích xuất vector đặc trưng, đối chiếu với cơ sở dữ liệu khuôn mặt đã đăng ký.
  3. Hệ thống xác thực danh tính thành công (độ tương đồng $> 0.85$), xác định vai trò của người dùng:
     - Nếu là **Công nhân (`WORKER`)**: Khởi tạo phiên làm việc, chuyển đến màn hình lựa chọn nghiệp vụ: [MƯỢN VẬT TƯ] hoặc [TRẢ VẬT TƯ].
     - Nếu là **Quản đốc (`SUPERVISOR`)**: Khởi tạo phiên làm việc quản trị, hiển thị menu 3 chức năng: [MƯỢN/TRẢ], [QUẢN TRỊ NGƯỜI DÙNG], [XÁC MINH SAI LỆCH].
* **Nhánh rẽ & Ngoại lệ:**
  - *1a. Không phát hiện khuôn mặt trong vòng 3.0 giây:* Pi tắt Camera 1, hiển thị thông báo *"Không phát hiện khuôn mặt người dùng"* và quay về màn hình chờ.
  - *2a. Khuôn mặt không khớp dữ liệu hoặc tài khoản bị vô hiệu hóa:* Hiển thị *"Xác thực không thành công - Vui lòng thử lại hoặc liên hệ Quản đốc"*; ghi nhận 1 lượt xác thực thất bại. Nếu thất bại liên tiếp 3 lần, khóa tạm thời xác thực trong 60 giây và chụp ảnh lưu nhật ký an ninh.

---

### `UC-003` · Mượn vật tư (Borrow Tools Workflow)
* **Tác nhân:** Công nhân (`ACT-001`).
* **Tiền điều kiện:** Phiên làm việc hợp lệ; người dùng chọn chức năng [MƯỢN VẬT TƯ].
* **Luồng chính (Happy Path):**
  1. Người dùng chọn các loại vật tư và số lượng cần mượn trên giao diện Kiosk Web UI.
  2. Hệ thống kiểm tra số lượng tồn kho khả dụng; tự động nhóm các vật tư cùng khay và tối ưu hóa thứ tự gọi khay (quãng đường ngắn nhất).
  3. Pi hiển thị thông tin khay đang được phục vụ (ảnh vật tư, vị trí hộc trong khay, số lượng cần lấy).
  4. Pi gửi lệnh gọi khay kèm `Transaction_ID` xuống PLC.
  5. PLC kiểm tra điều kiện an toàn (cửa đóng 100%), nhả phanh `BRK-OFF` và điều khiển Servo A5 quay đưa khay mục tiêu đến cửa thao tác.
  6. Khay đến vị trí, Servo báo `INP` và cảm biến định vị khay tác động; PLC đóng phanh giữ tải, gửi tín hiệu `TRAY_ARRIVED` cho Pi.
  7. Pi bật đèn LED buồng khay, kích hoạt Camera 2 chụp ảnh hiện trạng TRƯỚC KHI mở cửa (`IMG_PRE`).
  8. Pi gửi lệnh mở cửa; PLC điều khiển động cơ bước kéo cửa mở đến khi chạm công tắc hành trình mở hết.
  9. Người dùng thao tác lấy vật tư trong lòng khay.
  10. Người dùng thao tác xong, chạm nút `HOÀN TẤT` trên màn hình.
  11. Pi gửi lệnh đóng cửa; PLC kiểm tra mành quang an toàn thông suốt, điều khiển động cơ bước đóng cửa đến khi chạm công tắc hành trình đóng hết.
  12. Cửa đóng 100%, Pi bật LED và kích hoạt Camera 2 chụp ảnh hiện trạng SAU KHI thao tác (`IMG_POST`).
  13. Phân hệ AI đối soát ảnh (`IMG_PRE` vs `IMG_POST`): Kết quả trả về `KHỚP`.
  14. Pi cập nhật số lượng tồn kho trong database, ghi nhận giao dịch mượn thành công.
  15. Nếu còn khay tiếp theo trong danh sách, hệ thống lặp lại từ Bước 3. Nếu hết khay, hiển thị thông báo hoàn tất phiên mượn và tự động đăng xuất sau 5 giây.
* **Nhánh rẽ & Ngoại lệ:**
  - *10a. Quá 60 giây người dùng chưa nhấn `HOÀN TẤT`:* Hệ thống phát còi bip nhắc nhở và nhấp nháy màn hình cảnh báo, **tuyệt đối không tự đóng cửa**.
  - *11a. Phát hiện vật cản trong lúc đóng cửa:* Mành quang an toàn tác động, PLC lập tức dừng động cơ bước, đảo chiều mở cửa trở lại 100% và phát còi cảnh báo kẹp.
  - *13a. Kết quả kiểm đếm `SAI LỆCH`:* Kích hoạt ca sử dụng xử lý ngoại lệ `UC-007`.

---

### `UC-004` · Trả vật tư (Return Tools Workflow)
* **Tác nhân:** Công nhân (`ACT-001`).
* **Tiền điều kiện:** Phiên làm việc hợp lệ; người dùng chọn chức năng [TRẢ VẬT TƯ].
* **Luồng chính (Happy Path):**
  1. Pi truy vấn database và hiển thị danh mục các vật tư người dùng đang mượn kèm số lượng nợ.
  2. Người dùng chọn vật tư và số lượng muốn trả (cho phép trả toàn bộ hoặc trả một phần).
  3. Hệ thống xác định khay lưu trữ của vật tư, thực hiện chu trình gọi khay, chụp ảnh `IMG_PRE`, mở cửa như chu trình ở `UC-003`.
  4. Người dùng đặt vật tư vào đúng hộc khay theo hướng dẫn trực quan trên màn hình, sau đó nhấn `HOÀN TẤT`.
  5. Cửa đóng hoàn toàn; Camera 2 chụp ảnh `IMG_POST`.
  6. Phân hệ AI kiểm đếm xác nhận số lượng vật tư tăng thêm trong khay khớp với số lượng đăng ký trả (`KHỚP`).
  7. Pi cập nhật giảm số lượng nợ của công nhân, tăng số lượng tồn kho thực tế, ghi log giao dịch hoàn trả thành công.
* **Nhánh rẽ & Ngoại lệ:**
  - *6a. Số lượng trả sai lệch hoặc đặt nhầm hộc khay:* Kích hoạt `UC-007`.

---

### `UC-005` · Đăng ký người dùng mới (Register New User)
* **Tác nhân:** Quản đốc phân xưởng (`ACT-002`).
* **Tiền điều kiện:** Quản đốc đã đăng nhập phiên quản trị.
* **Luồng chính:**
  1. Quản đốc chọn [ĐĂNG KÝ NGƯỜI DÙNG MỚI] trên giao diện Kiosk.
  2. Camera 1 kích hoạt, hiển thị khung căn chỉnh khuôn mặt nhân viên mới trên màn hình.
  3. Hệ thống chụp 3-5 frame ảnh đạt chuẩn ánh sáng và góc nghiêng, trích xuất vector embedding khuôn mặt 128D/512D.
  4. Quản đốc nhập Mã nhân viên, Họ tên, Bộ phận và phân quyền (`WORKER` hoặc `SUPERVISOR`).
  5. Quản đốc xác nhận lưu dữ liệu; Pi ghi thông tin vào database và hiển thị đăng ký thành công.

---

### `UC-006` · Thu hồi quyền người dùng (Revoke User Access)
* **Tác nhân:** Quản đốc phân xưởng (`ACT-002`).
* **Tiền điều kiện:** Quản đốc đã đăng nhập phiên quản trị.
* **Luồng chính:**
  1. Quản đốc xem danh sách nhân sự trên giao diện Kiosk, chọn tài khoản cần thu hồi.
  2. Quản đốc chọn [VÔ HIỆU HÓA QUYỀN], nhập lý do và xác nhận.
  3. Hệ thống cập nhật trường `is_active = FALSE` trong bảng người dùng; **tuyệt đối không xóa bản ghi vật lý để bảo toàn lịch sử mượn trả**.
  4. Ghi log sự kiện thu hồi quyền gồm ID Quản đốc, thời điểm và mã nhân viên bị thu hồi.

---

### `UC-007` · Xử lý sai lệch kiểm đếm theo Phương án A (Option A Exception Handling)
* **Tác nhân:** Công nhân (`ACT-001`), Quản đốc (`ACT-002`).
* **Tiền điều kiện:** Kết quả kiểm đếm Camera 2 trả về `SAI LỆCH (MISMATCH)` trong chu trình mượn (`UC-003`) hoặc trả (`UC-004`).
* **Luồng chính:**
  1. Pi hiển thị màn hình cảnh báo sai lệch: hiển thị ảnh chụp hiện trạng, danh sách vật tư nghi ngờ bị lấy thừa/thiếu, phát còi cảnh báo ngắn.
  2. Hệ thống cho phép công nhân thực hiện **01 lượt sửa sai**:
     - Pi gửi lệnh mở lại cửa buồng khay.
     - Công nhân kiểm tra, điều chỉnh lại vật tư trong khay cho đúng số lượng đã đăng ký.
     - Công nhân nhấn nút `HOÀN TẤT LẠI`.
     - Cửa đóng lại hoàn toàn.
     - Camera 2 chụp ảnh sau sửa sai và AI tiến hành đối soát lại lần 2.
  3. *Trường hợp sửa sai thành công:* Kết quả là `KHỚP` $\rightarrow$ Tiếp tục giao dịch bình thường như luồng chính `UC-003`/`UC-004`.
  4. *Trường hợp sau lượt sửa vẫn `SAI LỆCH` (Kích hoạt triệt để Phương án A):*
     - Hệ thống **DỪNG PHIÊN NGAY LẬP TỨC**.
     - Cửa giữ nguyên trạng thái đóng an toàn; **KHÔNG tự động quay khay tiếp theo**, **KHÔNG tự động đưa tủ về Home**.
     - Giao dịch của khay hiện tại được ghi vào database ở trạng thái `CHỜ XÁC MINH (PENDING_VERIFICATION)`, lưu đính kèm ảnh `IMG_PRE`, ảnh `IMG_POST` lần 1, ảnh lần 2 và danh mục sai lệch.
     - Hệ thống hiển thị thông báo: *"Phiên làm việc tạm dừng do sai lệch vật tư. Vui lòng liên hệ Quản đốc để đối soát"*. Đăng xuất tài khoản công nhân.
  5. *Quản đốc can thiệp đối soát:*
     - Quản đốc đăng nhập vào giao diện quản trị, mở mục [XÁC MINH SAI LỆCH].
     - Quản đốc xem lại chuỗi ảnh bằng chứng, kiểm tra thực tế tại khay nếu cần.
     - Quản đốc chọn phê duyệt: Hoặc ghi nhận số lượng thực tế đã lấy/trả, hoặc hủy giao dịch sai và cập nhật lại tồn kho khoang tủ.
     - Sau khi Quản đốc ký duyệt xác minh, tủ mới được giải phóng để phục vụ các phiên làm việc tiếp theo.

---

### `UC-008` · Xử lý dừng khẩn cấp & Khôi phục sự cố cơ điện (E-STOP & Fault Recovery)
* **Tác nhân:** Bất kỳ ai tại hiện trường (`ACT-001`, `ACT-002`, `ACT-003`).
* **Tiền điều kiện:** Hệ thống đang ở bất kỳ trạng thái nào (đang xoay khay, đóng mở cửa hoặc chờ).
* **Kích hoạt:** Nút `E-STOP` vật lý bị ấn, hoặc rơ le an toàn nhảy.
* **Luồng chính:**
  1. Mạch an toàn ngắt trực tiếp nguồn cấp động lực cho Servo Driver A5 và động cơ bước cửa vít me.
  2. Phanh từ của Servo lập tức đóng cứng, mạch Dynamic Brake kích hoạt chống trôi xích tải.
  3. PLC phát hiện tiếp điểm phụ E-STOP hở mạch, chuyển sang trạng thái `ESTOP_TRIPPED`, còi báo động liên tục, bật đèn tháp màu đỏ.
  4. Pi hiển thị màn hình cảnh báo đỏ rực: *"DỪNG KHẨN CẤP - NGUỒN ĐỘNG LỰC ĐÃ NGẮT"*. Lưu snapshot phiên giao dịch hiện thời vào file phục hồi sự cố.
  5. *Quy trình khôi phục:*
     - Kỹ sư cơ điện kiểm tra và loại bỏ hoàn toàn chướng ngại vật hoặc nguy cơ kẹt cơ khí.
     - Xoay nhả nút `E-STOP`.
     - Nhấn nút `RESET` mạch an toàn trên tủ điện.
     - PLC kiểm tra lại toàn bộ tín hiệu; nếu an toàn, cho phép thực hiện quy trình Homing tái xác lập vị trí gốc theo `UC-001`.
