# Hướng dẫn thu dữ liệu tư thế ngồi (Nhóm 9)

Nhóm cần dữ liệu tư thế ngồi của **nhiều người** để train mô hình. Mỗi bạn ngồi trước webcam laptop khoảng **20–25 phút** (2 điều kiện ánh sáng, mỗi điều kiện khoảng 10–12 phút).

- Script chỉ lưu **toạ độ các điểm trên cơ thể** (mắt, tai, vai...), **không lưu ảnh hay video**.
- Quay xong, bạn nộp dữ liệu lên GitHub bằng **một lệnh** (mục 7).

**Tóm tắt nhanh** (đã cài xong môi trường):

```
venv\Scripts\python -m AI_ML.webcam_collector --person p02 --lighting den_tran
venv\Scripts\python -m AI_ML.webcam_collector --nop --person p02
```

---

## 1. Chuẩn bị (làm một lần)

### 1.1. Cài đúng phiên bản Python: 3.11 hoặc 3.12

> **Bắt buộc dùng Python 3.11 hoặc 3.12.** Python 3.13 trở lên chưa cài được `mediapipe 0.10.21`; Python 3.10 trở xuống không cài được `pandas 3.0.6`. Cả hai đều có trong `requirements.txt`.

Kiểm tra các bản Python đang có trên máy (Windows):

```
py -0
```

Nếu danh sách không có `3.11` hoặc `3.12`, tải Python 3.11 tại https://www.python.org/downloads/ (lúc cài nhớ tích **"Add python.exe to PATH"**).

### 1.2. Lấy code về máy

```
git clone https://github.com/nmson8206/2627I_INT2041_2-Group-9.git
cd 2627I_INT2041_2-Group-9
git switch main
git pull
```

Đã clone từ trước thì chỉ cần `git switch main` rồi `git pull`. Kiểm tra trong thư mục gốc repo có file `AI_ML/webcam_collector.py`.

Bạn cần **quyền push** vào repo để nộp dữ liệu. Nếu chưa được mời làm collaborator, nhắn Minh.

### 1.3. Tạo môi trường ảo và cài thư viện

Mở terminal ở **thư mục gốc repo**:

```
py -3.11 -m venv venv
venv\Scripts\python -m pip install --upgrade pip
venv\Scripts\python -m pip install -r requirements.txt
```

(Dùng Python 3.12 thì thay `-3.11` bằng `-3.12`.) Kiểm tra lại:

```
venv\Scripts\python --version
```

Phải in ra `Python 3.11.x` hoặc `Python 3.12.x`. Nếu máy đã có thư mục `venv` tạo bằng bản Python khác, xoá thư mục `venv` đi rồi tạo lại.

> Mọi lệnh trong hướng dẫn đều gọi `venv\Scripts\python` nên **không cần kích hoạt (activate) venv**.
> macOS / Linux: dùng `python3.11 -m venv venv` và thay `venv\Scripts\python` bằng `venv/bin/python`.

### 1.4. Nhận mã người

Nhắn Minh để nhận **mã người** (`p02`, `p03`...). **Không dùng tên thật.** Mỗi người chỉ dùng **một mã** cho mọi lần quay.

## 2. Chỗ ngồi và camera

- Laptop đặt trên bàn như lúc học bình thường, webcam nhìn thẳng vào mặt, ngồi cách màn hình **50–80 cm**.
- Trong khung hình phải thấy rõ **cả mặt và hai vai**. Nên chỉnh để đầu nằm ở khoảng **1/3 trên** của khung hình, để khi cúi hay tụt người xuống thì vai vẫn còn trong hình.
- Nếu màn hình báo *"Khong thay du 2 mat va 2 vai - khong ghi"* thì lùi ra xa một chút hoặc chỉnh lại góc màn hình. Lúc có dòng này, script **không ghi** khung hình đó.
- Không có người khác lọt vào khung hình. Tóc hoặc tay không che mắt.
- Mặc áo bình thường, đeo kính hay không đều được.

## 3. Chạy script

```
venv\Scripts\python -m AI_ML.webcam_collector --person p02 --lighting den_tran
```

