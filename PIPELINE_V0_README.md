# PostureAI V0 — Headless pipeline

This is a **rule-based prototype**, not a trained posture ML model or clinical ergonomic assessment.

## What changed
- Kept existing `PoseLandmarks` with 8 named points for backward compatibility.
- Added optional `FramePacket.raw_landmarks` (33 MediaPipe points, x/y/visibility) for future ML work.
- Implemented `FramePreprocessor`, `PoseLandmarkExtractor`, `CVPipeline`, rule-based `ModelService`, `PosturePipeline` and terminal runner.
- No UI/SQLite changes; no existing `MonitorWorker` wiring yet.

## Run (Windows PowerShell, project root)

```powershell
python -m pip install numpy==1.26.4 opencv-python==4.11.0.86 mediapipe==0.10.21
python -m unittest tests.test_pipeline_v0
python run_pipeline_v0.py --camera 0 --seconds 30
```

If `tests` is not a package on your machine, run `python -m unittest discover -s tests -p test_pipeline_v0.py`.

The test uses a fake extractor, so it does not need a webcam or MediaPipe. The live demo needs both.

## Limitations
- BAD means **visible head/shoulder tilt** over illustrative thresholds, not medical 'bad posture'.
- No forward-head/slouch detection, no trained classifier, no temporal smoothing.
- Visibility values are MediaPipe landmark visibility, not classifier probabilities.
- Existing geometric ML feature builder expects 33 points **including z**, whereas V0 raw landmarks only contain x/y/visibility. The ML interface must be reconciled before using that feature builder.
- MediaPipe API compatibility depends on the installed version; the target here is `mediapipe==0.10.21`.
