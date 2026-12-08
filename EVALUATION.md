# Đánh giá đồ án: Hệ thống nhắc nhở và đánh giá tư thế ngồi bằng AI (PostureAI, INT2041 2, Nhóm 9)

> Người chấm: giảng viên hội đồng (vai trò mô phỏng). Phiên bản được chấm: nhánh `minh`, commit `a4bb8af` (2026-11-30).
> Chỉ đọc repo; mọi lệnh chạy thử đều không mở webcam/GUI và giới hạn 60 giây.

## Tóm tắt

Đồ án là ứng dụng desktop PySide6 chạy MediaPipe Pose trên webcam, tính 11 đặc trưng hình học vùng đầu và vai so với mốc hiệu chỉnh của từng người, rồi phân loại GOOD và 4 tư thế xấu bằng Logistic Regression có làm mượt xác suất trong 2 giây. Kiến trúc module rõ ràng (CV, AI/ML, backend, UI giao tiếp qua `backend/contracts.py`), có 196 test chạy qua, có CI và có bản đóng gói .exe. Phần đánh giá thực nghiệm làm đúng hướng: kiểm định chéo để riêng từng người, có precision, recall, F1 và ma trận nhầm lẫn, số liệu báo cáo tái lập được chính xác (F1 macro 0.7984). Điểm yếu lớn nhất: dữ liệu chỉ có 4 người (chính là các thành viên nhóm), bước hiệu chỉnh lúc chạy app khác với lúc train và rất nhạy khi người dùng hiệu chỉnh trong tư thế sai, chưa đo FPS và chưa đánh giá cảnh báo, còn báo cáo PDF mới là đề cương BTL1, chưa có kết quả và trích dẫn.

**Tổng điểm: 6.8/10**

## Bảng điểm

| Tiêu chí | Điểm tối đa | Điểm | Nhận xét ngắn |
|---|---|---|---|
| 1. Bài toán & phạm vi | 1.0 | 0.7 | 5 lớp tư thế rõ ràng, có lý do gộp nhãn; tiêu chí "sai lệch" học từ dữ liệu, thiếu cơ sở ergonomic (CVA, góc cổ chuẩn) |
| 2. Phương pháp kỹ thuật | 2.5 | 1.8 | Đặc trưng chuẩn hoá theo vai và hiệu chỉnh theo người, làm mượt 2 s, xử lý mất keypoint tốt; hiệu chỉnh dựa trên luật V0 yếu, lệch train/app, chưa xử lý nhiều người và góc camera |
| 3. Dữ liệu & đánh giá thực nghiệm | 2.0 | 1.3 | LOPO theo người, đủ P/R/F1/CM và có baseline, tái lập được; chỉ 4 người, nhãn theo kịch bản, không có FPS/độ trễ, chưa đánh giá cảnh báo |
| 4. Chất lượng mã nguồn | 1.5 | 1.2 | Module hoá, có spec, 196 test qua, CI, requirements pin phiên bản; còn file rác, bug nhỏ, README sai so với code |
| 5. Sản phẩm & trải nghiệm | 1.5 | 1.1 | App end-to-end có khay hệ thống, thống kê phiên SQLite, cài đặt nhắc nhở, build .exe; chưa kiểm chứng chạy thật, không có âm thanh, chưa đo hiệu năng |
| 6. Báo cáo & trình bày | 1.0 | 0.4 | PDF chỉ là đề cương (7 trang), không có kết quả, không trích dẫn; README mâu thuẫn với code; hạn chế nằm rải rác trong `reports/*.txt` |
| 7. Điểm cộng | +0.5 | +0.3 | Cá nhân hoá mốc theo người dùng, xử lý cục bộ, đóng gói .exe |
| **Tổng** | **10** | **6.8** | 0.7 + 1.8 + 1.3 + 1.2 + 1.1 + 0.4 + 0.3 |

## Nhận xét chi tiết theo từng tiêu chí

### 1. Bài toán & phạm vi (0.7/1.0)