| Tham số | Ý nghĩa |
|---|---|
| `--person` | Mã người của bạn (bắt buộc). |
| `--lighting` | Ánh sáng lúc quay: `ban_ngay` (ánh sáng cửa sổ), `den_tran` (đèn phòng), `toi` (chỉ có đèn màn hình hoặc ngồi ngược sáng). Không ghi thì mặc định là `ban_ngay`, nên **luôn ghi rõ**. |
| `--camera` | Số thứ tự camera, mặc định `0`. Dùng webcam ngoài thì thử `--camera 1`. |
| `--duration` | Số giây mỗi lượt, mặc định `30`. **Giữ mặc định.** |

Một cửa sổ "Thu du lieu tu the" hiện ra. Hình được lật kiểu gương cho dễ nhìn, dữ liệu lưu thì không lật. Bấm phím khi **cửa sổ này đang được chọn** (không phải terminal).

### Phím bấm

| Phím | Tư thế ghi | Phím | Chức năng |
|---|---|---|---|
| `1` | GOOD | `d` | Xoá lượt vừa ghi (khi ghi hỏng) |
| `2` | FORWARD_HEAD | `q` / `Esc` | Thoát và lưu |
| `3` | HEAD_TILT | | |
| `4` | SHOULDER_LEAN | | |
| `5` | LEAN_SIDE | | |
| `6` | LEAN_BACK | | |
| `7` | SLOUCH | | |

Mỗi lượt: bấm phím tư thế, có **3 giây chuẩn bị** (chữ vàng "CHUAN BI"), rồi script **ghi 30 giây** (chữ đỏ "DANG GHI"), 5 mẫu mỗi giây. Giữ tư thế cho tới khi chữ đỏ biến mất. Chỉ bấm được phím mới khi đang không ghi.

## 4. Các tư thế cần quay

App nhận ra **5 tư thế**: ngồi đúng và 4 tư thế xấu. Lúc thu vẫn có 7 phím, vì một số tư thế xấu có hai kiểu ngồi khác nhau. Quay đủ cả hai kiểu giúp mô hình nhận ra nhiều cách ngồi sai hơn. Lúc train, các phím được gộp lại như sau:

| Tư thế trong app | Phím khi thu |
|---|---|
| Ngồi đúng (GOOD) | `1` |
| Cúi / gù người về trước (FORWARD_HEAD) | `2` và `7` |
| Nghiêng đầu (HEAD_TILT) | `3` |
| Lệch người (LEAN_SIDE) | `4` và `5` |
| Ngả ra sau (LEAN_BACK) | `6` |

> **Mỗi lần chạy script, luôn quay GOOD (phím `1`) trước tiên.** Script lấy lượt GOOD làm mốc của bạn để so các tư thế sau. Lúc train cũng vậy: mỗi file cần có lượt GOOD của chính nó.

### Cách ngồi từng phím

| Phím | Tư thế | Cách ngồi | Lưu ý |
|---|---|---|---|
| `1` | **GOOD** | Lưng thẳng, vai cân và thả lỏng, đầu thẳng giữa hai vai, mắt nhìn ngang màn hình. | Ngồi tự nhiên, đừng cứng đơ. |
| `2` | **FORWARD_HEAD** | Lưng vẫn tựa ghế, chỉ đưa đầu và cổ về phía màn hình như đang nhìn chữ nhỏ. Mặt to hơn và thấp hơn trong khung hình. | Vai vẫn phải nằm trong khung hình. |
| `7` | **SLOUCH** | Gù / khom lưng: trượt mông về trước trên ghế, lưng cong chữ C, vai đổ về trước và hạ xuống. Đầu đi theo thân, mắt vẫn nhìn màn hình. | Khác phím `2`: **cả thân tụt xuống**, không chỉ chồm đầu. |
| `3` | **HEAD_TILT** | Nghiêng đầu sang một bên 15–30°, hai mắt lệch nhau rõ. **Vai giữ cân, người không nghiêng.** | Mỗi lượt đổi bên trái / phải. |
| `4` | **SHOULDER_LEAN** | Hạ một vai xuống như đang tì tay lên một bên tay ghế. Một vai cao, một vai thấp, đầu nghiêng theo người. | Mỗi lượt đổi bên. |
| `5` | **LEAN_SIDE** | Dịch cả người sang một bên ghế, có thể chống khuỷu tay lên bàn. **Đầu giữ tương đối thẳng**, cổ lệch khỏi giữa màn hình. | Mỗi lượt đổi bên. |
| `6` | **LEAN_BACK** | Ngả lưng ra sau ghế, xa màn hình hơn. Mặt nhỏ lại và cao hơn trong khung hình. | Vai vẫn phải nằm trong khung hình. |

