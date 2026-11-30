from __future__ import annotations

import sys
from time import monotonic, sleep

import cv2
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from kinetone.config import (
    CAMERA_FPS, CAMERA_HEIGHT, CAMERA_INDEX, CAMERA_WIDTH,
    HAND_MODEL_PATH, POSE_MODEL_PATH,
)
from kinetone.core.models import MotionState
from kinetone.vision.processor import VisionProcessor


class CameraWorker(QThread):
    frame_ready = Signal(QImage)
    motion_ready = Signal(object)
    status_changed = Signal(str)
    error_occurred = Signal(str)

    def __init__(self, camera_index: int = CAMERA_INDEX, parent=None) -> None:
        super().__init__(parent)
        self.camera_index = camera_index
        self._running = True
        self.processor = VisionProcessor(HAND_MODEL_PATH, POSE_MODEL_PATH, enable_pose=True)

    def stop(self) -> None:
        self._running = False
        self.wait()

    def run(self) -> None:
        capture = None
        try:
            self.processor.open()
            backend = cv2.CAP_DSHOW if sys.platform.startswith("win") else cv2.CAP_ANY
            capture = cv2.VideoCapture(self.camera_index, backend)
            capture.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
            capture.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)
            capture.set(cv2.CAP_PROP_FPS, CAMERA_FPS)
            if not capture.isOpened():
                raise RuntimeError(
                    f"Could not open webcam {self.camera_index}. Close other camera apps or try another index."
                )
            self.status_changed.emit("CAMERA ONLINE · TRACKING ACTIVE")
            started = monotonic()
            frame_interval = 1.0 / CAMERA_FPS
            while self._running:
                loop_started = monotonic()
                ok, frame = capture.read()
                if not ok:
                    self.error_occurred.emit("Webcam frame could not be read. Check the camera connection.")
                    break
                frame = cv2.flip(frame, 1)
                timestamp_ms = int((monotonic() - started) * 1000)
                annotated, motion = self.processor.process(frame, timestamp_ms)
                rgb = cv2.cvtColor(annotated, cv2.COLOR_BGR2RGB)
                height, width, channels = rgb.shape
                image = QImage(rgb.data, width, height, channels * width, QImage.Format.Format_RGB888).copy()
                self.frame_ready.emit(image)
                self.motion_ready.emit(motion)
                # Cap the pipeline so a very fast camera does not monopolize a CPU core.
                remaining = frame_interval - (monotonic() - loop_started)
                if remaining > 0:
                    sleep(remaining)
        except Exception as exc:
            self.error_occurred.emit(str(exc))
            self.status_changed.emit("CAMERA OFFLINE")
        finally:
            if capture is not None:
                capture.release()
            self.processor.close()
            self.status_changed.emit("CAMERA STOPPED")
