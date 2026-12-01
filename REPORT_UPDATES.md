# Đề xuất cập nhật báo cáo: phần mô hình AI/ML

> Phạm vi: chỉ phần AI/ML (Minh). Không sửa trực tiếp file báo cáo (.pdf/.docx); nhóm tự chép các đoạn dưới đây vào báo cáo cuối kỳ.
> Mọi con số dưới đây lấy nguyên từ file trong `reports/` hoặc `results/`, có ghi nguồn. Chạy lại script tương ứng để sinh lại.
> Các phần khác của báo cáo (CV, backend, UI, kết luận chung) không nằm trong file này.

## 1. Sửa chỗ sai so với code

| Chỗ trong báo cáo/README | Hiện đang viết | Sửa thành |
|---|---|---|
| PDF trang 4, `README.md:133-137` | Huấn luyện trên SPD-YOLO | Mô hình trong app (`models/posture6.joblib`) train trên dữ liệu landmark webcam tự thu (`data/posture_landmarks_6/`, 10,095 khung, 4 người). SPD-YOLO chỉ dùng cho baseline HOG+SVM. |
| PDF phần kết luận | "học sâu" | Phân loại bằng Logistic Regression trên 11 đặc trưng hình học; phần học sâu duy nhất là MediaPipe Pose (đã train sẵn, dùng nguyên). |

## 2. Mục "Phương pháp" (thêm mới)

Đề xuất nội dung:

> **Đặc trưng.** Từ 33 điểm MediaPipe Pose, hệ thống dùng mũi, mắt, tai, miệng và hai vai để tính 11 đặc trưng (`AI_ML/posture_features.py`): 5 đặc trưng hình học (độ nghiêng vai, nghiêng mắt, góc lệch cổ, độ cao mắt so với vai, khoảng cách hai mắt so với độ rộng vai) và 6 đặc trưng so với mốc của người dùng (độ rộng vai tương đối, độ tụt vai, khoảng cách tai - vai, độ dịch ngang của vai, độ lệch mũi khỏi giữa vai, khoảng cách miệng - vai). Mọi khoảng cách được chia cho độ rộng vai để không phụ thuộc khoảng cách tới camera.
>
> **Hiệu chỉnh theo người dùng.** Đầu mỗi phiên, hệ thống lấy 15 khung (tối đa 4 giây) khi người dùng ngồi thẳng để lập mốc. Vì luật dự phòng dùng để lọc khung chỉ phát hiện nghiêng, mốc vừa lập được kiểm tra thêm bằng chính mô hình: nếu xác suất GOOD trung bình của các khung hiệu chỉnh dưới 0.4, hệ thống bỏ mốc, nhắc người dùng ngồi thẳng và hiệu chỉnh lại (tối đa 3 lần để không bị kẹt).
>
> **Phân loại và làm mượt.** Logistic Regression (chuẩn hoá StandardScaler, `class_weight="balanced"`) phân loại 5 lớp: GOOD, FORWARD_HEAD, HEAD_TILT, LEAN_SIDE, LEAN_BACK. Xác suất được lấy trung bình trong 2 giây; nếu bên thắng (GOOD so với tổng các tư thế xấu) có xác suất dưới 0.6 thì trả UNKNOWN thay vì đoán.
>
> **Gộp nhãn.** SHOULDER_LEAN gộp vào LEAN_SIDE, SLOUCH gộp vào FORWARD_HEAD vì webcam trước mặt chỉ thấy từ vai trở lên; trước khi gộp, SLOUCH có recall 0 khi để riêng từng người (`reports/posture6_cv.txt`).

## 3. Mục "Thực nghiệm" (thêm mới)

### 3.1 Đánh giá từng khung (đã có)

Nguồn: `reports/posture6_cv.txt` (sinh bởi `train_posture_model.py`). Kiểm định chéo để riêng từng người (LeaveOneGroupOut, 4 fold), 10,095 khung.

| Mô hình | F1 macro |
|---|---|
| Logistic Regression | 0.798 |
| SVM RBF | 0.699 |
| Random Forest | 0.665 |

Logistic Regression: accuracy 0.793, F1 macro 0.798; gộp GOOD/BAD: F1 macro 0.875 (GOOD: P 0.742, R 0.883; BAD: P 0.969, R 0.922). Chèn bảng per-class và ma trận nhầm lẫn từ `reports/posture6_cv.txt`.

### 3.2 Đánh giá mô phỏng đúng quy trình app (mới)

Nguồn: `results/app_sim.txt`, `results/app_sim.json` (sinh bởi `tools/evaluate_app.py`). Hình: `results/app_sim_cm_calib_GOOD.png`.

Đề xuất đoạn mô tả:

> Đánh giá 3.1 lấy mốc từ mọi khung GOOD có nhãn thật và chấm từng khung riêng lẻ, nên chưa phản ánh đúng app. Chúng tôi phát lại landmark đã thu qua đúng bộ phân loại của app (hiệu chỉnh bằng luật, làm mượt 2 giây, UNKNOWN), để riêng từng người. Trước mỗi phiên có 8 giây "hiệu chỉnh" lấy từ một lượt thu: khi người dùng ngồi thẳng (calib_GOOD) hoặc đang ngồi sai (calib_<tư thế>). Số liệu là trung bình ± độ lệch chuẩn theo 4 người.

Bảng (chép từ `results/app_sim.txt`, trước khi sửa hiệu chỉnh):

