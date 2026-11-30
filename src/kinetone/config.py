from __future__ import annotations

from pathlib import Path

APP_NAME = "KINETONE"
SAMPLE_RATE = 44_100
AUDIO_CHANNELS = 2
CAMERA_INDEX = 0
CAMERA_WIDTH = 960
CAMERA_HEIGHT = 540
CAMERA_FPS = 30

PACKAGE_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_ROOT.parents[1]
MODEL_DIR = PROJECT_ROOT / "assets" / "models"
HAND_MODEL_PATH = MODEL_DIR / "hand_landmarker.task"
POSE_MODEL_PATH = MODEL_DIR / "pose_landmarker_lite.task"

# Keep the interface readable on ordinary laptop screens.
WINDOW_MIN_WIDTH = 1120
WINDOW_MIN_HEIGHT = 720
