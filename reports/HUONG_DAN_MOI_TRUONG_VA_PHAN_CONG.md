# PHÂN CÔNG NHIỆM VỤ VÀ QUY CHUẨN PHỐI HỢP DỰ ÁN
**Dự án:** Hệ thống nhắc nhở và đánh giá tư thế ngồi bằng AI  
*(AI-Powered Posture Monitoring and Reminder System)*  
**Môn học:** Tương tác người máy (INT2041 2) – Giảng viên hướng dẫn: **Ngô Thị Duyên**  
**Nhóm thực hiện:** Nhóm 9 – Khóa 26-27  

> 📌 **Lưu ý:** Phần **Tổng quan đề tài** và **Hướng dẫn cài đặt môi trường (Setup Guide)** đã được chuyển và cập nhật đầy đủ tại [**README.md**](../README.md).

---

## MỤC LỤC
1. [Phân công nhiệm vụ chi tiết (Theo Báo cáo 1)](#1-phân-công-nhiệm-vụ-chi-tiết-theo-báo-cáo-1)
   - [1.1 Bảng phân công theo thành viên](#11-bảng-phân-công-theo-thành-viên)
   - [1.2 Sản phẩm đầu ra dự kiến (Expected Deliverables)](#12-sản-phẩm-đầu-ra-dự-kiến-expected-deliverables)
   - [1.3 Kế hoạch đánh giá (Evaluation Plan)](#13-kế-hoạch-đánh-giá-evaluation-plan)
2. [Quy chuẩn phối hợp kỹ thuật](#2-quy-chuẩn-phối-hợp-kỹ-thuật)
   - [2.1 Chuẩn Interface kết nối giữa các mô-đun](#21-chuẩn-interface-kết-nối-giữa-các-mô-đun)
   - [2.2 Quy ước xử lý ngoại lệ (Exception Handling)](#22-quy-ước-xử-lý-ngoại-lệ-exception-handling)
3. [Quy định làm việc với Git & GitHub](#3-quy-định-làm-việc-với-git--github)
   - [3.1 Chiến lược phân nhánh (Branching Model)](#31-chiến-lược-phân-nhánh-branching-model)
   - [3.2 Quy chuẩn Commit & Pull Request](#32-quy-chuẩn-commit--pull-request)

---

## 1. PHÂN CÔNG NHIỆM VỤ CHI TIẾT (THEO BÁO CÁO 1)

Dựa trên nội dung tại **Mục 10. Phân công nhiệm vụ | Team Responsibilities** trong Báo cáo Bài tập lớn 1, các thành viên đảm nhận vai trò và trách nhiệm cụ thể như sau:

### 1.1 Bảng phân công theo thành viên

| STT | Thành viên | Mã sinh viên | Vai trò đảm nhiệm | Nhiệm vụ chi tiết |
| :---: | :--- | :---: | :--- | :--- |
| **1** | **Nguyễn Minh Sơn** | **24021614** | **Thị giác máy tính**<br>*(Computer Vision)* | • Thu nhận và tiền xử lý khung hình.<br>• Xây dựng pipeline kết nối camera qua OpenCV.<br>• Tích hợp dữ liệu điểm mốc cơ thể (MediaPipe Pose Landmarks: vai, mắt, tai, trục lưng...).<br>• Kiểm thử độ bền và độ tin cậy dưới các điều kiện ánh sáng và góc quay khác nhau. |
| **2** | **Ngô Nguyễn Nhật Minh** | **24021566** | **Mạng AI / Học máy**<br>*(AI/ML)* | • Thu thập và tiền xử lý dữ liệu từ tập dữ liệu `SPD-YOLO`.<br>• Thiết lập mô hình baseline.<br>• Huấn luyện, tối ưu và tinh chỉnh bộ phân loại tư thế.<br>• Đánh giá các chỉ số định lượng: **Precision, Recall, F1-score**, sai số tọa độ điểm mốc. |
| **3** | **Trịnh Thiên Quang** | **24021611** | **UI/UX & Phân tích**<br>*(UI/UX & Analytics)* | • Thiết kế và lập trình giao diện ứng dụng desktop bằng `PySide6`.<br>• Lập trình luồng nhận và hiển thị video thời gian thực từ OpenCV lên giao diện một cách mượt mà.<br>• Xây dựng luồng điều khiển (Bật / Tắt / Tạm dừng theo dõi, cấu hình mức độ/thời gian nhắc nhở).<br>• Trực quan hóa dữ liệu thống kê phiên sử dụng (thời lượng ngồi, tỷ lệ tư thế chuẩn, số lần cảnh báo).<br>• Đánh giá trải nghiệm người dùng (UX survey định lượng). |
| **4** | **Lại Tuấn Đức** | **24021414** | **Tích hợp & Backend**<br>*(Integration & Backend)* | • Thiết kế kiến trúc tổng thể ứng dụng.<br>• Kết nối, đồng bộ các mô-đun AI/CV với giao diện người dùng.<br>• Quản lý cấu hình cục bộ và dữ liệu thống kê phiên (SQLite hoặc file JSON).<br>• Tối ưu hóa tài nguyên chạy nền (thu nhỏ vào khay hệ thống - System Tray, tối ưu FPS chu kỳ khi chạy nền để giảm tải CPU/pin).<br>• Đóng gói sản phẩm và quản trị tiến độ mã nguồn. |

---

### 1.2 Sản phẩm đầu ra dự kiến (Expected Deliverables)
1. **Ứng dụng Desktop hoàn chỉnh:** Cài đặt và vận hành ổn định trên máy tính, hỗ trợ bật/tắt camera và giám sát tư thế theo thời gian thực.
2. **Mô-đun CV & AI:** Pipeline xử lý hình ảnh, trích xuất điểm mốc cơ thể và thuật toán phân loại/đánh giá tư thế.
3. **Hệ thống cảnh báo thông minh:** Cơ chế phát cảnh báo có ngữ cảnh, giới hạn tần suất nhắc nhở (cooldown) và cho phép tùy chỉnh ngưỡng đánh giá.
4. **Giao diện người dùng & Thống kê:** Dashboard theo dõi trực quan trạng thái tư thế và biểu đồ thống kê phiên làm việc.
5. **Mã nguồn & Tài liệu kỹ thuật:** Toàn bộ source code được quản lý trên GitHub kèm tài liệu cài đặt, vận hành và kiến trúc.
6. **Video Demo kịch bản thử nghiệm:** Minh họa khả năng nhận diện các tư thế thực tế và kết quả kiểm thử vận hành.

---

### 1.3 Kế hoạch đánh giá (Evaluation Plan)
Hệ thống được đánh giá toàn diện trên 5 nhóm tiêu chí:
- **Chất lượng nhận diện:** Đánh giá Precision, Recall, F1-score và sai số tọa độ điểm mốc (Pose Landmarks) trên tập kiểm thử.
- **Hiệu quả cảnh báo:** Đo tỷ lệ cảnh báo đúng/sai và độ trễ phản hồi từ thời điểm phát hiện tư thế sai. Giảm thiểu báo sai và tránh làm phiền người dùng.
- **Hiệu năng hệ thống:** Đo tốc độ khung hình (FPS), tỷ lệ tiêu thụ CPU/RAM và độ trễ giao diện. Đảm bảo ứng dụng chạy mượt mà khi người dùng làm việc song song các tác vụ khác.
- **Độ bền:** Kiểm thử vận hành liên tục trong thời gian dài dưới các điều kiện ánh sáng/góc máy khác nhau; phòng ngừa hiện tượng rò rỉ bộ nhớ (memory leaks).
- **Trải nghiệm người dùng:** Khảo sát định lượng về tính thân thiện của giao diện và mức độ hợp lý của tần suất nhắc nhở.

---

## 2. QUY CHUẨN PHỐI HỢP KỸ THUẬT

### 2.1 Chuẩn Interface kết nối giữa các mô-đun

- **Giữa Computer Vision (Sơn) và AI/ML (Minh):**
  - Input: Khung hình chuẩn hóa từ OpenCV `numpy.ndarray`.
  - Output từ CV: Tọa độ Normalized Landmarks dạng dictionary hoặc array:
    ```python
    landmarks = {
        "nose": (x, y, z, visibility),
        "left_shoulder": (x, y, z, visibility),
        "right_shoulder": (x, y, z, visibility),
        "left_ear": (x, y, z, visibility),
        "right_ear": (x, y, z, visibility),
        # ...
    }
    ```

- **Giữa AI/ML (Minh) và Backend / UI (Đức & Quang):**
  - AI Module cung cấp hàm suy luận: `evaluate_posture(landmarks) -> PostureResult`:
    ```python
    @dataclass
    class PostureResult:
        state: str           # "GOOD", "SLOUCH", "FORWARD_HEAD", "LEAN_LEFT", ...
        confidence: float    # 0.0 -> 1.0
        angles: dict         # {"neck_angle": float, "torso_angle": float}
        timestamp: float     # time.time()
    ```

### 2.2 Quy ước xử lý ngoại lệ (Exception Handling)
- Khi khung hình không có người (`NO_PERSON_DETECTED`): Giữ trạng thái `IDLE`, không tính vào thời gian sai và không phát cảnh báo.
- Khi mất tín hiệu webcam (`CAMERA_ERROR`): Gửi tín hiệu ngắt kết nối an toàn đến Backend và hiển thị thông báo trạng thái trên UI, không làm crash ứng dụng.

---

## 3. QUY ĐỊNH LÀM VIỆC VỚI GIT & GITHUB

### 3.1 Chiến lược phân nhánh (Branching Model)
- `main`: Nhánh ổn định, chứa các phiên bản phát hành (release/milestone).
- `develop`: Nhánh tích hợp chính của nhóm.
- Nhánh tính năng (`feature/`):
  - Sơn (CV): `feature/cv-camera-pipeline`
  - Minh (AI): `feature/ai-model-training`
  - Quang (UI): `feature/ui-dashboard`
  - Đức (Integration): `feature/integration-backend`

### 3.2 Quy chuẩn Commit & Pull Request
- Commit rõ ràng theo chuẩn Conventional Commits:  
  - `feat: add webcam streaming thread in PySide6`
  - `fix: handle missing landmarks when user leaves frame`
  - `docs: update setup instructions`
- Mọi Pull Request vào `develop` phải được ít nhất 1 thành viên khác review và phê duyệt trước khi merge.