**Trong 30 giây ghi**, cử động nhẹ cho tự nhiên (gõ phím, nhìn quanh màn hình) nhưng **không ra khỏi tư thế**. Các lượt cùng tư thế nên khác mức độ: có lượt nhẹ, có lượt rõ.

### Đọc chữ trên màn hình

- **Dòng "Luat: ..."**: tư thế mà luật hình học đang nhận ra. Dòng này chuyển **xanh lá** khi khớp với tư thế bạn đang ghi. Đây **chỉ là gợi ý**: luật hay nhầm giữa SHOULDER_LEAN, LEAN_SIDE, LEAN_BACK và SLOUCH. Nhãn lưu vào file lấy theo **phím bạn bấm**, nên cứ ngồi đúng như bảng trên. Trước khi có lượt GOOD, dòng này hiện `?`.
- **Dòng số liệu** (`vai`, `mat`, `co`, `cao_mat`, `co_mat`, `vai_tut`): độ nghiêng vai, độ nghiêng mắt, độ lệch cổ, độ cao mắt so với vai, cỡ mặt, và vai đang tụt thấp hơn lúc GOOD bao nhiêu.
- **Khi quay SLOUCH (phím `7`)**: `vai_tut` nên **từ +0.15 trở lên** (gù nặng: từ +0.25). Thấp hơn nghĩa là chưa tụt đủ: hạ cả vai và thân xuống. Nếu "Luat:" hiện FORWARD_HEAD, bạn đang chỉ chồm đầu.
- **Dòng dưới cùng**: mã người, ánh sáng, tổng số mẫu đã ghi trong lần chạy này.

## 5. Cần quay bao nhiêu

Quay ít nhất **2 trong 3 điều kiện ánh sáng**. Mỗi điều kiện:

| Phím | Số lượt × 30 giây |
|---|---|
| `1` GOOD | 3 lượt |
| `2`, `3`, `4`, `5`, `6`, `7` | 2–3 lượt mỗi phím (đổi bên, đổi mức độ) |

Với SLOUCH (`7`), nên có 3 mức: gù vừa, gù nặng (trượt ra mép ghế, tụt sâu), và gù tì khuỷu tay lên bàn như đang lướt điện thoại.

Thứ tự gợi ý mỗi buổi: `1` → `2` → `3` → `4` → `5` → `6` → `7`, rồi vòng hai bắt đầu lại từ `1`. Giữa các lượt nghỉ thoải mái, script chỉ ghi khi bạn bấm phím.

**Đổi ánh sáng** thì bấm `q` thoát, rồi chạy lại lệnh với `--lighting` mới. Mỗi lần chạy tạo **một file riêng**, và mỗi file đều phải bắt đầu bằng lượt GOOD.

## 6. Kiểm tra và xoá lượt hỏng

- Ghi xong mỗi lượt, terminal in ra dạng:
  ```
  [✓] Lượt 3 HEAD_TILT: 148 mẫu, khớp luật 128 (86%)
  ```
  Khoảng **140–150 mẫu** là bình thường. Dưới **80 mẫu** nghĩa là nhiều khung hình không thấy đủ mắt và vai: chỉnh lại chỗ ngồi rồi quay lại lượt đó.