| Kịch bản | UNKNOWN | GOOD/BAD acc | recall GOOD | recall BAD | F1 5 lớp |
|---|---|---|---|---|---|
| Từng khung, mốc oracle | 0.000 ± 0.000 | 0.873 ± 0.077 | 0.890 ± 0.184 | 0.856 ± 0.133 | 0.766 ± 0.097 |
| calib_GOOD | 0.038 ± 0.009 | 0.874 ± 0.076 | 0.812 ± 0.326 | 0.871 ± 0.135 | 0.765 ± 0.110 |
| calib_FORWARD_HEAD | 0.096 ± 0.083 | 0.802 ± 0.131 | 0.496 ± 0.318 | 0.880 ± 0.124 | 0.526 ± 0.177 |
| calib_HEAD_TILT | 0.084 ± 0.049 | 0.863 ± 0.104 | 0.709 ± 0.411 | 0.895 ± 0.134 | 0.720 ± 0.148 |
| calib_LEAN_SIDE | 0.085 ± 0.063 | 0.833 ± 0.105 | 0.537 ± 0.357 | 0.905 ± 0.120 | 0.672 ± 0.113 |
| calib_LEAN_BACK | 0.070 ± 0.035 | 0.746 ± 0.117 | 0.262 ± 0.426 | 0.885 ± 0.084 | 0.482 ± 0.151 |

Ghi chú để người đọc không nhầm: F1 macro 0.766 ở đây là trung bình F1 của 4 người, còn 0.798 ở 3.1 tính gộp mọi khung; hai cách tính khác nhau nên không so trực tiếp. "GOOD/BAD acc" và "F1 5 lớp" chỉ tính trên khung app không trả UNKNOWN.

F1 5 lớp theo người (calib_GOOD): DUC 0.630, p01 0.703, quang 0.921, son 0.807. Nên nêu rõ độ chênh này trong phần hạn chế.

### 3.3 Cải tiến hiệu chỉnh và kết quả trước/sau (mới)

Nguồn chọn ngưỡng: `results/calibration_check.txt` (sinh bởi `tools/calibration_check.py`). Với ngưỡng 0.4: 94.1% lượt GOOD được nhận; bị loại 82.4% lượt FORWARD_HEAD, 84.6% HEAD_TILT, 67.9% LEAN_SIDE, 27.3% LEAN_BACK. Ngưỡng chọn trên chính 4 người này, không có tập hold-out, nên các tỉ lệ này lạc quan.

Nguồn trước/sau: `results/app_sim.txt` (trước) và `results/app_sim_after.txt` (sau), cùng script, cùng dữ liệu.

| Kịch bản | recall GOOD trước → sau | F1 5 lớp trước → sau |
|---|---|---|
| calib_GOOD | 0.812 → 0.812 | 0.765 → 0.765 |
| calib_FORWARD_HEAD | 0.496 → 0.615 | 0.526 → 0.673 |
| calib_HEAD_TILT | 0.709 → 0.777 | 0.720 → 0.740 |
| calib_LEAN_SIDE | 0.537 → 0.755 | 0.672 → 0.727 |
| calib_LEAN_BACK | 0.262 → 0.309 | 0.482 → 0.552 |

Đề xuất câu kết: "Kiểm tra mốc bằng mô hình không làm giảm kết quả khi người dùng hiệu chỉnh đúng, và giảm đáng kể thiệt hại khi hiệu chỉnh trong tư thế cúi đầu hoặc lệch người. Ngả ra sau gần như không phát hiện được lúc hiệu chỉnh, vì đặc trưng chính của nó (độ rộng vai) là đặc trưng tương đối so với mốc."

Lưu ý khi viết: cải thiện này giả định người dùng đổi sang tư thế của lượt thu sau 8 giây (trong mô phỏng, luồng sau đoạn hiệu chỉnh thường bắt đầu bằng lượt GOOD). Nếu người dùng ngồi sai suốt 3 lần hiệu chỉnh thì mốc vẫn được nhận như trước.

## 4. Mục "Hạn chế" (thêm mới, gom từ `reports/*.txt` và `results/`)

- Dữ liệu chỉ có 4 người, đều là thành viên nhóm, tư thế diễn theo kịch bản; F1 5 lớp theo người từ 0.630 đến 0.921 (`results/app_sim.txt`).
- Ngưỡng kiểm tra mốc (0.4) và mô hình được chọn trên cùng dữ liệu, không có tập hold-out riêng.
- Mô phỏng app dùng dữ liệu khoảng 4 khung/giây ở 1280x720, trong khi app chạy 15 khung/giây và thu nhỏ ảnh còn 640 px trước MediaPipe; chỉ mô phỏng phần sau MediaPipe.
- Không phân biệt được gù lưng với đưa đầu ra trước bằng webcam trước mặt (`reports/posture6_cv.txt`).
- LEAN_BACK khi hiệu chỉnh hầu như không bị phát hiện (`results/calibration_check.txt`).

## 5. Tài liệu tham khảo (thêm mới)

Các nguồn sau là có thật và liên quan trực tiếp tới code; nhóm nên kiểm tra lại định dạng trích dẫn theo yêu cầu môn học:

- V. Bazarevsky, I. Grishchenko, K. Raveendran, T. Zhu, F. Zhang, M. Grundmann. "BlazePose: On-device Real-time Body Pose tracking." arXiv:2006.10204, 2020. (mô hình bên trong MediaPipe Pose)
- C. Lugaresi et al. "MediaPipe: A Framework for Building Perception Pipelines." arXiv:1906.08172, 2019.
- F. Pedregosa et al. "Scikit-learn: Machine Learning in Python." Journal of Machine Learning Research 12, 2011. (Logistic Regression, SVM, Random Forest, LeaveOneGroupOut)
- [Nhóm cần tự tìm và bổ sung] Một nghiên cứu ergonomic về góc craniovertebral (CVA) / forward head posture để làm cơ sở cho đặc trưng khoảng cách tai - vai. Mình không tự điền nguồn để tránh trích dẫn sai.