**Điểm mạnh**
- Định nghĩa rõ 5 lớp đầu ra và lời nhắc cho từng lớp: `AI_ML/posture6_service.py:1-5`, `AI_ML/posture6_service.py:66-75`.
- Mỗi đặc trưng có ý nghĩa vật lý được ghi chú (rộng vai giảm khi ngả sau, vai tụt khi gù, tai và vai gần nhau khi khom): `AI_ML/posture_features.py:25-37`, `AI_ML/feature_builder.py:184-190`.
- Việc gộp SLOUCH vào FORWARD_HEAD và SHOULDER_LEAN vào LEAN_SIDE có lý do và bằng chứng (trước khi gộp, SLOUCH có recall 0 khi để riêng từng người): `train_posture_model.py:50-54`, `reports/posture6_cv.txt:27-30`.
- Phạm vi được giới hạn trung thực: không phải chẩn đoán y tế (`reports/bao_cao1 (3).pdf`, trang 2), BAD trong luật V0 chỉ là nghiêng đầu/vai (`PIPELINE_V0_README.md:23-27`).

**Điểm yếu**
- Tiêu chí "sai" không có cơ sở ergonomic định lượng (ví dụ góc craniovertebral, ngưỡng góc cổ theo tài liệu); mô hình học ranh giới từ tư thế do chính nhóm diễn. Không có tài liệu tham khảo nào trong repo (grep "tài liệu tham khảo", "references", "BlazePose" trên mọi file .md không có kết quả).
- Ngưỡng luật dự phòng 12° (vai) và 15° (mắt) không có giải thích nguồn gốc: `AI_ML/model_service.py:116`.
- Gù lưng (SLOUCH) bị gộp nên app không phân biệt được gù lưng với đưa đầu ra trước; nhóm thừa nhận cần thấy lưng/hông: `reports/posture6_cv.txt:31`.

### 2. Phương pháp kỹ thuật (1.8/2.5)

**Điểm mạnh**
- Chọn MediaPipe Pose `model_complexity=1`, chế độ video (tracking) hợp lý cho CPU laptop: `computer_vision/pose_landmark_extractor.py:22-27`. Ảnh được thu nhỏ còn cạnh dài 640 px trước khi đưa vào pose: `computer_vision/frame_preprocessor.py:10`, `:92-113`.
- Đặc trưng bất biến tỉ lệ (chia cho độ rộng vai) và tương đối theo mốc GOOD của chính người dùng: `AI_ML/posture_features.py:66-118`. Đây là lựa chọn tốt cho bài toán webcam trước mặt.
- Hiệu chỉnh mỗi phiên, có timeout để không kẹt: `AI_ML/posture6_service.py:78-80`, `:181-195`; gọi lại khi bắt đầu và tiếp tục phiên: `backend/app_controller.py:170-175`, `:218`, `:262`.
- Làm mượt theo thời gian: trung bình xác suất 2 s, tối thiểu 3 mẫu, dưới ngưỡng tin cậy 0.6 thì trả UNKNOWN: `AI_ML/posture6_service.py:81-83`, `:198-217`. Quyết định GOOD/BAD bằng P(GOOD) so với tổng xác suất tư thế xấu (tránh chia phiếu giữa các lớp xấu gần nhau): `:206-209`.
- Xử lý mất keypoint có chủ đích: thiếu mắt/vai trả UNKNOWN; tai, mũi, miệng là tuỳ chọn và thay bằng giá trị mốc: `AI_ML/posture6_service.py:95-120`, `AI_ML/posture_features.py:106-117`; visibility < 0.5 bị loại: `computer_vision/pose_landmark_extractor.py:64-65`.
- Có so sánh 3 classifier (LR, SVM RBF, RF) với class_weight cân bằng: `train_posture_model.py:86-94`.

