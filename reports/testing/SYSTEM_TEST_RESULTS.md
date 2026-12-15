# Kết quả kiểm thử hệ thống thủ công – PostureAI

## 1. Phạm vi và phương pháp

- Thời điểm ghi nhận: 08/12/2026.
- Người thực hiện: Lại Tuấn Đức (Backend/Integration).
- Môi trường: Windows, webcam thực; kiểm tra bản chạy từ mã nguồn và bản đóng gói trên máy phát triển.
- Phương pháp: kiểm thử hộp đen bằng thao tác trực tiếp, kiểm tra chuyển trạng thái, tình huống bất thường và lỗi tài nguyên.
- Phiên bản: trước khi bổ sung tính năng nhắc nghỉ mắt ngày 12/12/2026. Không có mã commit chính xác của lần kiểm thử ban đầu trong bản ghi hiện có. Commit sửa lỗi lưu phiên: `1a86ade` (đã hợp nhất qua PR #23, `559a559`).

Tài liệu này tổng hợp lại kịch bản và kết quả đã ghi nhận trong quá trình kiểm thử, không phải log tự động hoặc biên bản quan sát nguyên gốc từng bước. Các dòng Pass thể hiện kết quả người kiểm thử đã báo; không hàm ý mọi chỉ số phụ đã được đo độc lập.

## 2. Danh sách ca kiểm thử

| Mã | Thao tác / điều kiện | Kết quả mong đợi | Kết quả lần đầu |
|---|---|---|---|
| SYS-01-01 | Mở ứng dụng | Giao diện khởi động bình thường, không crash | Pass |
| SYS-01-02 | Quan sát trạng thái ban đầu | Chưa tự theo dõi hoặc cảnh báo | Pass |
| SYS-01-03 | Đóng ứng dụng khi đang chờ | Thoát bình thường | Pass |
| SYS-01-04 | Mở lại ứng dụng | Khởi động bình thường | Pass |
| SYS-02-01 | Bắt đầu theo dõi với webcam khả dụng | Camera mở và hiển thị hình ảnh | Pass |
| SYS-02-02 | Di chuyển trước camera trong khoảng 30 giây | Hình ảnh cập nhật, không treo | Pass |
| SYS-02-03 | Rời khỏi khung hình khoảng 5 giây | Không tiếp tục hiển thị tư thế cũ như kết quả hiện tại; ứng dụng vẫn hoạt động | Pass |
| SYS-02-04 | Dừng phiên, vô hiệu webcam, bắt đầu lại | Báo lỗi camera, không crash | Pass |
| SYS-02-05 | Bật lại webcam, bắt đầu phiên mới | Camera hoạt động lại không cần khởi động lại ứng dụng | Pass |
| SYS-03-01 | Bắt đầu phiên, ngồi thẳng 5–10 giây | Hoàn thành hiệu chỉnh, chuyển sang nhận diện | Pass |
| SYS-03-02 | Ngồi thẳng khoảng 5 giây | Nhận diện GOOD | Pass |
| SYS-03-03 | Đưa đầu về phía màn hình khoảng 5 giây | Nhận diện FORWARD_HEAD | Pass |
| SYS-03-04 | Nghiêng đầu sang một bên khoảng 5 giây | Nhận diện HEAD_TILT | Pass |
| SYS-03-05 | Nghiêng thân sang một bên khoảng 5 giây | Nhận diện LEAN_SIDE | Pass |
| SYS-03-06 | Ngả ra sau trong khung hình khoảng 5 giây | Nhận diện LEAN_BACK | Pass |
| SYS-03-07 | Rời khung hình khoảng 5 giây rồi trở lại ngồi thẳng | UNKNOWN khi mất quan sát; phục hồi nhận diện khi trở lại | Pass |
| SYS-04-01 | BAD 1–2 giây rồi GOOD | Không phát cảnh báo khi chưa đủ ngưỡng 3 giây | Pass |
| SYS-04-02 | Duy trì BAD quá 3 giây | Phát cảnh báo | Pass |
| SYS-04-03 | Tiếp tục BAD trong 5 giây sau cảnh báo đầu | Không lặp cảnh báo trong cooldown 10 giây | Pass |
| SYS-04-04 | Tiếp tục BAD đến khi đủ 10 giây kể từ cảnh báo trước | Có thể phát cảnh báo tiếp theo | Pass |
| SYS-04-05 | BAD 2 giây, GOOD, rồi BAD 2 giây | Không cộng dồn hai khoảng BAD bị ngắt bởi GOOD | Pass |
| SYS-04-06 | BAD 2 giây, UNKNOWN ít nhất 2 giây, rồi BAD | Không cảnh báo trong UNKNOWN; bắt đầu lại bộ đếm BAD | Pass |
| SYS-05-01 | Bắt đầu phiên | Camera, nhận diện và bộ đếm hoạt động | Pass |
| SYS-05-02 | Theo dõi 15 giây, tạm dừng 10 giây | Dừng camera, không cộng thời gian tạm dừng hoặc phát cảnh báo | Pass |
| SYS-05-03 | Tiếp tục phiên đã tạm dừng | Camera và nhận diện phục hồi, giữ thống kê trước đó | Pass |
| SYS-05-04 | Kết thúc phiên đang theo dõi | Giải phóng camera, dừng thống kê và lưu phiên vào lịch sử | Pass |
| SYS-05-05 | Bắt đầu phiên mới | Bộ đếm phiên mới được đặt lại | Pass |
| SYS-06-01 | Bắt đầu rồi kết thúc ngay trước khi hiệu chỉnh xong | Không crash, không sinh thời lượng âm hoặc giá trị NaN | Pass |
| SYS-06-02 | Theo dõi 10 giây, tạm dừng 10 giây, tiếp tục; lặp 3 lần | Loại thời gian tạm dừng khỏi thống kê, giữ dữ liệu phiên | Pass |
| SYS-06-03 | Tạo các khoảng GOOD/BAD/UNKNOWN khoảng 10 giây mỗi loại rồi kết thúc | Tổng thời lượng các trạng thái nhất quán; tỷ lệ GOOD trong khoảng 0–100% | Pass |
| SYS-06-04 | Bấm kết thúc nhiều lần liên tiếp | Không crash hoặc tạo bản ghi trùng | Pass |
| SYS-06-05 | Tạo 3 phiên, đóng và mở lại ứng dụng | Lịch sử được giữ, không mất hoặc trùng phiên | Pass |
| SYS-07-01 | Đổi ngưỡng cảnh báo thành 5 giây, lưu và mở lại | Cấu hình được lưu và áp dụng | Pass |
| SYS-07-02 | Nhập giá trị âm, chữ hoặc bỏ trống ngưỡng | Không lưu giá trị không hợp lệ, không crash | Pass |
| SYS-07-03 | Trong phiên, đổi ngưỡng từ 5 xuống 2 giây rồi thử GOOD/BAD | Ngưỡng mới áp dụng không cần khởi động lại | Pass |
| SYS-07-04 | Sao lưu rồi làm hỏng JSON cấu hình, khởi động lại | Dùng cấu hình mặc định, ứng dụng không crash | Pass |
| SYS-08-01 | Thu nhỏ cửa sổ trong phiên, duy trì BAD đủ lâu | Nhận diện và cảnh báo vẫn hoạt động nền | Pass |
| SYS-08-02 | Thu nhỏ và khôi phục cửa sổ 10 lần trong phiên | Không treo, preview phục hồi, phiên không bị đặt lại | Pass |
| SYS-08-03 | Đóng ứng dụng khi camera đang hoạt động rồi mở lại | Thoát hoàn toàn và camera dùng lại được | Pass |
| SYS-09-01 | Chép toàn bộ thư mục dist/PostureAI ra Desktop, chạy EXE | Ứng dụng mở được ngoài thư mục mã nguồn | Pass |
| SYS-09-02 | Ngắt Internet, chạy EXE và thử theo dõi BAD | Camera, AI và cảnh báo hoạt động ngoại tuyến | Pass |
| SYS-09-03 | Đổi cài đặt, kết thúc phiên, đóng và mở lại EXE | Cấu hình và lịch sử được giữ | Pass |
| SYS-10-01 | Bắt đầu/kết thúc nhanh 10 lần | Không crash; camera tiếp tục dùng được ở phiên sau | Pass |
| SYS-10-02 | Vô hiệu webcam trong phiên, sau đó bật lại và theo dõi | Báo lỗi phù hợp, không treo; phục hồi camera | Pass |
| SYS-10-03 | Tạm đổi tên tệp mô hình, chạy ứng dụng rồi khôi phục tệp | Không crash, sử dụng bộ luật dự phòng | Pass |
| SYS-10-04 | Khóa SQLite bằng giao dịch ghi, kết thúc phiên | Không crash hoặc treo vô hạn; thông báo nếu không lưu được phiên | **Fail** |

## 3. Tổng hợp kết quả

| Nhóm kiểm thử | Số ca | Pass lần đầu | Fail lần đầu |
|---|---:|---:|---:|
| Khởi động và thoát | 4 | 4 | 0 |
| Camera | 5 | 5 | 0 |
| Nhận diện tư thế | 7 | 7 | 0 |
| Cảnh báo | 6 | 6 | 0 |
| Vòng đời phiên | 5 | 5 | 0 |
| Thống kê và lịch sử | 5 | 5 | 0 |
| Cấu hình | 4 | 4 | 0 |
| Chạy nền và đóng ứng dụng | 3 | 3 | 0 |
| Bản đóng gói | 3 | 3 | 0 |
| Tình huống bất thường | 4 | 3 | 1 |
| **Tổng** | **46** | **45** | **1** |

- Lần đầu: 45/46 Pass (97,83%), 1/46 Fail (2,17%).
- SYS-10-04: phiên không được lưu và không có thông báo lỗi trực tiếp. Sau khi sửa, ca này được kiểm thử lại và đạt. Chi tiết: [BUG-001 và retest](BUG_001_RETEST.md).
- Kết quả lũy kế: 46/46 ca đã có kết quả Pass (45 ca ban đầu + 1 ca retest), không phải kết quả chạy lại toàn bộ 46 ca trên cùng một phiên bản.

## 4. Quan sát và giới hạn

- SYS-07-02: giao diện cho phép nhập tạm giá trị không hợp lệ nhưng khi rời ô nhập, giá trị hợp lệ gần nhất được khôi phục.
- SYS-10-02: ứng dụng báo không có hình ảnh, yêu cầu kết nối webcam; camera hoạt động lại sau khi bật.
- SYS-10-03: bộ luật dự phòng hoạt động khi thiếu mô hình.
- Chưa có bản ghi chi tiết kèm theo thời lượng/tỷ lệ của từng phiên, số worker đồng thời hay log từng thao tác. Không suy ra các số liệu này từ kết quả Pass.
- Kiểm tra nhận diện bằng thao tác thủ công không thay thế đánh giá độ chính xác AI trên tập dữ liệu.
- Bản EXE được kiểm tra trên máy phát triển, không chứng minh chạy được trên máy sạch chưa cài Python.
- Không bao phủ các chức năng thêm sau ngày kiểm thử, bao gồm nhắc nghỉ mắt 20–20–20. Cần kiểm thử lại nếu muốn công bố kết quả cho phiên bản cuối.
