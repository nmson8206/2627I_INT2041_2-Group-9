# Đánh giá thời gian kích hoạt cảnh báo tư thế – PostureAI

## 1. Mục đích và phương pháp

Kiểm tra cơ chế cảnh báo theo thời gian của Backend trên phiên bản trước khi bổ sung nhắc nghỉ mắt. Thử nghiệm trực tiếp trên máy phát triển, sử dụng kết quả phân loại tư thế của pipeline và cơ chế AlertPolicy. Công cụ debug của dự án: [`benchmarks/debug_unknown.py`](../../benchmarks/debug_unknown.py).

- Ngưỡng BAD: 3 giây.
- Khoảng chờ giữa hai cảnh báo (cooldown): 10 giây.
- Thời lượng lượt đo: khoảng 25 giây.
- Mốc 0: thời điểm pipeline bắt đầu trả BAD trong chuỗi dẫn tới cảnh báo.
- Duy trì trạng thái BAD đủ lâu để ghi nhận hai lần cảnh báo.

Đây là bản tổng hợp lại số liệu đã ghi nhận trong quá trình phát triển (cũng được trình bày ở slide đánh giá thời gian cảnh báo). Chưa có log thô, câu lệnh chạy chính xác hoặc commit của lượt đo kèm theo; không trình bày bảng dưới đây như log gốc.

## 2. Kết quả

| Sự kiện | Thời gian tính từ BAD đầu tiên (s) |
|---|---:|
| Bắt đầu BAD | 0,000 |
| Cảnh báo thứ nhất | 3,031 |
| Cảnh báo thứ hai | 13,078 |

| Chỉ số | Cấu hình (s) | Đo được (s) | Chênh lệch (s) |
|---|---:|---:|---:|
| Thời gian đến cảnh báo đầu tiên | 3,000 | 3,031 | +0,031 |
| Khoảng cách giữa hai cảnh báo | 10,000 | 10,047 | +0,047 |

Khoảng cách giữa hai cảnh báo được tính bằng `13,078 - 3,031 = 10,047` giây.

## 3. Nhận xét và giới hạn

Trong lượt đo này, cảnh báo đầu tiên xuất hiện sau khi đạt ngưỡng 3 giây, và cảnh báo tiếp theo không xuất hiện trước khi hết cooldown 10 giây. Chênh lệch quan sát được lần lượt là 31 ms và 47 ms.

Chỉ có một lượt đo được tổng hợp; không suy ra độ trễ trung bình, độ ổn định trên nhiều thiết bị hoặc sai số tối đa. Mốc đo là kết quả BAD của pipeline, không phải thời điểm người dùng bắt đầu ngồi sai và không bao gồm thời gian hiển thị thông báo của hệ điều hành. Không so trực tiếp với phép mô phỏng lời nhắc tính từ đầu đoạn ngồi sai trong báo cáo cuối.