**Điểm yếu**
- **Hiệu chỉnh lúc chạy dựa vào luật V0, mà luật V0 chỉ phát hiện nghiêng** (`AI_ML/model_service.py:141`): người đang cúi đầu ra trước hoặc ngả sau vẫn được luật coi là GOOD và thành mốc (`AI_ML/posture6_service.py:185-186`). Kiểm thử của tôi (mục "Phạm vi kiểm chứng") cho thấy nếu 15 khung hiệu chỉnh rơi vào tư thế xấu, recall GOOD giảm từ 0.883 xuống 0.199 (LEAN_BACK), 0.471 (FORWARD_HEAD), 0.457 (LEAN_SIDE). Nghĩa là app sẽ báo sai liên tục suốt phiên.
- **Lệch giữa train và app**: lúc train, mốc lấy từ *tất cả* khung có nhãn GOOD thật của cùng file (`train_posture_model.py:75-82`); lúc chạy, mốc lấy từ 15 khung đầu tiên mà luật V0 cho là GOOD. Dữ liệu train thu ở 1280x720 đưa nguyên khung vào MediaPipe (`AI_ML/webcam_collector.py:208-209`, `:163-166`), còn app không đặt độ phân giải camera (`computer_vision/camera_manager.py:26`) và thu nhỏ còn 640 px trước pose. Chưa có đánh giá nào đo ảnh hưởng của hai khác biệt này.
- Không xử lý nhiều người: MediaPipe Pose bản legacy chỉ theo dõi một người, không có logic chọn người chính hay cảnh báo khi có người thứ hai (`computer_vision/pose_landmark_extractor.py:22-27`, `:88-107`).
- Góc camera: chỉ giả định webcam trước mặt; mô phỏng đổi khung hình chỉ làm cho mô hình 5 đặc trưng cũ (`reports/geometric_posture_cv.txt:15-19`), chưa làm cho mô hình posture6 đang dùng.
- Hông được khai báo trong contract nhưng không bao giờ được trích xuất (`backend/contracts.py:39-40` và `computer_vision/pose_landmark_extractor.py:100-107`), `back_angle` luôn None (`AI_ML/model_service.py:105`).
- Mô hình là Logistic Regression tuyến tính trên 11 đặc trưng; hợp lý về độ ổn định nhưng chưa tune siêu tham số.

### 3. Dữ liệu & đánh giá thực nghiệm (1.3/2.0)

**Điểm mạnh**
- Tự thu dữ liệu có công cụ riêng, ghi 33 điểm x/y/z/visibility, có phân biệt ánh sáng (ban ngày, đèn trần, tối): `AI_ML/webcam_collector.py:202-245`, tên file trong `data/posture_landmarks_6/`.
- Kiểm định chéo **để riêng từng người** (LeaveOneGroupOut theo `person`), tránh rò rỉ giữa các khung liên tiếp cùng người: `train_posture_model.py:177-191`.
- Báo cáo đủ accuracy, F1 macro, precision/recall/F1 từng lớp, gộp GOOD/BAD và ma trận nhầm lẫn: `reports/posture6_cv.txt:6-24`. Tôi chạy lại đúng pipeline và ra **F1 macro 0.7984, accuracy 0.7928**, khớp tuyệt đối với báo cáo; model trong `models/posture6.joblib` cho dự đoán trùng 100% với model tôi fit lại.
- Có baseline: luật V0 (F1 0.738), HOG+SVM trên SPD-YOLO, LR/SVM/RF hình học: `reports/geometric_posture_cv.txt:7-13`, `reports/baseline_hog_svm_eval.txt`. Có đo sai số điểm mốc so với click tay (50 ảnh) và độ rung theo ánh sáng: `reports/landmark_error.txt`, `reports/landmark_stability.txt`. Phát hiện và lọc ảnh trùng byte giữa train/val/test của SPD-YOLO: `AI_ML/baseline_model.py:124-139`.

