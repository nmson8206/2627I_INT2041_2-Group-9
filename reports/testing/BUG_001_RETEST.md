# BUG-001 – Không thông báo trực tiếp khi lưu phiên thất bại

| Thuộc tính | Giá trị |
|---|---|
| Ca kiểm thử | SYS-10-04 |
| Thời điểm ghi nhận | 08/12/2026 |
| Mức độ đề xuất | Major – mất dữ liệu phiên mà người dùng không được thông báo trực tiếp |
| Kết quả ban đầu | Fail |
| Commit sửa lỗi | `1a86ade` – them thong bao luu phien ban theo doi that bai |
| Commit hợp nhất | `559a559` – Merge pull request #23 from nmson8206/duc |
| Kết quả retest | Pass (người kiểm thử xác nhận hộp thoại xuất hiện) |

## 1. Cách tái hiện

Áp dụng với bản chạy từ mã nguồn, sử dụng `data/sessions.db`. Không thực hiện trên cơ sở dữ liệu chứa dữ liệu quan trọng chưa sao lưu.

1. Mở ứng dụng, bắt đầu phiên theo dõi.
2. Mở PowerShell thứ hai tại thư mục dự án, chạy lệnh giữ khóa ghi SQLite:

```powershell
.\.venv\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect('file:data/sessions.db?mode=rw', uri=True); c.execute('BEGIN IMMEDIATE'); input('Database locked. Press Enter to release...'); c.rollback(); c.close()"
```

3. Trong khi giao dịch đang giữ khóa, kết thúc phiên trên giao diện và quan sát phản hồi.
4. Nhấn Enter ở PowerShell thứ hai để giải phóng khóa.

## 2. Kết quả ban đầu và nguyên nhân

- Mong đợi: nếu không thể lưu phiên, ứng dụng thông báo rõ cho người dùng, không crash hoặc treo vô hạn.
- Thực tế ghi nhận: phiên không được lưu và không có thông báo lỗi trực tiếp.
- Backend đã bắt ngoại lệ lưu dữ liệu và chuyển thông tin lỗi tới phần lịch sử, nhưng chưa hiển thị hộp thoại trực tiếp khi kết thúc phiên.

## 3. Sửa lỗi

- `backend/app_controller.py`: ghi nhận lỗi lưu phiên, hoàn tất cập nhật trạng thái phiên và yêu cầu giao diện hiển thị thông báo lỗi.
- `ui/main_window.py`: bổ sung `show_session_save_error()` sử dụng `QMessageBox.warning`.
- Không dùng chung thông báo lỗi camera cho lỗi lưu phiên.

Đối chiếu mã nguồn bằng `git show 1a86ade`.

## 4. Kiểm thử lại

| Thao tác | Kết quả ghi nhận |
|---|---|
| Lặp lại tình huống khóa cơ sở dữ liệu và kết thúc phiên sau khi sửa | Hộp thoại báo lỗi lưu phiên xuất hiện |
| Kết luận | Pass đối với yêu cầu thông báo lỗi trực tiếp |

Sau sửa lỗi, bộ kiểm thử hồi quy được chạy bằng unittest ở chế độ Qt offscreen; người thực hiện xác nhận chạy thành công, nhưng chưa có log và số lượng test chính xác của lượt này kèm theo. Không sử dụng số liệu pytest của phiên bản sau để thay thế lượt hồi quy này.

## 5. Giới hạn

Bản sửa khắc phục lỗi thông báo, không bảo đảm phục hồi phiên chưa lưu hoặc loại bỏ thời gian chờ SQLite. Tài liệu tổng hợp lại kết quả kiểm thử thủ công; không có ảnh chụp hộp thoại hoặc log nguyên gốc của lượt retest kèm theo.
