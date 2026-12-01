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

        self.unknown_since = None
        self.unknown_grace = 1.0
    def evaluate(self, bad: bool, now :float | None = None) -> bool:
        current_time = time.monotonic() if now is None else now
        #Nếu ko sai thì thôi dừng, reset bộ đếm
        if not bad:
            self.start_time = None
            self.unknown_since = None
            return False
        
        if self.unknown_since is not None:
            unknown_duration =  current_time - self.unknown_since
            if unknown_duration >= self.unknown_grace:
                self.start_time = None
            elif self.start_time is not None:
                self.start_time += unknown_duration
            self.unknown_since = None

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
    def mark_unknown(self, now: float | None = None) -> bool:
        current_time = time.monotonic() if now is None else now

        if self.start_time is None:
            return False

        if self.unknown_since is None:
            self.unknown_since = current_time

        if current_time - self.unknown_since >= self.unknown_grace:
            self.start_time = None
            self.unknown_since = None

        return False

    def update(self, result: PostureResult, now: float | None = None)-> bool:
        if result.label == PostureLabel.UNKNOWN:
            return self.mark_unknown(now)
        bad = result.label == PostureLabel.BAD
        return self.evaluate(bad, now = now)

    
    #Hàm để reset lại toàn bộ trạng thái
    def reset(self):
        self.start_time = None
        self.last_time = None
        self.unknown_since = None
