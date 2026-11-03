from AI_ML.model_service import RuleBasedPostureClassifier
from computer_vision.cv_pipeline import CVPipeline

class PosturePipeline:
    def __init__(self, cv_pipeline=None, classifier=None):
        self.cv_pipeline = cv_pipeline if cv_pipeline is not None else CVPipeline()
        self.classifier = classifier if classifier is not None else RuleBasedPostureClassifier()

    def process(self, frame):
        packet = self.cv_pipeline.process(frame)
        return self.classifier.analyze(packet)

    def close(self):
        self.cv_pipeline.close()
