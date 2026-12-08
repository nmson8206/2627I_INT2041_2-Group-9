# Kết quả nâng điểm đồ án (theo IMPROVEMENT_PLAN.md)

> Cập nhật ngày 2026-12-08, trên `main` tại `559a559`.
> Mốc so sánh là EVALUATION.md, bản chấm commit `a4bb8af` ngày 2026-11-30, được 6.8/10.
> Mọi số liệu dưới đây lấy từ file trong repo (`results/`, `reports/`, `benchmarks/results/`, README) hoặc từ lần chạy test ngày 2026-12-08. Chúng tôi không tự chấm lại điểm: cột "Điểm dự kiến" chỉ chép ước tính trong kế hoạch.

## 1. Từng mục trong kế hoạch

| # | Điểm yếu (trước) | Đã làm (sau) | Bằng chứng | Điểm dự kiến |
|---|---|---|---|---|
| 1 | `main.py` viết `close_ai` mà không gọi; dòng `Ks` thừa trong `backend/run_with_alert.py` gây NameError; app bỏ qua `AppSettings.model_path` | Đã gọi `close_ai()` và đóng tài nguyên lồng `try/finally`; xoá `Ks`; `main.py` đọc settings trước rồi nạp model theo `settings.model_path` (cài đặt cũ trỏ tới `posture_model.joblib` được chuyển sang `posture6.joblib`) | commit `4248064`; `tests/test_main.py` (6 test, đã có trong CI); `tests/test_setting.py` | +0.1 |
| 2 | Một khung UNKNOWN đặt lại bộ đếm cảnh báo | `AlertPolicy.mark_unknown()`: UNKNOWN dưới 1 s không làm mất bộ đếm (thời gian UNKNOWN không tính vào thời gian ngồi sai), UNKNOWN từ 1 s trở lên mới đặt lại; mất khung camera cũng tính là UNKNOWN | commit `4248064`; `tests/test_alert_policy.py` (13 test, có chuỗi nhãn tổng hợp); `tests/test_monitor_worker.py` | +0.1 |
| 3 | README sai so với code (nói train trên SPD-YOLO, cấu trúc thư mục sai, link placeholder, thiếu mục Hạn chế) | Viết lại README: dữ liệu tự thu là nguồn train chính, SPD-YOLO chỉ dùng ở giai đoạn khảo sát (mục 6.1), yêu cầu Python 3.11, có mục 13.1 Hạn chế, có hướng dẫn chạy benchmark; mở rộng `BACKEND_MODULE_SPEC.md` và `PIPELINE_V0_README.md` | commit `846b94d`, `aaac9a1`, `f779cbb` | +0.15 |
| 4 | Đánh giá không theo đúng quy trình app (mốc lấy từ mọi khung GOOD, không làm mượt, không UNKNOWN), chưa có độ lệch theo người | `tools/evaluate_app.py` phát lại CSV landmark qua đúng `Posture6Classifier` (hiệu chỉnh 15 khung, làm mượt 2 s, UNKNOWN), để riêng từng người, có kịch bản hiệu chỉnh khi đang ngồi sai, xuất mean ± std và ma trận nhầm lẫn | commit `95a3977`; `results/app_sim.txt`; theo quy trình app (calib_GOOD): F1 5 lớp 0.765 ± 0.110, GOOD/BAD acc 0.874 ± 0.076, UNKNOWN 3.8% | +0.25 |
| 5 | Chưa có FPS, độ trễ, CPU/RAM | `benchmarks/benchmark_pipeline.py` và `benchmark_resources.py` (psutil). Trên Dell Precision 7550: 14.89 FPS (mục tiêu 15), độ trễ pipeline trung bình 32.5 ms, p95 40.0 ms; CPU 3.1% khi theo dõi, RAM khoảng 520 MiB | commit `4248064`; `benchmarks/results/*.csv`; README mục 10 | +0.2 |
| 6 | Hiệu chỉnh khi đang ngồi sai làm hỏng cả phiên | Sau khi lập mốc, model kiểm tra: nếu P(GOOD) trung bình của các khung hiệu chỉnh dưới 0.4 thì bỏ mốc và hiệu chỉnh lại; đến lần thứ 3 thì nhận mốc để không kẹt ở bước hiệu chỉnh. Recall GOOD khi bắt đầu phiên lúc ngồi sai tăng (xem bảng dưới), còn khi bắt đầu đúng thì giữ nguyên | commit `4c001ec`; `results/app_sim.txt` (trước), `results/app_sim_after.txt` (sau), `results/calibration_check.txt` | +0.25 |
| 7 | Báo cáo PDF mới là đề cương, không có kết quả, không trích dẫn | `REPORT_UPDATES.md` liệt kê từng đoạn cần thêm vào báo cáo cuối kỳ, chỉ dùng số trong `results/` và `reports/` | commit `12cc46b`. **Chưa xong**: nhóm cần chép vào file báo cáo (.docx/.pdf) | +0.2 khi đã đưa vào báo cáo |
| 8 | Ngưỡng nằm rải rác nhiều file | Không làm, đúng như đề xuất bỏ trong kế hoạch (lợi ít, phải sửa nhiều file) | | 0 |