**Điểm yếu**
- **Quy mô nhỏ và thiếu đa dạng**: 10,095 khung, 4 người (p02, p01, p03, p04, tức các thành viên nhóm), 10 file. Riêng p03 chiếm 4,818 khung (47.7%). Kết quả từng người dao động mạnh: F1 0.653 (p02), 0.707 (p01), 0.792 (p04), 0.910 (p03), theo lần chạy lại của tôi. Với 4 fold, con số trung bình 0.798 có phương sai lớn và chưa có khoảng tin cậy.
- **Nhãn theo kịch bản**: mỗi lượt thu người dùng bấm phím chọn tư thế rồi giữ tư thế trong `duration` giây, mọi khung trong lượt nhận cùng nhãn (`AI_ML/webcam_collector.py:230-237`). Tư thế "diễn" thường rõ hơn tư thế tự nhiên khi làm việc; không có tập test tự nhiên hay gán nhãn độc lập.
- Chọn mô hình tốt nhất theo chính điểm kiểm định chéo rồi báo cáo luôn điểm đó (`train_posture_model.py:190-195`): hơi lạc quan, không có tập hold-out riêng.
- Đánh giá từng khung, không mô phỏng đúng app (hiệu chỉnh bằng luật V0, làm mượt 2 s, UNKNOWN). Tôi mô phỏng làm mượt thì độ chính xác GOOD/BAD tăng từ 0.914 lên 0.929 với 4.4% khung UNKNOWN; nhóm nên đưa số này vào báo cáo.
- **Không có số liệu FPS, độ trễ, CPU/RAM**: `tools/cv_benchmark.py` có nhưng cần webcam và không có kết quả nào được lưu trong `reports/`. Đề cương hứa đánh giá "tỷ lệ cảnh báo đúng/sai và độ trễ phản hồi", "FPS, CPU/RAM", "khảo sát người dùng" (`reports/bao_cao1 (3).pdf`, trang 5) nhưng repo không có bằng chứng thực hiện các mục này.
- README nói dữ liệu huấn luyện là SPD-YOLO (`README.md:133-137`), nhưng model app đang dùng được train hoàn toàn trên dữ liệu webcam tự thu (`train_posture_model.py:156`, `models/README.md`). SPD-YOLO chỉ dùng cho baseline HOG+SVM, với 69 mẫu test và recall GOOD 0.50 (`reports/baseline_hog_svm_eval.txt:3-8`).

### 4. Chất lượng mã nguồn (1.2/1.5)

**Điểm mạnh**
- Tách module theo vai trò, có spec cho từng module: `computer_vision/CV_MODULE_SPEC.md`, `AI_ML/AI_ML_MODULE_SPEC.md`, `backend/BACKEND_MODULE_SPEC.md`; dataclass contract có kiểm tra hợp lệ: `backend/contracts.py:52-67`, `:83-133`.
- Test: **196 test qua, 76 subtest qua, 19.5 s** (`pytest` với `QT_QPA_PLATFORM=offscreen`), test UI và controller dùng mock để không mở camera (`tests/test_ui_tracking.py:23-26`). Có CI GitHub Actions: `.github/workflows/backend-tests.yml` (chỉ chạy 7 file test backend).
- Xử lý lỗi cẩn thận ở tầng chạy thật: lưu settings nguyên tử bằng file tạm + `os.replace` (`backend/settings.py:81-105`), worker báo lỗi khi mất camera 10 khung liên tiếp (`backend/monitor_worker.py:153-160`), model tải lỗi thì chuyển sang luật dự phòng (`AI_ML/posture6_service.py:154-158`).
- `requirements.txt` pin chính xác phiên bản; model đã train được commit và có script train lại, nên tái lập được.

