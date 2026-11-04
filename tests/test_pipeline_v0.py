import unittest
import numpy as np
from backend.contracts import Landmark, PoseLandmarks, PostureLabel
from computer_vision.cv_pipeline import CVPipeline
from AI_ML.model_service import RuleBasedPostureClassifier
from posture_pipeline import PosturePipeline

class FakeExtractor:
    def __init__(self, pose): self.pose = pose
    def extract(self, rgb): return self.pose, None
    def close(self): pass

class PipelineTests(unittest.TestCase):
    def setUp(self): self.frame = np.zeros((480, 640, 3), dtype=np.uint8)
    def test_unknown_when_no_person(self):
        p = PosturePipeline(CVPipeline(extractor=FakeExtractor(None)), RuleBasedPostureClassifier())
        self.assertEqual(p.process(self.frame).label, PostureLabel.UNKNOWN)
    def test_good_level_head_shoulders(self):
        pose = PoseLandmarks(left_eye=Landmark(.4,.25,1), right_eye=Landmark(.6,.25,1),
                             left_shoulder=Landmark(.3,.55,1), right_shoulder=Landmark(.7,.55,1))
        p = PosturePipeline(CVPipeline(extractor=FakeExtractor(pose)))
        self.assertEqual(p.process(self.frame).label, PostureLabel.GOOD)
    def test_bad_tilted_head(self):
        pose = PoseLandmarks(left_eye=Landmark(.4,.25,1), right_eye=Landmark(.6,.35,1),
                             left_shoulder=Landmark(.3,.55,1), right_shoulder=Landmark(.7,.55,1))
        p = PosturePipeline(CVPipeline(extractor=FakeExtractor(pose)))
        self.assertEqual(p.process(self.frame).label, PostureLabel.BAD)

if __name__ == '__main__': unittest.main()