### Mục 6: trước và sau khi thêm bước kiểm tra mốc

Recall GOOD theo kịch bản hiệu chỉnh, trung bình ± độ lệch chuẩn theo 4 người:

| Bắt đầu phiên khi đang | Trước (`app_sim.txt`) | Sau (`app_sim_after.txt`) | F1 5 lớp trước → sau |
|---|---|---|---|
| Ngồi đúng (GOOD) | 0.812 ± 0.326 | 0.812 ± 0.326 | 0.765 → 0.765 |
| Cúi đầu ra trước | 0.496 ± 0.318 | 0.615 ± 0.281 | 0.526 → 0.673 |
| Nghiêng đầu | 0.709 ± 0.411 | 0.777 ± 0.332 | 0.720 → 0.740 |
| Lệch người | 0.537 ± 0.357 | 0.755 ± 0.323 | 0.672 → 0.727 |
| Ngả lưng ra sau | 0.262 ± 0.426 | 0.309 ± 0.406 | 0.482 → 0.552 |

Ngả lưng vẫn là trường hợp yếu: bước kiểm tra chỉ loại được 27% số lượt LEAN_BACK ở ngưỡng 0.4 (`results/calibration_check.txt`). Ngưỡng 0.4 được chọn trên chính dữ liệu này, không có tập hold-out.

## 2. Việc làm thêm ngoài kế hoạch

- Ẩn danh dữ liệu: các file và cột `person` mang tên thành viên được đổi sang mã `p02`, `p03`, `p04` (trước đó chỉ có `p01` dùng mã), đúng quy định trong `DATA_COLLECTION_GUIDE.md`. Đã kiểm tra rằng chỉ cột `person` thay đổi, không dòng dữ liệu nào khác bị sửa. Các báo cáo trong `reports/` và `results/` được đổi tên theo. Khi chạy lại `tools/evaluate_app.py` sau khi đổi tên, số liệu lệch tối đa 0.002 so với `results/app_sim_after.txt` (thứ tự đọc file thay đổi nên kết quả của solver lệch rất nhỏ).
- Dữ liệu webcam GOOD/BAD của mô hình hình học cũ (`data/webcam_landmarks/p01.csv`, 807 mẫu) được đưa vào repo để tái lập được `reports/geometric_posture_cv.txt`.
- Khi lưu phiên vào lịch sử thất bại, app hiện hộp thoại báo lỗi (commit `1a86ade`).
- Test: ngày 2026-12-08, chạy riêng từng file trong cả 24 file thì **211 test đều qua** (bản chấm có 196 test). Lỗi crash của `tests/test_ui_tracking.py` không còn.

