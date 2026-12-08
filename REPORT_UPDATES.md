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

F1 5 lớp theo người (calib_GOOD): p02 0.630, p01 0.703, p03 0.921, p04 0.807. Nên nêu rõ độ chênh này trong phần hạn chế.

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

### 3.4 Phân tích giới hạn dữ liệu (mới)

Nguồn: `results/data_limits.txt` (`python tools/data_limits.py`) và `results/external_multiposture.txt` (`python tools/external_multiposture.py --csv data.csv`). Mọi phép đo đều để riêng người test, chạy theo từng khung và chưa làm mượt, nên chỉ dùng để so sánh giữa các dòng.

**Thêm người quan trọng hơn thêm khung.** Train trên 1, 2 rồi 3 người, F1 5 lớp lần lượt là 0.655, 0.746, 0.765. Giữ 3 người nhưng chỉ dùng 10% số khung (756 khung) vẫn đạt 0.762. Trên MultiPosture (13 người ngoài nhóm, train lại cùng phương pháp), F1 4 lớp tăng từ 0.282 (1 người) lên 0.539 (12 người) và chưa bão hoà.

Đề xuất câu: "Độ chính xác bị giới hạn bởi số người hơn là số khung. Để mô hình dùng được cho người dùng mới, cần thu thêm từ nhiều người khác nhau, mỗi người chỉ cần vài phút."

**Khoảng tin cậy 95%** (bootstrap 2000 lần): F1 5 lớp 0.798, KTC theo người [0.671, 0.890], theo lượt [0.726, 0.859]. GOOD/BAD acc 0.914, KTC theo người [0.802, 0.965].

**Độ bền khi camera khác lúc thu** (F1 5 lớp | recall GOOD):

| Kịch bản | Mô hình hiện tại | Train kèm dữ liệu tăng cường |
|---|---|---|
| Như lúc thu | 0.798 \| 0.883 | 0.802 \| 0.900 |
| Xa hơn 20%, gần hơn 25%, khung 4:3 (cả phiên) | 0.797 đến 0.798 \| 0.883 | 0.802 đến 0.803 \| 0.900 |
| Camera xoay 5 độ | 0.675 \| 0.505 | 0.672 \| 0.489 |
| Dịch ghế sang ngang 5% sau khi hiệu chỉnh | 0.687 \| 0.289 | 0.757 \| 0.540 |
| Kéo ghế gần 10% sau khi hiệu chỉnh | 0.742 \| 0.660 | 0.752 \| 0.668 |

Đề xuất câu: "Nhờ hiệu chỉnh theo từng người và mọi đặc trưng đều chia cho độ rộng vai, mô hình không bị ảnh hưởng khi khoảng cách tới camera hoặc tỉ lệ khung thay đổi. Mô hình nhạy khi camera bị xoay, vì các góc nghiêng vai và mắt là góc tuyệt đối, và nhạy khi người dùng dịch chỗ ngồi sau khi đã hiệu chỉnh; khi đó nên hiệu chỉnh lại."

**Đã thử và không giữ: góc nghiêng tương đối so với lúc hiệu chỉnh** (thử ngày 2026-12-08, không có trong code). Ba góc nghiêng (vai, mắt, cổ) được đo so với góc lúc hiệu chỉnh thay vì so với phương ngang của ảnh. Kết quả đánh giá từng khung khá hơn: F1 0.798 → 0.807; khi camera xoay 5 độ, F1 0.675 → 0.809. Nhưng khi mô phỏng đúng quy trình app thì kém đi: F1 5 lớp kịch bản calib_GOOD 0.765 → 0.756; hiệu chỉnh trong lúc đang nghiêng đầu 0.740 → 0.435, đang lệch người 0.727 → 0.446. Lý do là bước kiểm tra mốc không còn nhận ra được mốc lập lúc đang nghiêng (tỉ lệ loại lượt HEAD_TILT giảm từ 0.846 xuống 0.154). Có thể nêu đây là một đánh đổi khi bảo vệ: chịu được camera xoay thì phải đổi lại bằng việc không phát hiện được mốc hiệu chỉnh sai.

**Kiểm chứng ngoài bằng MultiPosture.** Model của app gần như đoán mọi khung là HEAD_TILT (recall GOOD 0.000). Lý do là lệch miền dữ liệu: dataset dùng camera đặt chéo và tọa độ thế giới, nên lúc ngồi thẳng có góc nghiêng vai 9.5° (dữ liệu nhóm 1.9°) và tỉ lệ khoảng cách hai mắt / độ rộng vai 0.056 (dữ liệu nhóm 0.205). Phép thử này vì vậy không đo được độ chính xác trên người lạ. Nên nêu kết quả này như một hạn chế (model phụ thuộc vào cách đặt camera), không nêu như một con số độ chính xác.

## 4. Mục "Hạn chế" (thêm mới, gom từ `reports/*.txt` và `results/`)

- Độ chính xác tăng theo số người train (0.655 → 0.746 → 0.765 với 1 → 3 người) chứ không tăng theo số khung, nên 4 người là giới hạn chính (`results/data_limits.txt`).
- Camera bị xoay 5 độ làm recall GOOD giảm từ 0.883 xuống 0.505. Dịch ghế sang ngang sau khi hiệu chỉnh làm recall GOOD còn 0.289 (`results/data_limits.txt`).
- Model không chuyển được sang dữ liệu có góc camera khác (MultiPosture, camera đặt chéo) (`results/external_multiposture.txt`).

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
- D. Carneros Prado, L. Cabañero Gómez, J. Fontecha, R. Hervás, I. González Díaz, E. Johnson. "MultiPosture: A Dataset of body joints keypoints extracted using MediaPipe for multi-task sitting posture recognition with upper and lower body labels." Zenodo, 2024. doi:10.5281/zenodo.14230872 (CC BY 4.0). Nhóm nên trích kèm bài báo IEEE Access 2024 đi cùng dataset, sau khi kiểm tra tên bài.
- [Nhóm cần tự tìm và bổ sung] Một nghiên cứu ergonomic về góc craniovertebral (CVA) / forward head posture để làm cơ sở cho đặc trưng khoảng cách tai - vai. Mình không tự điền nguồn để tránh trích dẫn sai.