**Điểm yếu**
- File rác và lỗi: `backend/run_with_alert.py:90` có chữ `Ks` thừa (ruff F821, NameError khi chạy file); `computer_vision/camera.py` là script thử Canny mở webcam, không dùng ở đâu; `main.py:81` viết `close_ai` thay vì `close_ai()` nên không bao giờ đóng AI engine (ruff B018).
- Cấu hình chưa thống nhất: `AppSettings.model_path` mặc định `models/posture_model.joblib` (`backend/contracts.py:88`) nhưng app bỏ qua và hard-code `models/posture6.joblib` (`main.py:31-33`). Ngưỡng mô hình (`MIN_CONFIDENCE`, `WINDOW_SECONDS`, hiệu chỉnh) là hằng số trong `AI_ML/posture6_service.py:78-83`, ngưỡng luật nằm ở `AI_ML/model_service.py:116`, thời gian cảnh báo mặc định ở `backend/app_controller.py:19-20`: gom theo module nhưng không có một file cấu hình chung.
- README sai lệch so với repo: cấu trúc thư mục `src/`, `docs/` không tồn tại (`README.md:140-146`), link clone placeholder `your-username` (`README.md:48`), khối code ở mục "Chạy demo" không đóng nên phần sau render sai (`README.md:150-151`), hướng dẫn dùng `.venv` trong khi môi trường thực tế trên máy là `venv`.
- Ruff với cấu hình của dự án báo 262 lỗi (chủ yếu style); với bộ luật lõi (F, E9, B018) còn 6 lỗi, liệt kê ở trên.
- Code legacy còn nhiều (HOG/SPD-YOLO, `model_service.TrainedPostureClassifier`, `run_pipeline_v0.py`, `posture_pipeline.py`) làm repo khó đọc với người mới; `model_service.py:151` khởi tạo service ở mức module.

### 5. Sản phẩm & trải nghiệm (1.1/1.5)

**Điểm mạnh**
- Luồng end-to-end rõ: camera → CVPipeline → Posture6Classifier → AlertPolicy → UI/tray (`backend/monitor_worker.py:184-202`, `main.py:30-73`).
- Cảnh báo có ngữ cảnh: chỉ báo khi sai liên tục quá `warning_after_seconds` và có cooldown (`backend/alert_policy.py:15-38`), lời nhắc cụ thể theo tư thế (`backend/monitor_worker.py:195-202`), thông báo ở khay hệ thống (`main.py:64-71`) và trên cửa sổ (`ui/main_window.py:362-365`). Người dùng chỉnh được thời gian nhắc và cooldown (`backend/app_controller.py:62-63`).
- Thống kê phiên (thời gian GOOD/BAD/UNKNOWN, số lần nhắc) và lịch sử lưu SQLite: `backend/session_tracker.py:19-45`, `backend/session_repository.py`, `ui/analytics_page.py`. Có tạm dừng/tiếp tục, đổi camera, giao diện sáng/tối, cỡ chữ.
- Giới hạn tài nguyên: xử lý theo `target_fps` 15, preview tối đa 10 fps, tắt preview khi thu nhỏ cửa sổ: `backend/monitor_worker.py:17`, `:49-50`, `ui/main_window.py:443-449`. Có `build.ps1` + `PostureAI.spec` đóng gói .exe kèm model.

**Điểm yếu**
- Chưa kiểm chứng được khi chạy (ràng buộc không mở webcam/GUI). Không có video demo hay ảnh chụp màn hình trong repo.
- UNKNOWN đặt lại bộ đếm thời gian sai (`backend/alert_policy.py:18-20`, `:42`), mà UNKNOWN xuất hiện khi độ tin cậy < 0.6 hoặc mất mắt/vai. Một khung UNKNOWN giữa chuỗi BAD sẽ làm cảnh báo bị trễ hoặc không bao giờ bật trong vùng ranh giới [chưa xác minh khi chạy thật].
- Không có cảnh báo âm thanh; "smart FPS throttle" trong README (`README.md:27`) thực tế chỉ là tốc độ cố định 15 fps và tắt preview khi thu nhỏ, AI vẫn chạy đủ tốc độ.
- Đóng cửa sổ chính là thoát app (`ui/main_window.py:451-464`), nên "chạy nền trong khay" chỉ đúng khi thu nhỏ. Không đo hiệu năng thời gian thực (xem tiêu chí 3).
- Tỉ lệ "phù hợp" chia cho tổng thời gian gồm cả UNKNOWN (`ui/analytics_page.py:39-43`), nên khi hiệu chỉnh hay mất người, tỉ lệ bị kéo xuống mà không giải thích cho người dùng.

