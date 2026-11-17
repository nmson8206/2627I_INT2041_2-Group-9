#chịu trách nhiệm chạy toàn bộ quá trình theo dõi
#app_controller ra lệnh xem khi nào dừng hoặc tiếp tục > monitor
#monitor kiểu kiểu như game manager trong arkanoid năm 2
import time

from computer_vision.camera_manager import CameraManager
from backend.alert_policy import AlertPolicy


from computer_vision.camera_manager import CameraManager
from threading import Event
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

class MonitorWorker(QThread):
    #cho Camera
    camera_opened = Signal()
    frame_ready = Signal(QImage)
    error_occurred = Signal(str)


    #cho điều phối kết quả
    posture_ready = Signal(object) 


    alert_triggered = Signal(str)

    def __init__(self,
                 camera_index: int = 0,
                 target_fps: float = 30,
                 parent=None,
                 cv_pipeline = None,
                 ai_engine = None,
                 
                 #set tạm 2 giá trị này để test chức năng cho dễ
                 w_time:float = 2.0,
                 cooldown_s: float = 5.0) -> None:
        super().__init__(parent)

        if target_fps <= 0:
            raise ValueError("target_fps must be a positive integer")

        #khởi tạo các giá trị
        self.camera_index = camera_index
        self.frame_interval = 1.0/target_fps
        self.stop_event = Event()
        self.cv_pipeline = cv_pipeline
        self.ai_engine = ai_engine
        self.alert_policy = AlertPolicy(time = w_time, cooldown = cooldown_s)
    #nếu app_controller báo dừng thì dừng
    def stop(self) -> None:
        self.stop_event.set()

    #app báo chạy thì...
    def run(self) -> None:
        #reset lại camera tránh bị khởi tạo trước đó rồi
        camera = None
        self.alert_policy.reset()
        try:
            #khởi tạo camera
            camera = CameraManager(self.camera_index)

            #không mở được cam thì hú cho dev để sửa
            if not camera.open():
                if not self.stop_event.is_set():
                    self.error_occurred.emit(f"Không mở được camera {self.camera_index}. Kiểm tra quyền truy cập hoặc đóng ứng dụng khác đang dùng camera.")
                return
            
            #đang chạy mà ng dùng bấm dừng thì dừng
            if self.stop_event.is_set():
                return
            self.camera_opened.emit()
            consecutive_failures = 0

            #vòng lặp nếu k bấm dừng thì:
            while not self.stop_event.is_set():
                frame_started = time.monotonic()
                success, frame = camera.read()
                if self.stop_event.is_set():
                    break

                #nếu nhận ảnh fail hoặc ko có ảnh thì:
                if not success or frame is None:
                    #ghi sổ
                    consecutive_failures += 1
                    self.alert_policy.evaluate(False)
                    #sai nhiều quá thì mách dev
                    if consecutive_failures >= 10:
                        self.error_occurred.emit("Mất hình ảnh camera. Kiểm tra kết nối và thử bắt đầu lại.")
                        break
                else:
                    consecutive_failures = 0
                    
                    height, width = frame.shape[:2]
                    image = QImage(
                        frame.data,
                        width,
                        height,
                        frame.strides[0],
                        QImage.Format.Format_BGR888,
                    ).copy()

                    self.frame_ready.emit(image)
                    #xử lí CV và AI
                    #cv pipeline xử lí các điểm trên ảnh
                    #ai engine đoán xem người đó ngồi đúng tư thế chưa
                    
                    if self.cv_pipeline is not None and self.ai_engine is not None:
                        packet = self.cv_pipeline.process(frame)
                        if self.stop_event.is_set():
                            break
                        result = self.ai_engine.analyze(packet)
                        if self.stop_event.is_set():
                            break
                        # 3. Gửi kết qua AI ve Controller
                        self.posture_ready.emit(result)

                        #in tạm ra cảnh báo này để test chức năng trước
                        if self.alert_policy.update(result):
                            hint = (result.message if result.posture_type
                                    else "Hãy kiểm tra lại vị trí đầu và vai.")
                            mess = (
                                "Tư thế cần điều chỉnh đã kéo dài "
                                f"{self.alert_policy.time:g} giây. {hint}"
                            )
                            self.alert_triggered.emit(mess)

                elapsed = time.monotonic() - frame_started
                remaining = max(0.0, self.frame_interval - elapsed)

                if self.stop_event.wait(remaining):
                    break

        except Exception as error:
            if not self.stop_event.is_set():
                self.error_occurred.emit(str(error))

        finally:
            if camera is not None:
                try:
                    camera.release()
                except Exception as error:
                    self.error_occurred.emit(
                        f"Failed to release camera: {error}"
                    )