- Ghi hỏng (ngồi sai, có người đi qua, quên giữ tư thế...) thì bấm **`d`** ngay để xoá lượt vừa ghi. Bấm `d` nhiều lần sẽ xoá lùi dần từng lượt.
- File được lưu lại **sau mỗi lượt**, nên lỡ tắt ngang cũng không mất các lượt đã ghi xong.
- Xem tổng số mẫu đã thu (theo người, theo tư thế, theo ánh sáng):
  ```
  venv\Scripts\python -m AI_ML.webcam_collector --summary
  ```

## 7. Nộp dữ liệu lên GitHub

File nằm trong `data/posture_landmarks_6/`, tên dạng `p02_den_tran_20261117_151111.csv`. Quay xong (có thể nộp sau mỗi buổi), chạy:

```
venv\Scripts\python -m AI_ML.webcam_collector --nop --person p02
```

Lệnh này tự động:

- chỉ lấy các file `p02_*.csv` của bạn, không đụng vào code hay file khác,
- commit và push lên nhánh **`data`** trên GitHub (dùng một thư mục tạm, nên bạn **đang ở nhánh nào cũng được** và file đang sửa không bị ảnh hưởng),
- bỏ qua file đã nộp, nên chạy lại nhiều lần cũng không sao.

Thấy dòng `[✓] Đã nộp ... file lên nhánh data` là xong. Không cần `git add` hay `git commit` thêm. Minh sẽ gộp nhánh `data` vào `main` khi train lại mô hình.

## 8. Quyền riêng tư

- Chỉ dùng mã `p01`, `p02`... Bảng ghép mã với tên chỉ Minh giữ, không đưa lên repo.
- File chỉ chứa toạ độ điểm, không có ảnh hay video.
- File được lưu trên repo GitHub của nhóm (nhánh `data`), mọi thành viên có quyền vào repo đều xem được.
- Đồng ý tham gia bằng tin nhắn trong nhóm để ghi vào báo cáo.

## 9. Lỗi thường gặp

| Lỗi | Cách xử lý |
|---|---|
| `pip install` báo `No matching distribution found for mediapipe==0.10.21` hoặc `pandas==3.0.6` | venv đang dùng sai bản Python. Xoá thư mục `venv`, tạo lại bằng `py -3.11 -m venv venv` (mục 1.3). |
| `py` không phải lệnh hợp lệ / `py -0` không có 3.11, 3.12 | Cài Python 3.11 từ python.org (mục 1.1), rồi mở lại terminal. |
| `No module named AI_ML.webcam_collector` | Chưa `git pull`, hoặc terminal không đứng ở thư mục gốc repo. |
| `No module named mediapipe` / `cv2` | Đang dùng nhầm Python hệ thống. Chạy bằng `venv\Scripts\python`. |
| `Không mở được webcam 0` | Đóng Zoom, Meet hoặc app khác đang dùng camera. Có webcam ngoài thì thử `--camera 1`. |
| Bấm phím không có tác dụng | Bấm chuột vào cửa sổ xem trước trước rồi mới bấm phím. |
| Màn hình báo không thấy đủ mắt và vai | Lùi ghế ra sau, nâng hoặc hạ màn hình, bật thêm đèn. |
| `--nop`: `Permission denied` / `403` / đòi đăng nhập | Chưa có quyền push hoặc chưa đăng nhập GitHub trên máy. Đăng nhập (Git Credential Manager sẽ hiện cửa sổ) hoặc nhờ Minh mời làm collaborator. |
| `--nop`: `Please tell me who you are` | Chạy một lần: `git config --global user.name "Ten"` và `git config --global user.email "email@..."`. |
| `--nop`: `Không có file p02_*.csv` | Sai mã người, hoặc chưa ghi lượt nào. Kiểm tra thư mục `data/posture_landmarks_6/`. |

---

## Dành cho người train mô hình

Sau khi gộp nhánh `data` vào nhánh đang làm:

```
venv\Scripts\python train_posture_model.py
```

Script đọc `data/posture_landmarks_6/*.csv`, gộp SHOULDER_LEAN vào LEAN_SIDE và SLOUCH vào FORWARD_HEAD (xem `MERGED_POSTURES`), kiểm định chéo để riêng từng người, rồi ghi model vào `models/posture6.joblib` và báo cáo vào `reports/posture6_cv.txt`.
