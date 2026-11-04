
from backend.contracts import PostureLabel, PostureResult

class AlertPolicy:
    def __init__(self,time = 3.0,cooldown = 30.0):
        if time <=0:
            raise ValueError("time must be positive")
        if cooldown < 0:
                raise ValueError("cooldown must be positive")

        self.time = time
        self.cooldown = cooldown

        self.bad_start = None
        self.last_time = None

    def update(self, result: PostureResults, now: float) -> bool:

        #Nếu nó không phải là trạng thái BAD thì thôi bỏ qua
        if result.label != PostureLabel.BAD:
            self.reset()
            return False

        #lẦN đầu phát hiện tư thế BAD
        if self.bad_start is None:
             self.bad_start = now
             return False

        #Tính thời gian kéo dài của BAD
        bad_duration = now - self.bad_start

        if bad_duration < self.time:  #nếu chưa đủ để cảnh báo thì thôi
             return False

        #lần đầu cảnh báo
        if self.last_time is None:
             self.last_time = now
             return True

        if self.cooldown ==0:
             return False
        delta_time = now - self.last_time

        if delta_time >= self.cooldown :
             self.last_time = now
             return True

        return False

    def reset(self) -> None:
         self.bad_start = None
         self.last_time = None
        


import time

#hàm ALertPolicy để kiểm soát thời gian để đưa ra cảnh báo
#và kiểm soát thời gian giữa các lần cảnh báo
class AlertPolicy:
    def __init__(self, time = 5.0, cooldown = 30.0):
        #khi người dùng sai tư thế 1 khoảng time thì đưa ra cảnh báo
        # mỗi cảnh báo cách nhau 1 khoảng spacetime
        self.time = time
        self.cooldown = cooldown

        self.start_time = None
        self.last_time = None
    def evaluate(self, bad: bool) -> bool:
        current_time = time.monotonic()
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

    #Hàm để reset lại toàn bộ trạng thái
    def reset(self):
        self.start_time = None
        self.last_time = None

