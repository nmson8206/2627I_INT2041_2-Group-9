# Hướng dẫn thu dữ liệu tư thế ngồi (Nhóm 9)

Nhóm cần dữ liệu tư thế ngồi của **nhiều người** để train mô hình nhận diện tư thế. Mỗi bạn chỉ cần ngồi trước webcam laptop khoảng **20–25 phút**. Script chỉ lưu **toạ độ các điểm trên cơ thể** (mắt, vai...), **không lưu ảnh hay video**. Quay xong, mỗi bạn tự nộp dữ liệu lên GitHub bằng một lệnh (mục 7).

---

## 1. Chuẩn bị (làm một lần)

1. Clone repo (nếu chưa có) hoặc lấy code mới nhất về máy:
   ```
   git clone https://github.com/nmson8206/2627I_INT2041_2-Group-9.git
   git switch main
   git pull
   ```
   Kiểm tra trong thư mục gốc repo có file `AI_ML/webcam_collector.py`.
   Cần có quyền push vào repo: nếu chưa được mời làm thành viên (collaborator) thì nhắn Minh.
2. Mở terminal ở **thư mục gốc repo**, rồi tạo môi trường và cài thư viện nếu máy chưa có:
   ```
   python -m venv venv
   venv\Scripts\pip install -r requirements.txt
   ```
3. Nhận **mã người** từ Minh (`p02`, `p03`...). **Không dùng tên thật.**

## 2. Chỗ ngồi và camera

- Laptop đặt trên bàn như lúc học bình thường, webcam nhìn thẳng vào mặt, ngồi cách màn hình **50–80 cm**.
- Trong khung hình phải thấy rõ **cả mặt và hai vai**. Nếu màn hình báo *"Khong thay du 2 mat va 2 vai"* thì lùi ra xa một chút hoặc chỉnh lại góc màn hình.
- Không có người khác lọt vào khung hình. Tóc hoặc tay không che mắt.
- Mặc áo bình thường, đeo kính hay không đeo đều được.

## 3. Chạy script

```
venv\Scripts\python -m AI_ML.webcam_collector --person p02 --lighting den_tran
```

- `--person`: mã người của bạn.
- `--lighting`: điều kiện ánh sáng lúc quay, chọn một trong 3 giá trị:
  - `ban_ngay`: ánh sáng từ cửa sổ
  - `den_tran`: đèn phòng
  - `toi`: chỉ có đèn màn hình, hoặc ngồi ngược sáng

### Phím bấm

| Phím | Tư thế | Phím | Chức năng |
|---|---|---|---|
| `1` | GOOD | `d` | Xoá lượt vừa ghi (khi ghi hỏng) |
| `2` | FORWARD_HEAD | `q` / `Esc` | Thoát và lưu |
| `3` | HEAD_TILT | | |
| `4` | SHOULDER_LEAN | | |
| `5` | LEAN_SIDE | | |
| `6` | LEAN_BACK | | |
| `7` | SLOUCH | | |

Bấm phím của một tư thế thì có **3 giây chuẩn bị** (chữ vàng "CHUAN BI"), sau đó script **ghi 30 giây** (chữ đỏ "DANG GHI"). Giữ tư thế đó cho tới khi chữ đỏ biến mất.

## 4. Cách ngồi từng tư thế

> **Luôn quay GOOD trước tiên.** Script lấy lượt GOOD làm mốc của bạn để kiểm tra các tư thế sau.

| Phím | Tư thế | Cách ngồi | Lưu ý |
|---|---|---|---|
| 1 | **GOOD** | Lưng thẳng, vai cân và thả lỏng, đầu thẳng giữa hai vai, mắt nhìn ngang màn hình. | Ngồi tự nhiên, đừng cứng đơ. |
| 2 | **FORWARD_HEAD** | Đưa đầu và cổ về phía màn hình như đang nhìn chữ nhỏ. Lưng vẫn tựa ghế. Mặt sẽ to hơn và thấp hơn trong khung hình. | Vai vẫn phải nằm trong khung hình. |
| 3 | **HEAD_TILT** | Nghiêng đầu sang một bên 15–30°, hai mắt lệch nhau rõ. **Vai giữ cân, người không nghiêng.** | Mỗi lượt đổi bên trái/phải. |
| 4 | **SHOULDER_LEAN** | Hạ một vai xuống như đang tì tay lên một bên tay ghế. Một vai cao, một vai thấp, đầu nghiêng theo người. | Mỗi lượt đổi bên. |
| 5 | **LEAN_SIDE** | Dịch cả người sang một bên của ghế, có thể chống khuỷu tay lên bàn. **Đầu giữ tương đối thẳng.** Cổ lệch khỏi giữa màn hình. | Mỗi lượt đổi bên. |
| 6 | **LEAN_BACK** | Ngả lưng ra sau ghế, xa màn hình hơn. Mặt nhỏ lại và cao hơn trong khung hình. | Vai vẫn phải nằm trong khung hình. |
| 7 | **SLOUCH** | Gù / khom lưng: vai đổ về trước, lưng cong, cả người tụt xuống ghế. Vai và đầu thấp xuống trong khung hình. | **Không** đưa riêng đầu ra trước (đó là FORWARD_HEAD); cả thân phải hạ xuống. |

