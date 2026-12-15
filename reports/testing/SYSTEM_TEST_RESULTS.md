# Kết quả kiểm thử hệ thống thủ công – PostureAI

## 1. Phạm vi và phương pháp

- Thời điểm kiểm thử: 08/12/2026 và 15/12/2026.
- Người thực hiện: Lại Tuấn Đức (Backend/Integration).
- Môi trường: Windows, webcam thực; kiểm tra bản chạy từ mã nguồn và bản đóng gói trên máy phát triển.
- Phương pháp: kiểm thử hộp đen bằng thao tác trực tiếp, kiểm tra chuyển trạng thái, tình huống bất thường và lỗi tài nguyên.
- Phạm vi: toàn bộ các nhóm chức năng được liệt kê trong danh sách ca kiểm thử.
- Phiên bản: kiểm thử ban đầu ngày 08/12/2026 và kiểm thử mở rộng ngày 15/12/2026. Không có mã commit chính xác của hai đợt kiểm thử trong bản ghi hiện có.
- Commit sửa lỗi lưu phiên: `1a86ade` (đã hợp nhất qua PR #23, `559a559`).

Tài liệu tổng hợp các kịch bản và kết quả đã ghi nhận trong quá trình kiểm thử thủ công, không phải log tự động hoặc biên bản quan sát nguyên gốc từng bước. Các dòng Pass thể hiện kết quả người kiểm thử đã báo, không hàm ý mọi chỉ số phụ đã được đo độc lập.

## 2. Danh sách ca kiểm thử

### 2.1. Khởi động và thoát ứng dụng

| Mã | Thao tác / điều kiện | Kết quả mong đợi | Kết quả lần đầu |
|---|---|---|---|
| SYS-01-01 | Mở ứng dụng | Giao diện khởi động bình thường, không crash | Pass |
| SYS-01-02 | Quan sát trạng thái ban đầu | Chưa tự theo dõi hoặc cảnh báo | Pass |
| SYS-01-03 | Đóng ứng dụng khi đang chờ | Thoát bình thường | Pass |
| SYS-01-04 | Mở lại ứng dụng | Khởi động bình thường | Pass |

### 2.2. Camera

| Mã | Thao tác / điều kiện | Kết quả mong đợi | Kết quả lần đầu |
|---|---|---|---|
| SYS-02-01 | Bắt đầu theo dõi với webcam khả dụng | Camera mở và hiển thị hình ảnh | Pass |
| SYS-02-02 | Di chuyển trước camera trong khoảng 30 giây | Hình ảnh cập nhật, không treo | Pass |
| SYS-02-03 | Rời khỏi khung hình khoảng 5 giây | Không tiếp tục hiển thị tư thế cũ như kết quả hiện tại; ứng dụng vẫn hoạt động | Pass |
| SYS-02-04 | Dừng phiên, vô hiệu webcam, bắt đầu lại | Báo lỗi camera, không crash | Pass |
| SYS-02-05 | Bật lại webcam, bắt đầu phiên mới | Camera hoạt động lại không cần khởi động lại ứng dụng | Pass |

### 2.3. Nhận diện tư thế

| Mã | Thao tác / điều kiện | Kết quả mong đợi | Kết quả lần đầu |
|---|---|---|---|
| SYS-03-01 | Bắt đầu phiên, ngồi thẳng 5–10 giây | Hoàn thành hiệu chỉnh, chuyển sang nhận diện | Pass |
| SYS-03-02 | Ngồi thẳng khoảng 5 giây | Nhận diện GOOD | Pass |
| SYS-03-03 | Đưa đầu về phía màn hình khoảng 5 giây | Nhận diện FORWARD_HEAD | Pass |
| SYS-03-04 | Nghiêng đầu sang một bên khoảng 5 giây | Nhận diện HEAD_TILT | Pass |
| SYS-03-05 | Nghiêng thân sang một bên khoảng 5 giây | Nhận diện LEAN_SIDE | Pass |
| SYS-03-06 | Ngả ra sau trong khung hình khoảng 5 giây | Nhận diện LEAN_BACK | Pass |
| SYS-03-07 | Rời khung hình khoảng 5 giây rồi trở lại ngồi thẳng | UNKNOWN khi mất quan sát; phục hồi nhận diện khi trở lại | Pass |

### 2.4. Cảnh báo tư thế

| Mã | Thao tác / điều kiện | Kết quả mong đợi | Kết quả lần đầu |
|---|---|---|---|
| SYS-04-01 | BAD 1–2 giây rồi GOOD | Không phát cảnh báo khi chưa đủ ngưỡng 3 giây | Pass |
| SYS-04-02 | Duy trì BAD quá 3 giây | Phát cảnh báo | Pass |
| SYS-04-03 | Tiếp tục BAD trong 5 giây sau cảnh báo đầu | Không lặp cảnh báo trong cooldown 10 giây | Pass |
| SYS-04-04 | Tiếp tục BAD đến khi đủ 10 giây kể từ cảnh báo trước | Có thể phát cảnh báo tiếp theo | Pass |
| SYS-04-05 | BAD 2 giây, GOOD, rồi BAD 2 giây | Không cộng dồn hai khoảng BAD bị ngắt bởi GOOD | Pass |
| SYS-04-06 | BAD 2 giây, UNKNOWN ít nhất 2 giây, rồi BAD | Không cảnh báo trong UNKNOWN; bắt đầu lại bộ đếm BAD | Pass |

### 2.5. Vòng đời phiên theo dõi

| Mã | Thao tác / điều kiện | Kết quả mong đợi | Kết quả lần đầu |
|---|---|---|---|
| SYS-05-01 | Bắt đầu phiên | Camera, nhận diện và bộ đếm hoạt động | Pass |
| SYS-05-02 | Theo dõi 15 giây, tạm dừng 10 giây | Dừng camera, không cộng thời gian tạm dừng hoặc phát cảnh báo | Pass |
| SYS-05-03 | Tiếp tục phiên đã tạm dừng | Camera và nhận diện phục hồi, giữ thống kê trước đó | Pass |
| SYS-05-04 | Kết thúc phiên đang theo dõi | Giải phóng camera, dừng thống kê và lưu phiên vào lịch sử | Pass |
| SYS-05-05 | Bắt đầu phiên mới | Bộ đếm phiên mới được đặt lại | Pass |

### 2.6. Thống kê và lịch sử

| Mã | Thao tác / điều kiện | Kết quả mong đợi | Kết quả lần đầu |
|---|---|---|---|
| SYS-06-01 | Bắt đầu rồi kết thúc ngay trước khi hiệu chỉnh xong | Không crash, không sinh thời lượng âm hoặc giá trị NaN | Pass |
| SYS-06-02 | Theo dõi 10 giây, tạm dừng 10 giây, tiếp tục; lặp 3 lần | Loại thời gian tạm dừng khỏi thống kê, giữ dữ liệu phiên | Pass |
| SYS-06-03 | Tạo các khoảng GOOD/BAD/UNKNOWN khoảng 10 giây mỗi loại rồi kết thúc | Tổng thời lượng các trạng thái nhất quán; tỷ lệ GOOD trong khoảng 0–100% | Pass |
| SYS-06-04 | Bấm kết thúc nhiều lần liên tiếp | Không crash hoặc tạo bản ghi trùng | Pass |
| SYS-06-05 | Tạo 3 phiên, đóng và mở lại ứng dụng | Lịch sử được giữ, không mất hoặc trùng phiên | Pass |
| SYS-06-06 | Chọn một phiên trong lịch sử và mở bảng số liệu chi tiết | Hiển thị bảng số liệu tương ứng với phiên được chọn | Pass |
| SYS-06-07 | Xuất lịch sử theo dõi ra tệp CSV | Tạo được tệp CSV chứa dữ liệu lịch sử theo dõi | Pass |

### 2.7. Cấu hình hệ thống

| Mã | Thao tác / điều kiện | Kết quả mong đợi | Kết quả lần đầu |
|---|---|---|---|
| SYS-07-01 | Đổi ngưỡng cảnh báo thành 5 giây, lưu và mở lại | Cấu hình được lưu và áp dụng | Pass |
| SYS-07-02 | Nhập giá trị âm, chữ hoặc bỏ trống ngưỡng | Không lưu giá trị không hợp lệ, không crash | Pass |
| SYS-07-03 | Trong phiên, đổi ngưỡng từ 5 xuống 2 giây rồi thử GOOD/BAD | Ngưỡng mới áp dụng không cần khởi động lại | Pass |
| SYS-07-04 | Sao lưu rồi làm hỏng JSON cấu hình, khởi động lại | Dùng cấu hình mặc định, ứng dụng không crash | Pass |
| SYS-07-05 | Khôi phục cài đặt mặc định | Các thông số cấu hình trở về giá trị mặc định | Pass |

### 2.8. Hoạt động nền và đóng ứng dụng

| Mã | Thao tác / điều kiện | Kết quả mong đợi | Kết quả lần đầu |
|---|---|---|---|
| SYS-08-01 | Thu nhỏ cửa sổ trong phiên, duy trì BAD đủ lâu | Nhận diện và cảnh báo vẫn hoạt động nền | Pass |
| SYS-08-02 | Thu nhỏ và khôi phục cửa sổ 10 lần trong phiên | Không treo, preview phục hồi, phiên không bị đặt lại | Pass |
| SYS-08-03 | Đóng ứng dụng khi camera đang hoạt động rồi mở lại | Thoát hoàn toàn và camera dùng lại được | Pass |

### 2.9. Bản đóng gói

| Mã | Thao tác / điều kiện | Kết quả mong đợi | Kết quả lần đầu |
|---|---|---|---|
| SYS-09-01 | Chép toàn bộ thư mục dist/PostureAI ra Desktop, chạy EXE | Ứng dụng mở được ngoài thư mục mã nguồn | Pass |
| SYS-09-02 | Ngắt Internet, chạy EXE và thử theo dõi BAD | Camera, AI và cảnh báo hoạt động ngoại tuyến | Pass |
| SYS-09-03 | Đổi cài đặt, kết thúc phiên, đóng và mở lại EXE | Cấu hình và lịch sử được giữ | Pass |

### 2.10. Tình huống bất thường

| Mã | Thao tác / điều kiện | Kết quả mong đợi | Kết quả lần đầu |
|---|---|---|---|
| SYS-10-01 | Bắt đầu/kết thúc nhanh 10 lần | Không crash; camera tiếp tục dùng được ở phiên sau | Pass |
| SYS-10-02 | Vô hiệu webcam trong phiên, sau đó bật lại và theo dõi | Báo lỗi phù hợp, không treo; phục hồi camera | Pass |
| SYS-10-03 | Tạm đổi tên tệp mô hình, chạy ứng dụng rồi khôi phục tệp | Không crash, sử dụng bộ luật dự phòng | Pass |
| SYS-10-04 | Khóa SQLite bằng giao dịch ghi, kết thúc phiên | Không crash hoặc treo vô hạn; thông báo nếu không lưu được phiên | **Fail** |

### 2.11. Nhắc nghỉ mắt 20–20–20

| Mã | Thao tác / điều kiện | Kết quả mong đợi | Kết quả lần đầu |
|---|---|---|---|
| SYS-11-01 | Thay đổi chu kỳ nhắc nghỉ mắt | Chu kỳ mới được cập nhật | Pass |
| SYS-11-02 | Thay đổi chu kỳ, đóng và mở lại ứng dụng | Chu kỳ đã thiết lập được lưu và khôi phục | Pass |
| SYS-11-03 | Theo dõi đến khi đủ thời gian nhắc nghỉ mắt | Hiển thị thông báo nhắc nghỉ mắt | Pass |
| SYS-11-04 | Thực hiện các lựa chọn trên thông báo nghỉ mắt | Ứng dụng xử lý đúng lựa chọn của người dùng | Pass |
| SYS-11-05 | Tạm dừng phiên trước thời điểm nhắc nghỉ mắt | Bộ đếm hoạt động phù hợp với trạng thái tạm dừng | Pass |
| SYS-11-06 | Kết thúc phiên trước thời điểm nhắc nghỉ mắt | Không xuất hiện thông báo của phiên đã kết thúc | Pass |
| SYS-11-07 | Thu nhỏ ứng dụng đến thời điểm nhắc nghỉ mắt | Chức năng nhắc nghỉ mắt vẫn hoạt động nền | Pass |
| SYS-11-08 | Bỏ qua lần nghỉ và tiếp tục theo dõi | Thông báo xuất hiện trở lại ở chu kỳ tiếp theo | Pass |
| SYS-11-09 | Ngồi sai tư thế tại thời điểm xuất hiện thông báo nghỉ mắt | Hai cơ chế cảnh báo không gây xung đột hoặc treo ứng dụng | Pass |
| SYS-11-10 | Kết thúc phiên rồi bắt đầu phiên mới | Bộ đếm nghỉ mắt được khởi tạo phù hợp với phiên mới | Pass |
| SYS-11-11 | Tắt chức năng nhắc nghỉ mắt | Hiển thị trạng thái “Nhắc nghỉ mắt đang tắt” | Pass |

### 2.12. Giao diện sáng/tối

| Mã | Thao tác / điều kiện | Kết quả mong đợi | Kết quả lần đầu |
|---|---|---|---|
| SYS-12-01 | Chuyển đổi giữa giao diện sáng và tối | Giao diện thay đổi theo chế độ được chọn | Pass |
| SYS-12-02 | Thay đổi chế độ giao diện, đóng và mở lại ứng dụng | Chế độ giao diện đã chọn được giữ nguyên | Pass |
| SYS-12-03 | Chuyển đổi giao diện sáng/tối trong phiên theo dõi | Không làm gián đoạn camera, nhận diện và thống kê | Pass |
| SYS-12-04 | Kiểm tra các màn hình thống kê, lịch sử và cài đặt ở cả hai chế độ | Nội dung và các thành phần giao diện hiển thị đầy đủ | Pass |

### 2.13. Điều chỉnh kích thước chữ

| Mã | Thao tác / điều kiện | Kết quả mong đợi | Kết quả lần đầu |
|---|---|---|---|
| SYS-13-01 | Tăng kích thước chữ | Kích thước chữ trên giao diện tăng theo thiết lập | Pass |
| SYS-13-02 | Giảm kích thước chữ | Kích thước chữ trên giao diện giảm theo thiết lập | Pass |

## 3. Tổng hợp kết quả

| Nhóm kiểm thử | Số ca | Pass lần đầu | Fail lần đầu | Pass lũy kế |
|---|---:|---:|---:|---:|
| Khởi động và thoát | 4 | 4 | 0 | 4 |
| Camera | 5 | 5 | 0 | 5 |
| Nhận diện tư thế | 7 | 7 | 0 | 7 |
| Cảnh báo | 6 | 6 | 0 | 6 |
| Vòng đời phiên | 5 | 5 | 0 | 5 |
| Thống kê và lịch sử | 7 | 7 | 0 | 7 |
| Cấu hình | 5 | 5 | 0 | 5 |
| Chạy nền và đóng ứng dụng | 3 | 3 | 0 | 3 |
| Bản đóng gói | 3 | 3 | 0 | 3 |
| Tình huống bất thường | 4 | 3 | 1 | 4 |
| Nhắc nghỉ mắt | 11 | 11 | 0 | 11 |
| Giao diện sáng/tối | 4 | 4 | 0 | 4 |
| Điều chỉnh kích thước chữ | 2 | 2 | 0 | 2 |
| **Tổng** | **66** | **65** | **1** | **66** |

### 3.1. Kết quả theo đợt kiểm thử

| Thời điểm | Số ca | Pass lần đầu | Fail lần đầu |
|---|---:|---:|---:|
| 08/12/2026 | 46 | 45 | 1 |
| 15/12/2026 | 20 | 20 | 0 |
| **Tổng** | **66** | **65** | **1** |

### 3.2. Các chỉ số kiểm thử

| Chỉ số | Kết quả |
|---|---:|
| Tổng số ca kiểm thử | 66 |
| Số ca đạt ở lần thực hiện đầu tiên | 65 |
| Số ca không đạt ở lần thực hiện đầu tiên | 1 |
| Tỷ lệ Pass lần đầu | 98,48% |
| Tỷ lệ Fail lần đầu | 1,52% |
| Số ca đạt sau kiểm thử lại | 1 |
| Số ca đạt lũy kế | 66 |
| Tỷ lệ Pass lũy kế | 100% |
| Số lỗi phát hiện | 1 |
| Số lỗi đã khắc phục | 1 |
| Số lỗi tồn đọng đã biết | 0 |

## 4. Lỗi phát hiện và kiểm thử lại

| Thuộc tính | Nội dung |
|---|---|
| Mã lỗi | BUG-001 |
| Ca kiểm thử | SYS-10-04 |
| Thành phần | Backend – Session Management |
| Mức độ nghiêm trọng | Major |
| Điều kiện phát sinh | Cơ sở dữ liệu SQLite bị khóa bởi giao dịch ghi |
| Kết quả thực tế | Phiên không được lưu và không có thông báo lỗi trực tiếp |
| Kết quả mong đợi | Ứng dụng xử lý lỗi và thông báo khi không thể lưu phiên |
| Commit sửa lỗi | `1a86ade` |
| Pull Request | #23 |
| Merge commit | `559a559` |
| Kết quả kiểm thử lại | Pass |
| Trạng thái | Đã khắc phục |

Chi tiết quá trình phát hiện, sửa lỗi và kiểm thử lại được trình bày tại [BUG-001 và retest](BUG_001_RETEST.md).

## 5. Quan sát và giới hạn

- SYS-07-02: giao diện cho phép nhập tạm giá trị không hợp lệ nhưng khi rời ô nhập, giá trị hợp lệ gần nhất được khôi phục.
- SYS-10-02: ứng dụng báo không có hình ảnh, yêu cầu kết nối webcam; camera hoạt động lại sau khi bật.
- SYS-10-03: bộ luật dự phòng hoạt động khi thiếu mô hình.
- Các chức năng nhắc nghỉ mắt, chuyển đổi giao diện, điều chỉnh kích thước chữ, xem chi tiết phiên, xuất lịch sử CSV và khôi phục cài đặt mặc định đều đạt trong phạm vi kiểm thử đã thực hiện.
- Chưa đối chiếu độc lập toàn bộ giá trị trong bảng số liệu chi tiết và tệp CSV với cơ sở dữ liệu.
- Chưa xác nhận khả năng lưu kích thước chữ sau khi khởi động lại và khả năng hiển thị tại các giới hạn kích thước chữ.
- SYS-11-11 xác nhận trạng thái hiển thị khi tắt chức năng nhắc nghỉ mắt, chưa xác nhận việc không xuất hiện thông báo sau một chu kỳ.
- Chưa có bản ghi chi tiết kèm theo thời lượng, tỷ lệ của từng phiên, số worker đồng thời hoặc log từng thao tác. Không suy ra các số liệu này từ kết quả Pass.
- Kiểm tra nhận diện bằng thao tác thủ công không thay thế đánh giá độ chính xác AI trên tập dữ liệu.
- Bản EXE được kiểm tra trên máy phát triển, không chứng minh chạy được trên máy sạch chưa cài Python.
- Chưa có kết quả kiểm thử hồi quy toàn bộ 66 ca trên cùng một phiên bản cuối.

## 6. Kết luận

Quá trình kiểm thử hệ thống thủ công bao gồm 66 ca kiểm thử thuộc 13 nhóm chức năng. Trong lần thực hiện đầu tiên của từng ca, 65 ca đạt và 1 ca không đạt, tương ứng tỷ lệ đạt 98,48%.

Lỗi được phát hiện liên quan đến cơ chế xử lý khi cơ sở dữ liệu SQLite bị khóa. Sau khi khắc phục, ca kiểm thử tương ứng đã được thực hiện lại và đạt kết quả mong đợi.

Kết quả lũy kế đạt 66/66 ca kiểm thử (100%), không còn lỗi tồn đọng đã biết trong phạm vi kiểm thử. Kết quả này được tổng hợp từ hai đợt kiểm thử và một ca kiểm thử lại, không phải kết quả thực thi toàn bộ bộ kiểm thử trên cùng một phiên bản.

Tỷ lệ đạt 100% phản ánh kết quả trong phạm vi các kịch bản đã thực hiện, không khẳng định hệ thống hoàn toàn không còn lỗi.
