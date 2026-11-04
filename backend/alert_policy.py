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
        



