# Kế hoạch nâng điểm đồ án (dựa trên EVALUATION.md)

> Lập ngày 2026-11-30, trên nhánh `improve/grading` (tạo từ `main` tại `a4bb8af`). Điểm hiện tại theo EVALUATION.md: **6.8/10**.
> Đây chỉ là kế hoạch, chưa có thay đổi code nào. Điểm "dự kiến tăng" là ước tính, không phải kết quả đo.

## Bảng kế hoạch (sắp theo điểm tăng / công sức)

| # | Điểm yếu | Tiêu chí | Điểm dự kiến tăng | Công sức | Cách làm | Cần duyệt? |
|---|---|---|---|---|---|---|
| 1 | `main.py:81` viết `close_ai` thay vì `close_ai()`; `Ks` thừa ở `backend/run_with_alert.py:90`; app bỏ qua `AppSettings.model_path` và hard-code `models/posture6.joblib` (`main.py:31-33`) | Mã nguồn | +0.1 | S | Sửa 3 chỗ, thêm test kiểm tra AI engine được đóng khi thoát | Không |
| 2 | Một khung UNKNOWN đặt lại bộ đếm cảnh báo (`backend/alert_policy.py:18-20`, `:42`) | Sản phẩm, Phương pháp | +0.1 | S | UNKNOWN ngắn (dưới khoảng 1 s) giữ nguyên bộ đếm, kéo dài hơn mới đặt lại; pytest với chuỗi nhãn tổng hợp có đáp án biết trước | Không |
| 3 | README sai so với code: nói train trên SPD-YOLO (`README.md:133-137`), cấu trúc `src/`, `docs/` không đúng (`:140-146`), link clone placeholder (`:48`), khối code không đóng (`:150-151`), thiếu mục Hạn chế | Báo cáo, Mã nguồn | +0.15 | S | Sửa README.md cho khớp code, thêm mục Hạn chế chỉ dùng số đã có trong `reports/` hoặc `results/` | Không |
| 4 | Đánh giá không mô phỏng đúng quy trình app (mốc từ mọi khung GOOD thật thay vì 15 khung theo luật V0, không làm mượt, không UNKNOWN); chưa có độ lệch theo người | Dữ liệu & thực nghiệm | +0.25 | M | Viết `tools/evaluate_app.py`: để riêng từng người (LOPO), phát lại CSV landmark qua đúng `Posture6Classifier` (hiệu chỉnh 15 khung theo luật V0, timeout, làm mượt 2 s, UNKNOWN); thêm kịch bản hiệu chỉnh khi đang ngồi sai; xuất accuracy, P/R/F1, mean ± std theo người, tỉ lệ UNKNOWN, confusion matrix PNG vào `results/` | Không |
| 5 | Chưa có FPS, độ trễ, CPU/RAM | Dữ liệu & thực nghiệm, Sản phẩm | +0.2 | M | Viết `tools/benchmark_offline.py` chạy trên 50 ảnh có người sẵn ở `data/landmark_gt/images` (không mở webcam): FPS, p50/p95 độ trễ cho MediaPipe + đặc trưng + phân loại, so sánh thu nhỏ 640 px với nguyên khung; ghi vào `results/` | **Có**: đo CPU/RAM cần cài `psutil`; không cài thì chỉ có FPS và độ trễ |
| 6 | Hiệu chỉnh khi đang ngồi sai làm hỏng cả phiên (recall GOOD còn 0.20 đến 0.47 theo EVALUATION.md); luật V0 chỉ bắt nghiêng (`AI_ML/model_service.py:141`) | Phương pháp | +0.25 | M-L | Sau khi lập mốc, dùng chính model kiểm tra: nếu P(GOOD) trung bình của các khung hiệu chỉnh thấp hơn ngưỡng thì bỏ mốc, nhắc "hãy ngồi thẳng" và hiệu chỉnh lại. Đo trước/sau bằng script mục 4; chỉ giữ thay đổi nếu số đo tốt hơn | Không |
| 7 | Báo cáo PDF mới là đề cương BTL1, không có kết quả, không có tài liệu tham khảo; hạn chế nằm rải rác trong `reports/*.txt` | Báo cáo & trình bày | +0.2 (chỉ khi nhóm đưa vào báo cáo) | M | Viết `REPORT_UPDATES.md`: liệt kê từng đoạn cần thêm hoặc sửa trong báo cáo kèm nội dung đề xuất, chỉ dùng số liệu có trong `results/` và `reports/`. Không sửa file .pdf/.docx | Không |
| 8 | Ngưỡng nằm rải rác ở nhiều file (`AI_ML/posture6_service.py:78-83`, `AI_ML/model_service.py:116`, `backend/app_controller.py:19-20`) | Mã nguồn | +0.05 | M | Gom vào một file cấu hình | Đề xuất **bỏ**: lợi ít, đụng nhiều file |

Bắt buộc sau cùng: `IMPROVEMENTS.md` (bảng Trước → Sau theo tiêu chí kèm bằng chứng, việc còn lại, rủi ro khi bảo vệ) và in `git log --oneline` của nhánh. Không merge, không push.

## Ước tính tổng

Nếu làm mục 1 đến 7: khoảng **6.8 → 7.9 đến 8.0**, trong đó khoảng 0.2 phụ thuộc việc nhóm thực sự cập nhật báo cáo. Đây là ước tính, người chấm quyết định.

## Cách kiểm chứng không regression

Repo không có video mẫu. Sẽ dùng: 196 test hiện có (`pytest` với `QT_QPA_PLATFORM=offscreen`), 50 ảnh trong `data/landmark_gt/images`, và phát lại CSV landmark trong `data/posture_landmarks_6/` qua pipeline thật. Không mở webcam, mỗi lệnh tối đa 120 giây.

## Không nằm trong kế hoạch (cần nhóm tự làm hoặc ngoài phạm vi)

- Thu thêm dữ liệu từ 8 đến 10 người ngoài nhóm, có phiên làm việc tự nhiên gán nhãn sau.
- Xử lý nhiều người trong khung hình, đánh giá góc camera khác.
- Viết báo cáo cuối kỳ (.pdf/.docx), quay video demo, đo trên máy thật bằng webcam (`tools/cv_benchmark.py`).

## Câu hỏi cần trả lời trước khi làm

1. Duyệt những mục nào? (đề xuất: 1 đến 7)
2. Có cho cài `psutil` để đo CPU/RAM không?
3. Có xoá `computer_vision/camera.py` (script thử mở webcam, không được dùng) không?
4. Có commit `EVALUATION.md` vào nhánh `improve/grading` để làm mốc so sánh không?