### 6. Báo cáo & trình bày (0.4/1.0)

**Điểm mạnh**
- Các file `reports/*.txt` viết rõ ràng, có phần nhận xét và hạn chế (ví dụ `reports/landmark_error.txt:18-27`, `reports/posture6_cv.txt:26-32`).
- Tài liệu module và hướng dẫn thu dữ liệu chi tiết: `DATA_COLLECTION_GUIDE.md`, các file `*_MODULE_SPEC.md`.

**Điểm yếu**
- Báo cáo PDF duy nhất (`reports/bao_cao1 (3).pdf`, 7 trang, tháng 10/2026) là **đề cương BTL1**: chỉ có bài toán, kế hoạch, phân công; không có phương pháp đã làm, không có số liệu, không có phần tài liệu tham khảo.
- Báo cáo và README không nhất quán với code: PDF và README nói dùng SPD-YOLO để huấn luyện (`README.md:133-137`; PDF trang 4), nhưng model app dùng train trên dữ liệu tự thu. PDF liệt kê Tkinter/PySide, "học sâu" ở phần kết luận, trong khi sản phẩm dùng Logistic Regression.
- Hạn chế và hướng phát triển không có trong README hay báo cáo chính, chỉ nằm rải rác trong các file `.txt`. Phần nhận xét ở `reports/posture6_cv.txt:26-32` được viết tay và sẽ mất khi chạy lại `train_posture_model.py` (hàm `write_report` ở `train_posture_model.py:126-151` không sinh phần này).

### 7. Điểm cộng (+0.3/0.5)
- Cá nhân hoá mốc tư thế theo từng người và từng phiên (`AI_ML/posture_features.py:86-103`, `AI_ML/posture6_service.py:181-195`): đúng hướng "cá nhân hoá ngưỡng theo người dùng".
- Xử lý hoàn toàn cục bộ, không lưu video; đóng gói thành .exe chạy không cần Python (`README.md:154-185`, `PostureAI.spec`).
- Không cộng tối đa vì hiệu chỉnh còn rủi ro lớn (tiêu chí 2) và chưa có mobile/web.

## Lỗi / rủi ro kỹ thuật nghiêm trọng

1. **Hiệu chỉnh trong tư thế sai làm hỏng cả phiên.** Luật dùng để lọc khung hiệu chỉnh không nhận ra đầu đưa ra trước hay ngả sau (`AI_ML/model_service.py:141`). Mô phỏng trên dữ liệu thật: mốc lấy từ 15 khung LEAN_BACK làm recall GOOD còn 0.199, từ FORWARD_HEAD còn 0.471. App tự hiệu chỉnh lại mỗi lần tiếp tục phiên (`backend/app_controller.py:262`), lúc người dùng có thể vẫn đang ngồi sai.
2. **Đánh giá không phản ánh điều kiện chạy thật**: mốc lúc train là mọi khung GOOD có nhãn thật (`train_posture_model.py:75-82`); lúc chạy là 15 khung đầu theo luật. Độ phân giải đầu vào MediaPipe cũng khác (1280x720 khi thu so với tối đa 640 px trong app). Con số F1 0.798 vì vậy là cận trên.
3. **UNKNOWN đặt lại bộ đếm cảnh báo** (`backend/alert_policy.py:18-20`): có thể làm cảnh báo không bao giờ bật khi mô hình dao động quanh ngưỡng tin cậy [chưa xác minh khi chạy thật].
4. **Tổng quát hoá ra người mới chưa được chứng minh**: 4 người đều là thành viên nhóm, một người chiếm 47.7% dữ liệu, F1 từng người từ 0.65 đến 0.91.
5. Lỗi nhỏ nhưng dễ bị hỏi: `main.py:81` không gọi `close()`; `backend/run_with_alert.py:90` có `Ks` thừa gây NameError.

## Câu hỏi phản biện cho buổi bảo vệ