> App gộp SHOULDER_LEAN (phím 4) và LEAN_SIDE (phím 5) thành **"Lệch người"**, và gộp FORWARD_HEAD (phím 2) với SLOUCH (phím 7) thành **"Cúi / gù người về trước"**. Lúc thu vẫn quay riêng từng phím như bảng trên để dữ liệu đa dạng.

**Trong 30 giây ghi**, hãy cử động nhẹ cho tự nhiên (gõ phím, nhìn quanh màn hình) nhưng **không ra khỏi tư thế**. Lượt sau thay đổi mức độ, có lượt nhẹ, có lượt rõ.

### Dòng "Luat:" trên màn hình

Trong lúc ghi, dòng **"Luat: ..."** cho biết script đang nhận ra tư thế gì. Dòng này chuyển **xanh lá** khi khớp với tư thế bạn đang ghi. Đây chỉ là gợi ý: luật có thể nhầm giữa SHOULDER_LEAN, LEAN_SIDE, LEAN_BACK và SLOUCH. **Cứ ngồi đúng như mô tả ở bảng trên.** Nhãn được lấy theo phím bạn bấm.

### Quay SLOUCH (gù lưng) cho đúng

Trong app, SLOUCH được gộp với FORWARD_HEAD thành "Cúi / gù người về trước", vì webcam trước mặt chỉ thấy từ vai trở lên nên hai tư thế này gần như giống nhau. Bạn nào đã quay đủ 6 tư thế **không cần quay bổ sung SLOUCH**. Khi quay buổi mới thì vẫn quay phím `7` như dưới đây để dữ liệu đa dạng.

**Cách quay SLOUCH, mỗi điều kiện ánh sáng:**

1. Chạy script như mục 3 (cùng `--person` như lần trước).
2. Bấm `1`, quay **1 lượt GOOD** trước. Bắt buộc: script đo độ tụt vai so với lượt GOOD của chính lần chạy này.
3. Bấm `7`, quay **3 lượt SLOUCH** với mức độ khác nhau:

| Lượt | Cách ngồi | `vai_tut` cần đạt |
|---|---|---|
| 1 | Gù vừa: lưng cong, vai đổ về trước | từ +0.15 trở lên |
| 2 | Gù nặng: trượt mông ra mép ghế, cả người tụt sâu xuống | từ +0.25 trở lên |
| 3 | Gù và tì khuỷu tay lên bàn, như đang lướt điện thoại | từ +0.15 trở lên |

4. Bấm `q` để thoát, rồi nộp như mục 7.

**Cách gù:** trượt mông về trước trên ghế, lưng cong thành chữ C, vai đổ về trước và hạ xuống, ngực lõm vào. Đầu đi theo thân, mắt vẫn nhìn màn hình.

**Kiểm tra trong lúc ghi:**

- Dòng số thứ hai trên màn hình có **`vai_tut`**: vai đang thấp hơn lúc GOOD bao nhiêu. Phải **từ +0.15 trở lên**. Thấp hơn là chưa tụt đủ: bấm `d` xoá lượt đó và quay lại.
- Dòng "Luat:" hiện **SLOUCH** là tốt. Hiện **FORWARD_HEAD** nghĩa là bạn chỉ đang chồm đầu ra trước: hạ cả vai và thân xuống.
- Trước khi quay, chỉnh camera sao cho đầu nằm ở khoảng 1/3 trên khung hình, để lúc tụt xuống vai vẫn còn trong hình.

**Phân biệt với FORWARD_HEAD:** FORWARD_HEAD lưng vẫn thẳng, chỉ cổ và đầu chồm về màn hình. SLOUCH cả lưng cong, vai và thân tụt thấp xuống ghế.