- Phân tích giới hạn dữ liệu, chỉ dùng dữ liệu đã có (`tools/data_limits.py` → `results/data_limits.txt`):
  - Đường cong học: số người train là yếu tố quyết định. Từ 1 lên 3 người, F1 5 lớp tăng 0.655 → 0.765; 3 người với chỉ 10% số khung vẫn đạt 0.762.
  - Khoảng tin cậy 95% của F1 0.798 theo người là [0.671, 0.890].
  - Độ bền: không bị ảnh hưởng khi khoảng cách tới camera hoặc tỉ lệ khung thay đổi; nhạy khi camera xoay 5 độ (recall GOOD 0.505) và khi dịch ghế sau khi hiệu chỉnh. Train kèm dữ liệu tăng cường chỉ giúp được trường hợp dịch ghế (recall GOOD 0.289 → 0.540).
- Kiểm chứng ngoài trên MultiPosture, 13 người ngoài nhóm (`tools/external_multiposture.py` → `results/external_multiposture.txt`): model của app không chuyển được sang vì camera của dataset đặt chéo. Train lại cùng phương pháp thì F1 4 lớp tăng dần theo số người train (0.282 với 1 người, 0.539 với 12 người).

## 3. Tóm tắt theo tiêu chí chấm

| Tiêu chí | Điểm khi chấm | Mục đã cải thiện | Còn thiếu |
|---|---|---|---|
| 2. Phương pháp | 1.8/2.5 | 2, 6 | Chưa xử lý nhiều người trong khung hình, chưa thử góc camera khác |
| 3. Dữ liệu & thực nghiệm | 1.3/2.0 | 4, 5 | Vẫn chỉ có 4 người, đều là thành viên nhóm; chưa đo cảnh báo đúng/sai trên phiên thật |
| 4. Mã nguồn | 1.2/1.5 | 1, 3 | CI mới chạy 8 trên 24 file test |
| 5. Sản phẩm | 1.1/1.5 | 2, 5 | Chưa có video demo chạy thật; thống kê chỉ có GOOD/BAD/UNKNOWN, chưa tách theo loại tư thế |
| 6. Báo cáo | 0.4/1.0 | 3, 7 (một phần) | Báo cáo cuối kỳ chưa cập nhật theo `REPORT_UPDATES.md` |

Theo kế hoạch, làm xong mục 1 đến 7 thì ước tính đạt khoảng 7.9 đến 8.0. Trong đó khoảng 0.2 chỉ có khi báo cáo cuối kỳ được cập nhật. Người chấm là người quyết định điểm.

## 4. Việc còn lại

1. Chép nội dung `REPORT_UPDATES.md` vào báo cáo cuối kỳ, thêm tài liệu tham khảo (MediaPipe/BlazePose, nghiên cứu về forward head posture).
2. Chạy app thật bằng webcam trên vài phiên, quay video demo, ghi lại tỉ lệ UNKNOWN và số lần cảnh báo.
3. Thu thêm dữ liệu từ người ngoài nhóm (dù chỉ 1 đến 2 người) để trả lời câu hỏi về khả năng tổng quát.
4. Thống kê theo từng loại tư thế trong lịch sử phiên (backend).
5. Cho CI chạy toàn bộ test.
6. Xoá `computer_vision/camera.py` (script thử mở webcam, không được dùng).

## 5. Rủi ro khi bảo vệ

- **Tổng quát hoá**: F1 5 lớp theo người dao động từ 0.630 (p02) đến 0.921 (p03) (`results/app_sim.txt`). Dữ liệu tư thế là do chính các thành viên diễn theo kịch bản.
- **Ngả lưng khi hiệu chỉnh**: recall GOOD sau khi sửa vẫn chỉ 0.309. Cách xử lý trên UI là hướng dẫn người dùng ngồi thẳng trong bước hiệu chỉnh.
- **Số benchmark** đo trên một máy (Xeon W-10885M). Lần chạy `pipeline_20261201_231803.csv` có 93% khung UNKNOWN, vì vậy README chỉ dùng lần chạy thứ hai (`pipeline_20261201_233109.csv`); cần giải thích được lý do nếu bị hỏi.
- **Gù lưng**: SLOUCH được gộp vào FORWARD_HEAD vì webcam đặt trước mặt không nhìn thấy lưng. Phạm vi thực tế của app là đánh giá tư thế đầu và vai.
