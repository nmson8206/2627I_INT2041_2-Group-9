import cv2
import numpy as np

class FramePreprocessor:
    def preprocess(self, frame: np.ndarray) -> np.ndarray:
        if frame is None or frame.ndim != 3 or frame.shape[2] != 3 or frame.size == 0:
            raise ValueError("Expected a nonempty BGR frame")
        return frame

    def to_rgb(self, frame: np.ndarray) -> np.ndarray:
        return cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
