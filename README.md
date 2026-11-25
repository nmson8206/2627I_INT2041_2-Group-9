# Hệ thống nhắc nhở và đánh giá tư thế ngồi bằng AI
*(AI-Powered Posture Monitoring and Reminder System)*

[![Python Version](https://img.shields.io/badge/Python-3.10%20%7C%203.11%20%7C%203.12-blue.svg)](https://www.python.org/)
[![GUI Framework](https://img.shields.io/badge/GUI-PySide6-green.svg)](https://wiki.qt.io/Qt_for_Python)
[![Computer Vision](https://img.shields.io/badge/CV-OpenCV%20%7C%20MediaPipe-orange.svg)](https://developers.google.com/mediapipe)
[![Course](https://img.shields.io/badge/Course-INT2041%202-purple.svg)](#)

> **Môn học:** Tương tác người máy (INT2041 2)  
> **Giảng viên hướng dẫn:** Ngô Thị Duyên  
> **Nhóm thực hiện:** Nhóm 9 (Khóa 26-27)

---

## 1. THÔNG TIN TỔNG QUAN ĐỀ TÀI

### 1.1 Tên đề tài
- **Tiếng Việt:** Hệ thống nhắc nhở và đánh giá tư thế ngồi bằng trí tuệ nhân tạo.
- **Tiếng Anh:** AI-Powered Posture Monitoring and Reminder System.

### 1.2 Bài toán đặt ra
Học sinh, sinh viên và người đi làm văn phòng thường xuyên phải ngồi trước màn hình máy tính trong thời gian dài liên tục. Việc cúi đầu, khom lưng, nghiêng người hoặc duy trì tư thế ngồi sai lệch trong nhiều giờ dẫn đến nguy cơ cao mắc các bệnh về cột sống, đau mỏi vai gáy và suy giảm sức khỏe cơ xương khớp. Người dùng thường khó tự ý thức và điều chỉnh tư thế của mình trong lúc đang tập trung làm việc hoặc học tập.

### 1.3 Điểm nổi bật & Giải pháp
Hệ thống giải quyết triệt để các hạn chế của những giải pháp hiện hành thông qua các đặc trưng:
- **Hoạt động nền (System Tray):** Cho phép thu nhỏ vào khay hệ thống, âm thầm theo dõi và nhắc nhở mà không làm che khuất hay gián đoạn không gian làm việc của người dùng.
- **Tối ưu hóa tài nguyên:** Phân tích khung hình theo chu kỳ thông minh (smart FPS throttle), giảm thiểu độ phân giải xử lý cục bộ, đảm bảo máy không bị nóng và không gây hao pin laptop.
- **Nhắc nhở có ngữ cảnh:** Chỉ kích hoạt cảnh báo khi phát hiện tư thế sai kéo dài quá một khoảng thời gian nhất định (threshold), tích hợp cơ chế thời gian chờ (cooldown) để tránh gửi thông báo liên tục gây phiền nhiễu.
- **Bảo mật và quyền riêng tư:** Toàn bộ quá trình phân tích hình ảnh và điểm mốc cơ thể được xử lý trực tiếp trên thiết bị (on-device local processing); không lưu trữ, không thu thập và tuyệt đối không tải video của người dùng lên internet.

---

## 2. HƯỚNG DẪN CÀI ĐẶT MÔI TRƯỜNG PHÁT TRIỂN

### 2.1 Yêu cầu hệ thống
- **Hệ điều hành:** Windows 10/11, macOS, hoặc Linux (Ubuntu 20.04 trở lên).
- **Phần cứng:**
  - Webcam tích hợp trên laptop hoặc camera gắn ngoài qua cổng USB.
  - RAM tối thiểu 8GB (khuyến nghị 16GB).
- **Phiên bản Python:** Khuyến nghị sử dụng **Python 3.10 hoặc 3.11** (hoặc 3.12) để đạt độ tương thích tốt nhất với thư viện `mediapipe` và `PySide6`.

---

### 2.2 Tạo môi trường ảo và cài đặt dự án

#### Bước 1: Tải mã nguồn về máy
```bash
git clone https://github.com/your-username/2627I_INT2041_2-Group-9.git
cd 2627I_INT2041_2-Group-9
```

#### Bước 2: Tạo và kích hoạt môi trường ảo (Virtual Environment)
- **Trên Windows (PowerShell):**
  ```powershell
  python -m venv venv
  .\venv\Scripts\Activate.ps1
  ```
  *(Nếu gặp chính sách bảo mật Script Execution, chạy lệnh: `Set-ExecutionPolicy RemoteSigned -Scope CurrentUser`)*

- **Trên Windows (Command Prompt):**
  ```cmd
  python -m venv venv
  venv\Scripts\activate.bat
  ```

- **Trên macOS / Linux:**
  ```bash
  python3 -m venv venv
  source venv/bin/activate
  ```

---

### 2.3 Cài đặt các thư viện phụ thuộc (`requirements.txt`)

Sau khi đã kích hoạt môi trường ảo `venv`, tiến hành nâng cấp `pip` và cài đặt toàn bộ gói phụ thuộc:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

#### Các thư viện công nghệ chủ chốt:
| Thư viện | Phiên bản | Vai trò trong hệ thống |
| :--- | :--- | :--- |
| `opencv-python` / `opencv-contrib-python` | `4.11.0.86` | Kết nối camera, thu nhận luồng hình ảnh thời gian thực và xử lý ảnh |
| `mediapipe` | `0.10.21` | Trích xuất tọa độ không gian các điểm mốc cơ thể (Pose Landmarks) |
| `scikit-learn`, `numpy`, `pandas` | Mới nhất | Tiền xử lý dữ liệu, tính góc hình học và chạy bộ phân loại tư thế |
| `PySide6` | `6.12.0` | Xây dựng giao diện ứng dụng Desktop, thống kê trực quan và khay hệ thống |
| `pytest`, `ruff` | Mới nhất | Kiểm thử tự động và định dạng chuẩn hóa code |

---

### 2.4 Kiểm tra môi trường hoạt động

Chạy đoạn mã sau để kiểm tra nhanh môi trường cài đặt và kết nối camera:

```python
# test_env.py
import cv2
import mediapipe as mp
import PySide6
import numpy as np

print(f"[✓] PySide6: {PySide6.__version__}")
print(f"[✓] OpenCV : {cv2.__version__}")
print(f"[✓] NumPy  : {np.__version__}")

# Kiểm tra camera
cap = cv2.VideoCapture(0)
if not cap.isOpened():
    print("[!] CẢNH BÁO: Không thể mở Webcam. Vui lòng cấp quyền truy cập Camera cho ứng dụng!")
else:
    ret, frame = cap.read()
    if ret:
        print(f"[✓] Webcam hoạt động bình thường! Kích thước khung hình: {frame.shape}")
    cap.release()

# Khởi tạo MediaPipe Pose
mp_pose = mp.solutions.pose
pose = mp_pose.Pose(static_image_mode=False, min_detection_confidence=0.5)
print("[✓] MediaPipe Pose đã sẵn sàng!")
```

Chạy lệnh:
```bash
python test_env.py
```

---

### 2.5 Dữ liệu huấn luyện (Dataset)

Dự án sử dụng tập dữ liệu tư thế ngồi công khai:
- **Tên dataset:** `SPD-YOLO`
- **Kaggle Link:** [https://www.kaggle.com/datasets/xiaokonglong80/spd-yolo](https://www.kaggle.com/datasets/xiaokonglong80/spd-yolo)
- **Khuyến nghị cấu trúc thư mục dữ liệu:**
  ```text
  2627I_INT2041_2-Group-9/
  ├── data/
  │   ├── raw/              # Dữ liệu ảnh gốc tải từ Kaggle (đã thêm vào .gitignore)
  │   └── processed/        # Dữ liệu tọa độ điểm mốc (landmarks CSV/NPZ)
  ├── docs/                 # Tài liệu phân công và báo cáo dự án
  ├── models/               # Trọng số mô hình đã huấn luyện (.pkl, .onnx)
  ├── src/                  # Mã nguồn ứng dụng
  └── requirements.txt
  ```
### 3. Chạy demo chương trình
Mở terminal tại thư mục gốc của dự án và chạy:
```bash
.\.venv\Scripts\python.exe main.py

## Build ứng dụng (.exe)

> Yêu cầu: Windows 10/11 và Python 3.11.
> Mở PowerShell tại thư mục gốc của dự án.

**Copy toàn bộ lệnh dưới đây để cài đặt và build:**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

**Nếu đã cài đặt môi trường, chỉ cần chạy:**

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

**Mở ứng dụng sau khi build:**

```powershell
.\dist\PostureAI\PostureAI.exe
```

### Chia sẻ ứng dụng

Nén toàn bộ thư mục `dist/PostureAI/` thành ZIP và gửi
cho người dùng. Giải nén và mở `PostureAI.exe`.

Không cần cài Python trên máy người dùng.
Không xóa thư mục `_internal`.