1. Bước hiệu chỉnh chọn khung "GOOD" bằng luật V0, mà luật này chỉ xét độ nghiêng vai/mắt. Nếu người dùng bắt đầu phiên khi đang cúi về trước hoặc ngả lưng ra sau thì chuyện gì xảy ra? Nhóm đã đo trường hợp này chưa? (Tôi đo được recall GOOD giảm xuống 0.20 đến 0.47.)
2. F1 0.798 được tính với mốc lấy từ mọi khung có nhãn GOOD thật trong file, còn app chỉ dùng 15 khung đầu. Vì sao không đánh giá đúng theo quy trình của app, và con số thật khi chạy app là bao nhiêu?
3. Dữ liệu có 4 người, đều là thành viên nhóm, tư thế do chính mình diễn theo kịch bản. Với F1 của p02 chỉ 0.65, nhóm dựa vào đâu để nói mô hình dùng được cho người ngoài nhóm? Đã thử với ai ngoài 4 người chưa?
4. Ứng dụng chạy ở bao nhiêu FPS, độ trễ từ lúc ngồi sai đến lúc có thông báo là bao lâu, và chiếm bao nhiêu % CPU trên máy thử? Đề cương hứa đo những số này, sao trong `reports/` chưa có?
5. Khi có hai người trong khung hình (đồng nghiệp đi ngang, người ngồi cạnh), MediaPipe bám người nào và mốc hiệu chỉnh có bị lẫn không?
6. Gộp SLOUCH vào FORWARD_HEAD là thừa nhận webcam trước mặt không phân biệt được gù lưng. Vậy app có còn đúng với tên "đánh giá tư thế ngồi" không, hay nên giới hạn phạm vi là "tư thế đầu và vai"? Đặc trưng `ear_shoulder_height` có tương quan gì với góc craniovertebral trong tài liệu ergonomic?
7. Một khung UNKNOWN giữa chuỗi BAD đặt lại bộ đếm cảnh báo. Tỉ lệ UNKNOWN thực tế khi chạy là bao nhiêu và nhóm có thấy trường hợp ngồi sai lâu mà không được nhắc không?
8. README và báo cáo nói huấn luyện trên SPD-YOLO, nhưng model trong app train trên dữ liệu tự thu. Vì sao bỏ SPD-YOLO, và vai trò thật của nó trong sản phẩm cuối là gì?

## Đề xuất cải thiện ưu tiên

1. **Sửa và đánh giá lại bước hiệu chỉnh**: hướng dẫn rõ trên UI và yêu cầu xác nhận "đã ngồi thẳng", kiểm tra mốc mới có hợp lý so với mô hình đã học (ví dụ P(GOOD) của khung hiệu chỉnh khi dùng mốc trung bình toàn bộ dữ liệu), cho phép hiệu chỉnh lại thủ công và không tự hiệu chỉnh lại khi resume nếu không cần. Thêm vào `train_posture_model.py` một chế độ đánh giá mô phỏng đúng quy trình app (mốc từ 15 khung theo luật, làm mượt 2 s, UNKNOWN).
2. **Mở rộng dữ liệu và tập test độc lập**: thêm ít nhất 8 đến 10 người ngoài nhóm, có phiên làm việc tự nhiên được gán nhãn sau (không diễn), báo cáo trung bình và độ lệch chuẩn theo người.
3. **Đo hiệu năng và hiệu quả cảnh báo**: chạy `tools/cv_benchmark.py`, ghi FPS, p95 độ trễ, CPU/RAM vào `reports/`; đo độ trễ cảnh báo và tỉ lệ cảnh báo đúng/sai trên vài phiên có ghi nhãn, đúng như kế hoạch trong đề cương.
4. **Viết báo cáo cuối kỳ khớp với code**: phương pháp thật (đặc trưng, hiệu chỉnh, LR, làm mượt), toàn bộ số liệu, hạn chế, hướng phát triển và tài liệu tham khảo (MediaPipe/BlazePose, các nghiên cứu về forward head posture). Sửa README (dataset, cấu trúc thư mục, khối code chưa đóng).
5. **Dọn code và sửa lỗi nhỏ**: xoá `computer_vision/camera.py` và `Ks` trong `backend/run_with_alert.py`, sửa `main.py:81`, cho UNKNOWN ngắn không đặt lại bộ đếm cảnh báo, dùng `AppSettings.model_path` thay vì hard-code, gom các ngưỡng vào một chỗ cấu hình.

