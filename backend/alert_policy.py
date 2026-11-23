from backend.contracts import PostureLabel, PostureResult
import time

#hàm ALertPolicy để kiểm soát thời gian để đưa ra cảnh báo
#và kiểm soát thời gian giữa các lần cảnh báo
class AlertPolicy:
    def __init__(self, time:float, cooldown:float):
        #khi người dùng sai tư thế 1 khoảng time thì đưa ra cảnh báo
        # mỗi cảnh báo cách nhau 1 khoảng spacetime
        self.time = time
        self.cooldown = cooldown

        self.start_time = None
        self.last_time = None
    def evaluate(self, bad: bool, now :float | None = None) -> bool:
        current_time = time.monotonic() if now is None else now
        #Nếu ko sai thì thôi dừng, reset bộ đếm
        if not bad:
            self.start_time = None
            return False
        
        if self.start_time is None:
            self.start_time = current_time
            return False
        
        #tính thời gian đã ngồi sai tư thế liên tục
        lasting_time = current_time -self.start_time

        #kiểm tra xem đã vượt ngưỡng chưa
        check = (
            float("inf")
            if self.last_time is None
            else current_time - self.last_time)
        if lasting_time >= self.time and check >=self.cooldown:
            self.last_time = current_time
            return True

        return False
    
    def update(self, result: PostureResult, now: float = None) -> bool:
        # UNKNOWN không được coi là ngồi sai
        bad = result.label == PostureLabel.BAD

        # Sử dụng logic cảnh báo đã có
        return self.evaluate(bad, now = now)
    
    #Hàm để reset lại toàn bộ trạng thái
    def reset(self):
        self.start_time = None
        self.last_time = None

