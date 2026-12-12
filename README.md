# PostureAI – Hệ thống nhắc nhở và đánh giá tư thế ngồi bằng AI

*(AI-Powered Posture Monitoring and Reminder System)*

[![Python](https://img.shields.io/badge/Python-3.11-blue.svg)](https://www.python.org/)
[![GUI](https://img.shields.io/badge/GUI-PySide6-green.svg)](https://wiki.qt.io/Qt_for_Python)
[![CV](https://img.shields.io/badge/CV-OpenCV%20%7C%20MediaPipe-orange.svg)](https://developers.google.com/mediapipe)
[![ML](https://img.shields.io/badge/ML-Scikit--learn-yellow.svg)](https://scikit-learn.org/)
[![Database](https://img.shields.io/badge/Database-SQLite-blue.svg)](https://www.sqlite.org/)
[![Course](https://img.shields.io/badge/Course-INT2041%202-purple.svg)](#)

> **Môn học:** Tương tác người máy (INT2041 2)  
> **Giảng viên hướng dẫn:** Ngô Thị Duyên  
> **Nhóm thực hiện:** Nhóm 9 (Năm học 2026–2027)

---

## 1. THÔNG TIN TỔNG QUAN ĐỀ TÀI

### 1.1 Tên đề tài

- **Tiếng Việt:** Hệ thống nhắc nhở và đánh giá tư thế ngồi bằng trí tuệ nhân tạo.
- **Tiếng Anh:** AI-Powered Posture Monitoring and Reminder System.
- **Tên ứng dụng:** PostureAI.

### 1.2 Bài toán đặt ra

Học sinh, sinh viên và nhân viên văn phòng thường xuyên phải
ngồi trước màn hình máy tính trong thời gian dài.

Việc duy trì các tư thế không phù hợp như cúi đầu, nghiêng
người hoặc khom lưng có thể góp phần gây đau mỏi vai gáy,
khó chịu và ảnh hưởng đến sức khỏe cơ xương khớp.

Trong quá trình học tập và làm việc, người dùng thường khó
chủ động nhận biết và điều chỉnh tư thế của mình.

PostureAI được xây dựng nhằm hỗ trợ người dùng theo dõi
tư thế ngồi theo thời gian thực thông qua webcam, phát hiện
các tư thế không phù hợp và đưa ra lời nhắc điều chỉnh.

### 1.3 Mục tiêu

- Xây dựng ứng dụng desktop theo dõi tư thế ngồi bằng webcam.
- Ứng dụng thị giác máy tính để trích xuất điểm mốc cơ thể.
- Sử dụng học máy để phân loại tư thế ngồi.
- Cung cấp lời nhắc phù hợp với từng loại tư thế.
- Hạn chế cảnh báo liên tục gây phiền nhiễu cho người dùng.
- Theo dõi và thống kê quá trình sử dụng.
- Tối ưu tài nguyên để ứng dụng có thể hoạt động nền.
- Bảo vệ quyền riêng tư thông qua xử lý dữ liệu cục bộ.

---

## 2. CÁC CHỨC NĂNG CHÍNH

### 2.1 Theo dõi tư thế theo thời gian thực

Hệ thống sử dụng webcam để thu nhận hình ảnh người dùng,
trích xuất các điểm mốc cơ thể bằng MediaPipe và phân tích
các đặc trưng hình học phục vụ phân loại tư thế.

Kết quả đánh giá được chia thành ba trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| GOOD | Tư thế phù hợp với tiêu chí của hệ thống |
| BAD | Phát hiện tư thế không phù hợp |
| UNKNOWN | Chưa đủ thông tin để đưa ra kết luận |

Ngoài trạng thái tổng quát, hệ thống cung cấp thông tin
chi tiết về loại tư thế và lời nhắc điều chỉnh tương ứng.

### 2.2 Hiệu chỉnh theo người dùng

Khi bắt đầu theo dõi, hệ thống thực hiện hiệu chỉnh dựa
trên các điểm mốc cơ thể của người dùng.

Quá trình này giúp xây dựng mốc tham chiếu cá nhân,
hạn chế ảnh hưởng của sự khác biệt về hình thể,
vị trí ngồi và khoảng cách đến camera.

Người dùng cần ngồi thẳng và giữ tư thế ổn định
trong quá trình hiệu chỉnh.

### 2.3 Nhắc nhở và cảnh báo

Hệ thống không phát cảnh báo ngay khi phát hiện một
khung hình có tư thế không phù hợp.

Cảnh báo chỉ được kích hoạt khi trạng thái BAD kéo dài
đủ thời gian được thiết lập.

Cơ chế cảnh báo bao gồm:

- Ngưỡng thời gian duy trì tư thế BAD.
- Khoảng thời gian chờ giữa hai lần cảnh báo.
- Xử lý gián đoạn nhận diện ngắn hạn.
- Lời nhắc phù hợp với loại tư thế được phát hiện.

Khi xuất hiện trạng thái UNKNOWN trong thời gian ngắn,
hệ thống tạm dừng bộ đếm cảnh báo thay vì đặt lại ngay.

Nếu trạng thái UNKNOWN kéo dài từ 1 giây trở lên,
chuỗi thời gian BAD trước đó sẽ được đặt lại.

### 2.4 Thống kê và lịch sử

Hệ thống ghi nhận thông tin trong mỗi phiên theo dõi:

- Tổng thời gian theo dõi.
- Thời gian ở trạng thái GOOD.
- Thời gian ở trạng thái BAD.
- Thời gian ở trạng thái UNKNOWN.
- Tỷ lệ thời gian duy trì tư thế GOOD.
- Số lần cảnh báo.

Thông tin phiên được lưu trữ bằng SQLite trên thiết bị,
cho phép người dùng xem lại lịch sử theo dõi.

Tỷ lệ GOOD phản ánh kết quả đánh giá của hệ thống
trong phiên sử dụng, không phải độ chính xác của mô hình.

### 2.5 Cài đặt cá nhân

Ứng dụng hỗ trợ cấu hình các thông số theo dõi,
bao gồm lựa chọn camera và thời gian cảnh báo.

Các thiết lập được lưu trữ cục bộ để có thể sử dụng lại
trong những lần khởi động tiếp theo.

#### Nhắc nghỉ mắt theo thời gian hiện diện và quy tắc 20–20–20

Trong **Cài đặt → Nghỉ mắt**, có thể bật/tắt lời nhắc và chọn chu kỳ
từ **1 đến 120 phút** (mặc định **20 phút**). Thay đổi được lưu cục bộ,
áp dụng ngay và bắt đầu một chu kỳ mới sau khi lưu thành công.

Mặc định dựa trên [khuyến nghị của American Optometric Association (AOA)](https://www.aoa.org/healthy-eyes/eye-and-vision-conditions/computer-vision-syndrome):
mỗi 20 phút dùng màn hình, nhìn một vật ở xa khoảng **6 mét (20 feet)**
trong **ít nhất 20 giây**. Đây là khuyến nghị nghỉ mắt, không phải giới hạn
thời gian nhìn màn hình an toàn tuyệt đối cho mọi người.

- Ước lượng thời gian có người trước camera khi phiên đang theo dõi, kể cả
  khi thu nhỏ hoặc chuyển trang. Tận dụng điểm mốc đầu/vai từ MediaPipe,
  không chạy thêm mô hình theo dõi ánh nhìn. Trạng thái tư thế `UNKNOWN`
  (ví dụ khi hiệu chỉnh) độc lập với trạng thái hiện diện.
- Nếu không thấy người, cho phép gián đoạn ngắn tối đa **3 giây**, sau đó
  ngừng cộng thời gian và giữ bộ đếm. Vắng mặt liên tục **60 giây** trên
  luồng ảnh còn cập nhật được coi là khoảng rời chỗ ước lượng: đặt lại chu kỳ,
  đóng lời nhắc đang chờ và chờ người quay lại mới tính tiếp.
- 3 giây/60 giây là ngưỡng kỹ thuật để hạn chế nhận diện chập chờn,
  không phải ngưỡng y khoa. Rời chỗ chưa xác nhận người dùng thực sự nghỉ mắt.
- Chờ camera, tạm dừng thủ công, hình ảnh không đủ chất lượng và lỗi đọc ảnh
  không được tính là đã nghỉ. Nếu không có quan sát mới trong **2 giây**,
  tự ngừng cộng; khoảng mất dữ liệu không tự đặt lại chu kỳ.
- Đến hạn, hiển thị hộp nhắc không chặn ứng dụng và thông báo khay hệ thống
  nếu môi trường hỗ trợ khay hệ thống.
- Bấm **Bắt đầu nghỉ 20 giây**, sau đó nhìn ra xa; hộp nhắc tự đóng khi hết
  thời gian. Không cần nhìn bộ đếm. Cảnh báo tư thế tạm ngừng trong lúc nghỉ;
  camera và thống kê phiên vẫn tiếp tục hoạt động.
- **Bỏ qua lần này** hoặc đóng hộp nhắc sẽ bắt đầu chu kỳ tiếp theo.
  Tạm dừng/kết thúc phiên sẽ đóng hộp nhắc; phiên mới tính lại từ đầu.
- Thẻ trạng thái hiển thị tiến độ và lý do ngừng tính. Bộ đếm chưa xác định
  được ánh nhìn, phân biệt mọi trường hợp che camera hoặc xác nhận nghỉ mắt.
  File cài đặt cũ tự nhận các giá trị mặc định mới.

### 2.6 Hoạt động nền và tối ưu tài nguyên

Quá trình thu nhận hình ảnh và phân tích tư thế được
thực hiện trong luồng xử lý riêng, hạn chế việc chặn
luồng giao diện người dùng.

Khi cửa sổ ứng dụng được thu nhỏ:

- Tạm ngừng cập nhật hình ảnh xem trước.
- Tiếp tục thu nhận và phân tích hình ảnh.
- Tiếp tục thống kê tư thế.
- Tiếp tục xử lý cảnh báo.

Ứng dụng hỗ trợ tích hợp khay hệ thống khi môi trường
và cấu hình tương ứng cho phép.

Việc thu nhỏ cửa sổ không đồng nghĩa với việc
tạm dừng hoặc kết thúc phiên theo dõi.

---

## 3. KIẾN TRÚC HỆ THỐNG

### 3.1 Kiến trúc tổng thể

Hệ thống được tổ chức theo kiến trúc module,
phân chia trách nhiệm giữa các thành phần
Computer Vision, AI/ML, Backend và UI.

```mermaid
flowchart TD
    A[Camera] --> B[Computer Vision]
    B --> C[Trích xuất điểm mốc cơ thể]
    C --> D[AI/ML]
    D --> E[Kết quả đánh giá tư thế]
    E --> F[Backend]
    F --> G[Quản lý cảnh báo]
    F --> H[Thống kê phiên]
    H --> I[(SQLite)]
    G --> J[Giao diện người dùng]
    H --> J
    J -->|Điều khiển phiên và cài đặt| F
    A -->|Hình ảnh xem trước| J
```

### 3.2 Trách nhiệm của các module

| Module | Trách nhiệm |
|---|---|
| Computer Vision | Thu nhận hình ảnh, tiền xử lý và trích xuất điểm mốc cơ thể |
| AI/ML | Xây dựng đặc trưng, hiệu chỉnh và phân loại tư thế |
| Backend | Điều phối pipeline, quản lý phiên, cảnh báo, cấu hình và lưu trữ |
| UI/UX | Hiển thị thông tin, thống kê, cảnh báo và tiếp nhận tương tác |
| Database | Lưu trữ lịch sử các phiên theo dõi |

Các module giao tiếp thông qua những cấu trúc dữ liệu
chung được định nghĩa trong `backend/contracts.py`.

### 3.3 Luồng xử lý

1. Người dùng bắt đầu phiên theo dõi từ giao diện.
2. Backend khởi tạo luồng xử lý và mở camera.
3. Computer Vision tiếp nhận và xử lý từng khung hình.
4. AI/ML phân tích các điểm mốc và đánh giá tư thế.
5. Backend tiếp nhận kết quả GOOD, BAD hoặc UNKNOWN.
6. Bộ quản lý cảnh báo kiểm tra điều kiện nhắc nhở.
7. Bộ thống kê cập nhật thông tin phiên theo dõi.
8. Giao diện hiển thị kết quả cho người dùng.
9. Khi kết thúc phiên, thông tin thống kê được lưu vào SQLite.

---

## 4. CÔNG NGHỆ SỬ DỤNG

| Công nghệ | Vai trò |
|---|---|
| Python | Ngôn ngữ lập trình chính |
| OpenCV | Kết nối camera và xử lý hình ảnh |
| MediaPipe | Trích xuất điểm mốc cơ thể |
| NumPy | Tính toán và xử lý dữ liệu số |
| Pandas | Xử lý dữ liệu huấn luyện |
| Scikit-learn | Huấn luyện và sử dụng mô hình học máy |
| Joblib | Lưu trữ và tải mô hình |
| PySide6 | Xây dựng giao diện desktop và xử lý đa luồng |
| SQLite | Lưu trữ lịch sử phiên theo dõi |
| Unittest / Pytest | Kiểm thử tự động |
| PyInstaller | Đóng gói ứng dụng Windows |
| GitHub Actions | Tự động hóa kiểm thử |

Phiên bản cụ thể của các thư viện được quản lý
trong file `requirements.txt`.

PySide6 dùng bản vá **6.12.1** để tránh lỗi phát tín hiệu của 6.12.0 trên
Python 3.10/3.11 ([Qt PYSIDE-3474](https://qt-project.atlassian.net/browse/PYSIDE-3474)).

---

## 5. CẤU TRÚC DỰ ÁN

```text
2627I_INT2041_2-Group-9/
├── AI_ML/                 # Phân loại tư thế và học máy
├── computer_vision/       # Camera và xử lý hình ảnh
├── backend/               # Điều phối và quản lý hệ thống
├── ui/                    # Giao diện người dùng
├── assets/                # Tài nguyên ứng dụng
├── data/                  # Dữ liệu và lưu trữ cục bộ
├── models/                # Mô hình đã huấn luyện
├── tests/                 # Kiểm thử tự động
├── benchmarks/            # Công cụ đánh giá hiệu năng
├── reports/               # Tài liệu và báo cáo
├── .github/workflows/     # Quy trình kiểm thử tự động
├── main.py                # Điểm khởi chạy ứng dụng
├── requirements.txt       # Danh sách thư viện phụ thuộc
├── build.ps1              # Script đóng gói Windows
├── PostureAI.spec         # Cấu hình PyInstaller
├── PIPELINE_V0_README.md   # Tài liệu nguyên mẫu tích hợp V0
└── README.md              # Tài liệu tổng quan
```

---

## 6. DỮ LIỆU VÀ MÔ HÌNH HỌC MÁY

### 6.1 Dữ liệu huấn luyện

Trong giai đoạn nghiên cứu ban đầu, nhóm khảo sát
tập dữ liệu công khai SPD-YOLO.

Tuy nhiên, dữ liệu này không phải nguồn huấn luyện
chính của mô hình được tích hợp trong ứng dụng.

Nhóm xây dựng dữ liệu tư thế thông qua quá trình
thu thập thực nghiệm bằng webcam, sử dụng MediaPipe
để trích xuất các điểm mốc cơ thể và lưu dữ liệu
phục vụ huấn luyện dưới dạng CSV.

Tham khảo hướng dẫn thu thập dữ liệu tại:

[Hướng dẫn thu thập dữ liệu](HUONG_DAN_THU_DU_LIEU.md)

### 6.2 Mô hình phân loại

Mô hình được tích hợp trong ứng dụng:

```text
models/posture6.joblib
```

Hệ thống sử dụng các đặc trưng hình học được xây dựng
từ điểm mốc cơ thể để phân loại tư thế.

Quá trình phân tích bao gồm:

1. Hiệu chỉnh mốc tham chiếu theo người dùng.
2. Trích xuất đặc trưng hình học.
3. Dự đoán bằng mô hình học máy.
4. Làm mượt kết quả dự đoán theo thời gian.
5. Xác định trạng thái GOOD, BAD hoặc UNKNOWN.

Các nhóm tư thế chính bao gồm:

| Nhãn | Mô tả |
|---|---|
| GOOD | Tư thế phù hợp |
| FORWARD_HEAD | Đầu hoặc thân người cúi về phía trước |
| HEAD_TILT | Đầu nghiêng sang một bên |
| LEAN_SIDE | Người hoặc vai lệch sang một bên |
| LEAN_BACK | Người ngả về phía sau |

Một số nhãn tư thế trong các phiên bản mô hình cũ
được giữ lại để đảm bảo khả năng tương thích.

Khi không thể tải mô hình học máy, hệ thống có thể
sử dụng bộ phân loại dựa trên tập luật làm phương án
dự phòng.

Chi tiết về phương pháp, dữ liệu và huấn luyện
được trình bày trong tài liệu:

- [Đặc tả AI/ML](AI_ML/AI_ML_MODULE_SPEC.md)
- [Tài liệu mô hình](models/README.md)

---

## 7. HƯỚNG DẪN CÀI ĐẶT

### 7.1 Yêu cầu hệ thống

Môi trường triển khai và kiểm thử chính:

- Hệ điều hành: Windows 10/11.
- Python: khuyến nghị phiên bản 3.11.
- Webcam tích hợp hoặc camera kết nối qua USB.
- RAM: khuyến nghị từ 8 GB.

Khả năng tương thích đầy đủ trên macOS, Linux
và các phiên bản Python khác chưa được xác nhận.

### 7.2 Tải mã nguồn

Mở PowerShell và thực hiện:

```powershell
git clone https://github.com/nmson8206/2627I_INT2041_2-Group-9.git
cd 2627I_INT2041_2-Group-9
```

Nếu repository ở chế độ riêng tư, người dùng cần
được cấp quyền truy cập trước khi tải mã nguồn.

### 7.3 Tạo môi trường ảo

```powershell
py -3.11 -m venv .venv
```

### 7.4 Cài đặt thư viện

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Các lệnh trên sử dụng trực tiếp Python trong môi trường
ảo, không yêu cầu kích hoạt môi trường bằng Activate.ps1.

### 7.5 Kiểm tra môi trường

```powershell
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip check
```

Kiểm tra khả năng tải các thư viện chính:

```powershell
.\.venv\Scripts\python.exe -c "import cv2, mediapipe, PySide6, sklearn, numpy, joblib; print('OK')"
```

Nếu xuất hiện lỗi, kiểm tra lại phiên bản Python
và quá trình cài đặt requirements.txt.

---

## 8. HƯỚNG DẪN VẬN HÀNH

### 8.1 Khởi động ứng dụng

Tại thư mục gốc của dự án, chạy:

```powershell
.\.venv\Scripts\python.exe main.py
```

### 8.2 Sử dụng ứng dụng

1. Khởi động PostureAI.
2. Kiểm tra và lựa chọn camera phù hợp.
3. Bắt đầu phiên theo dõi.
4. Ngồi thẳng trong quá trình hiệu chỉnh.
5. Tiếp tục học tập hoặc làm việc bình thường.
6. Điều chỉnh tư thế khi nhận được cảnh báo.
7. Có thể thu nhỏ cửa sổ để ứng dụng tiếp tục theo dõi.
8. Kết thúc phiên khi không còn nhu cầu sử dụng.
9. Xem lại thông tin thống kê và lịch sử.

### 8.3 Cấu hình mặc định

| Thông số | Giá trị mặc định |
|---|---|
| Camera | 0 |
| FPS xử lý mục tiêu | 15 FPS |
| FPS xem trước tối đa | 10 FPS |
| Thời gian BAD trước cảnh báo | 3 giây |
| Khoảng cách tối thiểu giữa các cảnh báo | 10 giây |
| Ngưỡng gián đoạn UNKNOWN | 1 giây |
| Nhắc nghỉ mắt | Bật, mỗi 20 phút hiện diện ước lượng |
| Tạm ngừng khi vắng mặt / tính lại sau khi rời chỗ | 3 giây / 60 giây |
| Thời gian nghỉ mắt | Ít nhất 20 giây, nhìn ra xa khoảng 6 mét |
| Đường dẫn mô hình | models/posture6.joblib |

Các thông số có thể được thay đổi thông qua cấu hình
hoặc giao diện tương ứng của ứng dụng.

FPS thực tế phụ thuộc vào cấu hình máy tính,
camera và thời gian xử lý của các module.

### 8.4 Xử lý sự cố

| Hiện tượng | Hướng xử lý |
|---|---|
| Không mở được camera | Kiểm tra quyền truy cập camera và ứng dụng khác đang sử dụng camera |
| Không nhận diện được tư thế | Điều chỉnh ánh sáng, vị trí camera và khoảng cách ngồi |
| Hiệu chỉnh không ổn định | Ngồi thẳng và bắt đầu lại phiên theo dõi |
| Thiếu thư viện | Cài đặt lại requirements.txt |
| Không tải được mô hình | Kiểm tra file models/posture6.joblib |
| Không thấy thông báo | Kiểm tra cấu hình cảnh báo và quyền thông báo của hệ điều hành |

---

## 9. KIỂM THỬ HỆ THỐNG

### 9.1 Kiểm thử tự động

Chạy bộ kiểm thử bằng Unittest:

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Hoặc sử dụng Pytest nếu đã được cài đặt:

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
.\.venv\Scripts\python.exe -m pytest tests -v
```

### 9.2 Phạm vi kiểm thử

- Kiểm thử cấu trúc dữ liệu và hợp đồng giữa các module.
- Kiểm thử tiền xử lý và pipeline Computer Vision.
- Kiểm thử các thành phần phân loại tư thế.
- Kiểm thử chính sách cảnh báo.
- Kiểm thử trạng thái GOOD, BAD và UNKNOWN.
- Kiểm thử thời gian chờ giữa các cảnh báo.
- Kiểm thử quản lý cấu hình.
- Kiểm thử lưu trữ và truy xuất lịch sử.
- Kiểm thử vòng đời luồng xử lý camera.
- Kiểm thử quá trình khởi tạo và giải phóng tài nguyên.
- Kiểm thử cơ chế tắt hình ảnh xem trước khi chạy nền.

Các trường hợp kiểm thử được lưu trong thư mục `tests/`.

Dự án sử dụng GitHub Actions để tự động hóa
kiểm thử Backend trên môi trường Windows.

Kiểm thử tự động không thay thế cho việc kiểm thử
tích hợp với webcam và giao diện thực tế.

---

## 10. ĐÁNH GIÁ HIỆU NĂNG

### 10.1 Môi trường thực nghiệm

| Thành phần | Thông số |
|---|---|
| Máy tính | Dell Precision 7550 |
| CPU | Intel Xeon W-10885M |
| Số nhân / luồng | 8 nhân / 16 luồng |
| RAM | Khoảng 16 GB |
| Hệ điều hành | Windows |
| FPS mục tiêu | 15 FPS |

### 10.2 Hiệu năng pipeline

Thực nghiệm pipeline Camera, Computer Vision và AI
trong khoảng 30 giây sau giai đoạn khởi động.

| Chỉ số | Kết quả |
|---|---:|
| Số khung hình xử lý | 447 |
| Số lần đọc camera thất bại | 0 |
| FPS thực tế | 14.89 |
| Thời gian xử lý CV trung bình | 23.856 ms |
| Thời gian xử lý AI trung bình | 0.813 ms |
| Độ trễ pipeline trung bình | 32.545 ms |
| Độ trễ pipeline P95 | 40.033 ms |
| Độ trễ pipeline lớn nhất | 62.954 ms |

Độ trễ pipeline được tính từ thời điểm bắt đầu đọc
khung hình đến khi nhận được kết quả đánh giá tư thế.

Kết quả trên chưa bao gồm toàn bộ độ trễ hiển thị
giao diện và thông báo của hệ điều hành.

### 10.3 Mức sử dụng tài nguyên

Thực nghiệm đo CPU và RAM của tiến trình ứng dụng
trong ba trạng thái, mỗi trạng thái lấy mẫu 60 giây.

| Trạng thái | CPU trung bình | RAM trung bình |
|---|---:|---:|
| Chờ, chưa theo dõi | 0.00% | 435.04 MiB |
| Theo dõi với giao diện hiển thị | 3.11% | 521.34 MiB |
| Theo dõi khi thu nhỏ cửa sổ | 2.96% | 518.55 MiB |

CPU được chuẩn hóa theo tổng số luồng xử lý logic.
RAM được đo theo bộ nhớ thường trú của tiến trình.

Khi thu nhỏ cửa sổ, mức sử dụng CPU trung bình giảm
0.15 điểm phần trăm và RAM giảm khoảng 2.79 MiB
so với trạng thái hiển thị giao diện.

Đây là kết quả quan sát trên một môi trường thực nghiệm,
không phải mức hiệu năng được đảm bảo trên mọi thiết bị.

### 10.4 Tái thực hiện benchmark

Cài đặt thư viện phục vụ đo hiệu năng:

```powershell
.\.venv\Scripts\python.exe -m pip install -r benchmarks/requirements.txt
```

Chạy benchmark pipeline:

```powershell
.\.venv\Scripts\python.exe benchmarks/benchmark_pipeline.py --duration 30 --warmup 5 --fps 15 --camera 0
```

Các công cụ và dữ liệu thực nghiệm được lưu tại:

```text
benchmarks/
├── benchmark_pipeline.py
├── benchmark_resources.py
├── debug_unknown.py
├── requirements.txt
└── results/
```

Kết quả benchmark hiệu năng không đồng nghĩa
với độ chính xác của mô hình phân loại tư thế.

---

## 11. ĐÓNG GÓI ỨNG DỤNG WINDOWS

### 11.1 Yêu cầu

- Windows 10/11.
- Python 3.11.
- Đã tải mã nguồn dự án.

### 11.2 Cài đặt và đóng gói

Thực hiện tại thư mục gốc:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

Nếu môi trường đã được cài đặt, chỉ cần chạy:

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

### 11.3 Khởi động bản đóng gói

```powershell
.\dist\PostureAI\PostureAI.exe
```

### 11.4 Phân phối ứng dụng

Nén toàn bộ thư mục:

```text
dist/PostureAI/
```

thành file ZIP và gửi cho người dùng.

Sau khi giải nén, người dùng mở `PostureAI.exe`
để sử dụng ứng dụng.

- Không yêu cầu cài đặt Python trên máy người dùng.
- Không xóa thư mục `_internal`.
- Không chỉ sao chép riêng file PostureAI.exe.

Cần kiểm tra bản đóng gói trên máy đích trước
khi bàn giao chính thức.

---

## 12. LƯU TRỮ VÀ QUYỀN RIÊNG TƯ

PostureAI thực hiện quá trình phân tích tư thế
trực tiếp trên thiết bị.

Trong quá trình sử dụng thông thường:

- Không yêu cầu gửi hình ảnh lên máy chủ.
- Không ghi lại video webcam để lưu lịch sử phiên.
- Không yêu cầu kết nối Internet để phân tích tư thế.
- Chỉ lưu các thông tin cấu hình và thống kê cần thiết.

Khi chạy từ mã nguồn, dữ liệu ứng dụng mặc định
được lưu trong thư mục `data/`.

Khi sử dụng bản đóng gói trên Windows, dữ liệu
được lưu tại:

```text
%LOCALAPPDATA%/PostureAI/data/
```

Việc thu thập dữ liệu phục vụ huấn luyện mô hình
là một quy trình riêng, không đồng nhất với quá trình
theo dõi tư thế thông thường.

---

## 13. HẠN CHẾ VÀ HƯỚNG PHÁT TRIỂN

### 13.1 Hạn chế

- Kết quả nhận diện phụ thuộc vào ánh sáng,
  góc đặt camera và mức độ nhìn thấy của cơ thể.
- Dữ liệu huấn luyện còn giới hạn về số lượng
  và sự đa dạng của người tham gia.
- Hệ thống chủ yếu đánh giá các đặc trưng vùng
  đầu, cổ, vai và thân trên.
- Chưa đánh giá đầy đủ tư thế của toàn bộ cơ thể.
- Kết quả có thể không ổn định khi người dùng
  thực hiện hiệu chỉnh với tư thế không phù hợp.
- Hệ thống có thể trả về UNKNOWN khi không đủ
  thông tin để đưa ra kết luận đáng tin cậy.
- Kết quả thực nghiệm hiệu năng còn giới hạn
  về số lần đo và cấu hình thiết bị.

PostureAI là công cụ hỗ trợ nhắc nhở tư thế,
không phải thiết bị y tế hoặc công cụ chẩn đoán bệnh.

### 13.2 Hướng phát triển

- Mở rộng dữ liệu huấn luyện với nhiều người dùng.
- Cải thiện khả năng hiệu chỉnh và phân loại tư thế.
- Tăng khả năng thích nghi với các góc đặt camera.
- Cải thiện trải nghiệm và mức độ phù hợp của cảnh báo.
- Tiếp tục tối ưu tài nguyên khi hoạt động lâu dài.
- Mở rộng đánh giá trên nhiều thiết bị.
- Hoàn thiện khả năng tương thích đa nền tảng.

---

## 14. PHÂN CÔNG THÀNH VIÊN

| Thành viên | Module phụ trách |
|---|---|
| Sơn | Computer Vision và Camera |
| Nhật Minh | AI/ML và mô hình phân loại |
| Thiên Quang | UI/UX và tương tác người dùng |
| Đức | Backend, Integration, kiểm thử và đóng gói |

Các thành viên phối hợp trong quá trình thu thập dữ liệu,
kiểm thử tích hợp, đánh giá hệ thống và hoàn thiện báo cáo.

Chi tiết phân công và đóng góp thực tế được trình bày
trong báo cáo bài tập lớn của nhóm.

---

## 15. TÀI LIỆU KỸ THUẬT

- [Đặc tả Backend](backend/BACKEND_MODULE_SPEC.md)
- [Đặc tả Computer Vision](computer_vision/CV_MODULE_SPEC.md)
- [Đặc tả AI/ML](AI_ML/AI_ML_MODULE_SPEC.md)
- [Hướng dẫn thu thập dữ liệu](HUONG_DAN_THU_DU_LIEU.md)
- [Tài liệu mô hình](models/README.md)
- [Hướng dẫn môi trường và phân công](reports/HUONG_DAN_MOI_TRUONG_VA_PHAN_CONG.md)
- [Tài liệu nguyên mẫu tích hợp V0](PIPELINE_V0_README.md)

---

**PostureAI — Nhóm 9 | INT2041 2 | UET – ĐHQGHN**
