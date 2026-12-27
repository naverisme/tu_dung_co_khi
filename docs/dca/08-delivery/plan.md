# Kế hoạch Triển khai & Đồ thị Phụ thuộc DAG (Delivery Plan)

| Thuộc tính | Chi tiết |
| --- | --- |
| **Trạng thái** | Dự thảo kỹ thuật (Draft) |
| **Trụ cột DCA** | `08-delivery` |
| **Phạm vi áp dụng** | Lộ trình các mốc (Milestones), phân bổ công việc và đồ thị phụ thuộc DAG |
| **Mã định danh liên quan** | `PLAN-DAG-001`, `MS-00` đến `MS-05` |
| **Người chịu trách nhiệm** | Nhóm Kỹ thuật Hệ thống |
| **Ngày cập nhật** | 2026-11-05 |

---

## 1. Đồ thị Phụ thuộc Triển khai (Directed Acyclic Graph - DAG)

```mermaid
graph TD
    M0["M0: Chuẩn hóa Tài liệu 8 Trụ Cột DCA<br/>[ĐÃ HOÀN TẤT]"]
    
    subgraph STAGE_1["Giai đoạn 1: Cơ sở Kỹ thuật & Giao tiếp"]
        T007["TASK-007: Modbus TCP Driver & Idempotency<br/>(Vũ + Tùng)"]
        T003["TASK-003: Pipeline Nhận diện Face (CAM 1)<br/>(Nghị)"]
    end

    subgraph STAGE_2["Giai đoạn 2: Lập trình Điều khiển & Thị giác"]
        T004["TASK-004: FSM Điều khiển Servo A5 & Phanh<br/>(Tùng)"]
        T005["TASK-005: FSM Điều khiển Cửa Vít me & Mành quang<br/>(Tùng)"]
        T001["TASK-001: Pipeline Thị giác Poka-Yoke (CAM 2)<br/>(Vũ)"]
    end

    subgraph STAGE_3["Giai đoạn 3: Tích hợp Nghiệp vụ & An toàn"]
        T006["TASK-006: Khóa Liên động An toàn & Homing<br/>(Tùng)"]
        T002["TASK-002: Điều phối Nghiệp vụ Kiosk & Phương án A<br/>(Vũ)"]
    end

    subgraph STAGE_4["Giai đoạn 4: Thử nghiệm Tích hợp & Nghiệm thu"]
        INTEG_TEST["Kiểm thử Nghiệm thu 14 Ca Test (TC-001 .. TC-014)<br/>(Hiền + Cả nhóm)"]
        FINAL_COMMISSION["Bàn giao Vận hành Thử nghiệm tại Xưởng<br/>(Cả nhóm)"]
    end

    M0 --> T007
    M0 --> T003
    
    T007 --> T004
    T007 --> T005
    T007 --> T001

    T004 --> T006
    T005 --> T006
    T001 --> T002
    T003 --> T002
    T006 --> T002

    T002 --> INTEG_TEST
    T006 --> INTEG_TEST
    INTEG_TEST --> FINAL_COMMISSION
```

---

## 2. Lộ trình Triển khai theo từng Cột mốc (Milestones)

| Mốc | Tên cột mốc | Mục tiêu cốt lõi | Đầu ra bàn giao bắt buộc | Trạng thái |
|:---:|---|---|---|:---:|
| **`MS-00`** | **Chuẩn hóa Hồ sơ Kỹ thuật** | Khóa hồ sơ thiết kế theo 8 Trụ cột DCA, loại bỏ 6 lỗi thiết kế sơ đồ | Bộ tài liệu `docs/` hoàn chỉnh, ma trận truy vết khép kín | **HOÀN THÀNH** |
| **`MS-01`** | **Giao thức & Truyền thông** | Thông suốt mạng Modbus TCP giữa Raspberry Pi và PLC với cơ chế Nonce | Script Python đọc/ghi thanh ghi PLC có Nonce, kiểm thử `TC-COMM-001` đạt Pass | Kế tiếp |
| **`MS-02`** | **Điều khiển Cơ điện & Cửa** | Hoàn thiện FSM servo A5, phanh từ và FSM cửa vít me trên PLC | Chương trình PLC Ladder, video chạy thử nghiệm servo và cửa có mành quang | Kế tiếp |
| **`MS-03`** | **Thị giác Máy tính Độc lập** | Hoàn thiện module nhận diện mặt (CAM 1) và kiểm đếm hộc khay (CAM 2) | Benchmark FAR/FRR mặt đạt chuẩn, benchmark kiểm đếm 3 trạng thái đạt $\ge 98\%$ | Kế tiếp |
| **`MS-04`** | **Tích hợp Kiosk UI & Nghiệp vụ** | Tích hợp toàn diện chu trình mượn/trả và ngoại lệ Phương án A | Bản Kiosk Web UI chạy trên Pi, kịch bản Phương án A tự động dừng phiên thành công | Kế tiếp |
| **`MS-05`** | **Nghiệm thu Thực tế & Bàn giao** | Chạy thử nghiệm 50 chu trình liên tục tại phân xưởng cơ khí | Biên bản nghiệm thu 14 ca test (`TC-xxx`), báo cáo NCKH | Kế tiếp |

---

## 3. Đường găng Kỹ thuật (Critical Path Analysis)

Đường găng quyết định tiến độ toàn dự án là chuỗi:  
$$\text{MS-00} \longrightarrow \text{TASK-007 (Modbus)} \longrightarrow \text{TASK-004 (Servo)} \longrightarrow \text{TASK-006 (Safety Interlock)} \longrightarrow \text{TASK-002 (Kiosk & Option A)} \longrightarrow \text{INTEG\_TEST}$$

> **Cảnh báo tiến độ:** Mọi sự chậm trễ trong việc cấu hình module mạng PLC hoặc điều khiển phanh Servo A5 (`TASK-004`) sẽ làm chậm toàn bộ các mốc tích hợp thị giác và giao diện người dùng tiếp theo.