## Phạm vi kiểm chứng

**Đã chạy được** (dùng `venv/Scripts/python.exe`, Python 3.12.10, mediapipe 0.10.21, scikit-learn 1.9.1, PySide6 6.12.0; mọi lệnh dưới 60 s, script tạm đặt ngoài repo):
- `pytest tests` với `QT_QPA_PLATFORM=offscreen`, không ghi cache: **196 passed, 76 subtests passed, 2 warnings, 19.53 s**.
- Tái lập kiểm định chéo theo người bằng chính `train_posture_model.build_features` và `candidates()` (không gọi `main()` nên không ghi đè model/báo cáo): LR F1 macro **0.7984**, acc **0.7928**, khớp `reports/posture6_cv.txt:4-6`. Model commit trong `models/posture6.joblib` dự đoán trùng 100% với model fit lại.
- F1 theo từng người khi để riêng: p02 0.653, p01 0.707, p03 0.910, p04 0.792.
- Mô phỏng hiệu chỉnh (train như repo, đổi cách lấy mốc ở người test):
  - Mốc từ mọi khung GOOD của file (như lúc train): recall GOOD 0.883, recall BAD 0.920.
  - Mốc từ 15 khung GOOD đầu tiên: recall GOOD 0.814, recall BAD 0.919.
  - Mốc từ 15 khung tư thế xấu đầu tiên: recall GOOD 0.471 (FORWARD_HEAD), 0.457 (LEAN_SIDE), 0.654 (HEAD_TILT), 0.199 (LEAN_BACK).
  - Lưu ý: đây là mô phỏng gần đúng; app thật lọc khung hiệu chỉnh bằng luật V0, nên với HEAD_TILT/LEAN_SIDE một phần khung có thể bị loại.
- Mô phỏng làm mượt như app (cửa sổ 2 s, tối thiểu 3 mẫu, ngưỡng 0.6): 4.4% khung UNKNOWN, độ chính xác GOOD/BAD trên khung đã quyết định 0.929 (so với 0.914 khi không làm mượt).
- Độ trễ `predict_proba` của model đã đóng gói: khoảng 0.36 ms/khung (chỉ phần phân loại, chưa gồm MediaPipe).
- Trích văn bản báo cáo PDF bằng QtPdf (offscreen) để đọc nội dung; `ruff check --no-cache` (chỉ đọc, không `--fix`).

**Chưa chạy được và lý do**:
- Ứng dụng GUI `main.py`, `tools/cv_benchmark.py`, `AI_ML/webcam_collector.py`, `run_pipeline_v0.py`: đều cần webcam hoặc mở cửa sổ, bị cấm theo ràng buộc. Vì vậy FPS, độ trễ MediaPipe, CPU/RAM, hành vi cảnh báo và khay hệ thống chỉ được chấm qua đọc code, **chưa kiểm chứng được khi chạy**.
- Build .exe (`build.ps1`): cần PyInstaller (không có trong `requirements.txt`) và tạo file trong repo, không chạy.
- Không có ảnh/video mẫu có người trong repo để chạy MediaPipe offline, nên không đo được độ chính xác end-to-end từ ảnh.
- Các báo cáo cũ (`baseline_hog_svm_eval`, `geometric_posture_*`) cần dữ liệu SPD-YOLO và dữ liệu webcam cũ không có trong repo, nên chỉ đọc, không tái lập.

**Trạng thái repo sau khi chấm**: `git status --short` chỉ thêm `EVALUATION.md`; file `data/webcam_landmarks/minh.csv` là thay đổi chưa track có từ trước, không bị đụng tới.