## 5. Cần quay bao nhiêu

Cho **mỗi điều kiện ánh sáng** (ít nhất 2 trong 3 điều kiện):

| Tư thế | Số lượt × 30 giây |
|---|---|
| GOOD | 3 lượt |
| FORWARD_HEAD, HEAD_TILT, SHOULDER_LEAN, LEAN_SIDE, LEAN_BACK, SLOUCH | 2–3 lượt mỗi tư thế (đổi bên, đổi mức độ) |

Thứ tự gợi ý mỗi buổi: `1` → `2` → `3` → `4` → `5` → `6` → `7`, rồi quay lại vòng hai bắt đầu từ `1`. Giữa các lượt có thể nghỉ thoải mái, vì script chỉ ghi khi bạn bấm phím.

Mỗi lần chạy lệnh (mỗi điều kiện ánh sáng) sẽ tạo một file riêng. Đổi ánh sáng thì **thoát (`q`) rồi chạy lại** với `--lighting` mới.

## 6. Kiểm tra và xoá lượt hỏng

- Ghi xong mỗi lượt, terminal in ra dạng: `Lượt 3 HEAD_TILT: 140 mẫu, khớp luật 128 (91%)`.
  - Khoảng **140–150 mẫu** là bình thường. Nếu dưới 80 mẫu thì nhiều khung hình không thấy đủ mặt và vai: chỉnh lại chỗ ngồi rồi quay lại.
- Ghi hỏng (ngồi sai, có người đi qua, quên giữ tư thế...) thì bấm **`d`** ngay để xoá lượt vừa ghi, rồi quay lại.
- Xem tổng số mẫu đã thu:
  ```
  venv\Scripts\python -m AI_ML.webcam_collector --summary
  ```

## 7. Nộp dữ liệu lên GitHub

File nằm trong `data/posture_landmarks_6/`, tên dạng `p02_den_tran_20261117_151111.csv`.
Quay xong (có thể sau mỗi buổi), chạy **một lệnh** để nộp:

```
venv\Scripts\python -m AI_ML.webcam_collector --nop --person p02
```

Lệnh này tự động:
- chỉ lấy các file `p02_*.csv` của bạn (không đụng vào code hay file khác),
- commit và push lên nhánh **`data`** trên GitHub,
- bỏ qua file đã nộp trước đó, nên chạy lại nhiều lần cũng không sao.

Thấy dòng `[✓] Đã nộp ... file lên nhánh data` là xong. Không cần `git add` hay `git commit` gì thêm,
và bạn **đang ở nhánh nào cũng được**. Minh sẽ gộp nhánh `data` vào `main` khi train lại mô hình.

## 8. Quyền riêng tư

- Chỉ dùng mã `p01`, `p02`... Bảng ghép mã với tên chỉ Minh giữ, không đưa lên repo.
- File chỉ chứa toạ độ điểm, không có ảnh hay video.
- File được lưu trên repo GitHub của nhóm (nhánh `data`), các thành viên có quyền vào repo đều xem được.
- Đồng ý tham gia bằng tin nhắn trong nhóm để ghi vào báo cáo.

## 9. Lỗi thường gặp

| Lỗi | Cách xử lý |
|---|---|
| `No module named AI_ML.webcam_collector` | Chưa `git pull`, hoặc terminal không đứng ở thư mục gốc repo. |
| `No module named mediapipe` / `cv2` | Đang dùng nhầm Python hệ thống. Chạy bằng `venv\Scripts\python`. |
| `Không mở được webcam 0` | Đóng Zoom, Meet hoặc app khác đang dùng camera. Có webcam ngoài thì thử thêm `--camera 1`. |
| Màn hình báo không thấy đủ mắt và vai | Lùi ghế ra sau, nâng hoặc hạ màn hình, bật thêm đèn. |
| `--nop`: `Permission denied` / `403` / đòi đăng nhập | Chưa có quyền push hoặc chưa đăng nhập GitHub trên máy. Đăng nhập (Git Credential Manager sẽ hiện cửa sổ) hoặc nhờ Minh mời làm collaborator. |
| `--nop`: `Please tell me who you are` | Chạy một lần: `git config --global user.name "Ten"` và `git config --global user.email "email@..."`. |
| `--nop`: `Không có file p02_*.csv` | Sai mã người, hoặc chưa quay lượt nào. Kiểm tra thư mục `data/posture_landmarks_6/`. |
