# Bảng Kiểm tra Sẵn sàng Lập trình (Coding Readiness Checklist)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Sẵn sàng triển khai (Ready for Coding) |
| **Trụ cột DCA** | `08-delivery` |
| **Phạm vi áp dụng** | Đánh giá độ hoàn thiện tài liệu kỹ thuật trước khi bắt đầu viết code |
| **Mã định danh liên quan** | `RDY-CHK-001` |
| **Người chịu trách nhiệm** | Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Bảng Đánh giá Khắc phục 6 Lỗi Thiết kế Kỹ thuật

Bảng dưới đây chứng minh toàn bộ 6 lỗi thiết kế sơ đồ kinh điển được chỉ ra trong quá trình phản biện kỹ thuật đã được khắc phục triệt để trong bộ hồ sơ 8 Trụ cột:

| STT | Lỗi thiết kế ban đầu | Hiện tượng trong bản phác thảo cũ | Giải pháp đã khắc phục triệt để trong Bộ Hồ sơ DCA | Vị trí slot tài liệu chứng minh |
|:---:|---|---|---|---|
| **1** | **Trộn lẫn nhiều cấp độ thiết kế** | Trong 1 sơ đồ chứa cả nghiệp vụ mượn/trả, thuật toán AI pixel, phát xung PLC, mạch phanh servo | Tách thành các tầng kiến trúc C4 độc lập: Nghiệp vụ nằm ở `02-scenarios`, Điều khiển thiết bị nằm ở `05-architecture`, Phân rã module độc lập | `[05-architecture/system.md](../05-architecture/system.md)`<br>`[05-architecture/modules.md](../05-architecture/modules.md)` |
| **2** | **Nút quyết định mờ điều kiện** | Hỏi chung chung "Khay đúng vị trí?", "Số lượng bằng số đăng ký?" mà không nêu rõ dữ liệu | Chuẩn hóa bảng quyết định DMN (`DMN-001`), nêu rõ điều kiện logic: `INP = 1` VÀ cảm biến khay tác động; phân loại 3 trạng thái rõ ràng | `[03-requirements/business-rules.md](../03-requirements/business-rules.md)` |
| **3** | **Dây nối dài và giao cắt nhiều** | Kéo dây nối xuyên qua toàn bộ sơ đồ để quay về các bước trước, dễ tạo vòng lặp vô hạn | Phân rã thành chu trình con dùng chung (`WF-TRAY-CYCLE`) và máy trạng thái FSM có điều kiện thoát xác định | `[02-scenarios/workflows.md](../02-scenarios/workflows.md)`<br>`[04-experience/interaction-states.md](../04-experience/interaction-states.md)` |
| **4** | **Chưa phân biệt rõ chủ thể** | Nối liên tiếp Công nhân $\rightarrow$ PC $\rightarrow$ PLC $\rightarrow$ Servo mà không rõ ai sở hữu | Sử dụng sơ đồ làn trách nhiệm (Swimlanes) và biểu đồ trình tự (Sequence Diagram), phân rõ trách nhiệm của Worker, Pi, PLC, Cơ cấu | `[02-scenarios/workflows.md](../02-scenarios/workflows.md)`<br>`[05-architecture/contracts.md](../05-architecture/contracts.md)` |
| **5** | **Luồng xử lý lỗi chưa chặt chẽ** | Thiếu kịch bản mất nguồn, mất mạng, kẹt cửa, AI nhận diện nhầm với người dùng lấy sai | Xây dựng bảng mã lỗi chuẩn `CTR-004`, phân biệt `MISMATCH` với `UNDETERMINED`, chuẩn hóa Phương án A cô lập sự cố `CHỜ XÁC MINH` | `[05-architecture/contracts.md](../05-architecture/contracts.md)`<br>`[05-architecture/decisions.md](../05-architecture/decisions.md)` |
| **6** | **Lẫn hành động và điều kiện** | Dùng hình chữ nhật cho "MƯỢN"/"TRẢ" thay vì giá trị quyết định; nhầm lẫn giữa trạng thái và lệnh | Chuẩn hóa quy ước: Hành động là Động từ + Đối tượng; Quyết định có nhãn nhánh `[Hợp lệ]` / `[Sai lệch]`; Trạng thái tách riêng | `[02-scenarios/use-cases.md](../02-scenarios/use-cases.md)`<br>`[04-experience/interaction-states.md](../04-experience/interaction-states.md)` |

---

## 2. Bảng Kiểm Tra Điều kiện Bắt đầu Coding (Coding Readiness Checklist)

| Tiêu chí sẵn sàng | Trạng thái | Minh chứng kỹ thuật |
|---|:---:|---|
| **1. Đặc tả yêu cầu có mã định danh và tiêu chí đo lường** | **ĐẠT** | 100% yêu cầu có mã `REQ-FR-xxx`, `REQ-NFR-xxx` với giá trị định lượng cụ thể. |
| **2. Ranh giới hệ thống và Data Ownership rõ ràng** | **ĐẠT** | PLC độc quyền sở hữu điều khiển an toàn & phanh; Pi độc quyền sở hữu CSDL & AI. |
| **3. Mô hình dữ liệu và Hợp đồng giao tiếp đã khóa** | **ĐẠT** | Bản đồ Modbus TCP Memory Map (`CTR-001`) và DDL SQLite (`tools_storage.db`) đã cố định. |
| **4. Các điểm chưa kiểm chứng được cách ly an toàn** | **ĐẠT** | 6 vấn đề mở (C-01 đến C-06) được ghi nhận trong `docs-clarifications.md`, không làm tắc nghẽn việc lập trình các phần đã rõ. |
| **5. Ranh giới file cho phép sửa (Whitelist) đã phân chia** | **ĐẠT** | 7 Phiếu giao việc (`TASK-001` đến `TASK-007`) có whitelist file cụ thể, chống xung đột code. |
| **6. Bộ ca kiểm chứng nghiệm thu sẵn sàng** | **ĐẠT** | 14 Ca thử (`TC-xxx`) có kịch bản từng bước và điều kiện Pass/Fail rõ ràng để viết test tự động. |

---

## 3. Lệnh Bàn giao Thực thi cho Coding Agent

Hồ sơ kỹ thuật của Hệ thống Tủ lưu trữ Vertical Carousel đã đạt chuẩn chất lượng **Production Ready**. Các lập trình viên hoặc AI Coding Agents có thể nhận nhiệm vụ bắt đầu triển khai code ngay theo thứ tự:
1. Thực thi `TASK-007` (Modbus Driver & Idempotency) và `TASK-003` (Face Recognition).
2. Thực thi `TASK-004` (PLC Servo A5 FSM) và `TASK-005` (PLC Door FSM).
3. Thực thi `TASK-001` (Inventory Vision Poka-Yoke) và `TASK-006` (Safety Interlock).
4. Thực thi `TASK-002` (Kiosk UI Orchestrator & Option A).
