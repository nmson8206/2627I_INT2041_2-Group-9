import time
from backend.contracts import FramePacket
from computer_vision.frame_preprocessor import FramePreprocessor
from computer_vision.pose_landmark_extractor import PoseLandmarkExtractor

class CVPipeline:
    def __init__(self, extractor=None, preprocessor=None):
        self.extractor = extractor if extractor is not None else PoseLandmarkExtractor()
        self.preprocessor = preprocessor if preprocessor is not None else FramePreprocessor()
        self._frame_id = 0

    def process(self, frame):
        bgr = self.preprocessor.preprocess(frame)
        rgb = self.preprocessor.to_rgb(bgr)
        named, raw = self.extractor.extract(rgb)
        self._frame_id += 1
        return FramePacket(self._frame_id, time.monotonic(), bgr, named, raw)

    def close(self):
        if hasattr(self.extractor, 'close'):
            self.extractor.close()
