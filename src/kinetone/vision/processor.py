from __future__ import annotations

from math import hypot
from pathlib import Path

import cv2

from kinetone.core.models import MotionState, clamp

HAND_CONNECTIONS = (
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20), (0, 17),
)
POSE_CONNECTIONS = (
    (11, 12), (11, 13), (13, 15), (12, 14), (14, 16),
    (11, 23), (12, 24), (23, 24),
    (23, 25), (25, 27), (24, 26), (26, 28),
)


class VisionProcessor:
    """MediaPipe Tasks adapter; returns normalized features plus an overlay frame."""

    def __init__(self, hand_model: Path, pose_model: Path, enable_pose: bool = True) -> None:
        self.hand_model = Path(hand_model)
        self.pose_model = Path(pose_model)
        self.enable_pose = enable_pose
        self.hand_landmarker = None
        self.pose_landmarker = None
        self._previous_centers: list[tuple[float, float]] = []
        self._previous_shoulder_center: tuple[float, float] | None = None
        self._last_timestamp_ms = -1
        self._smoothed_speed = 0.0
        self._smoothed_body_energy = 0.0

    def open(self) -> None:
        missing = [str(path) for path in (self.hand_model, self.pose_model if self.enable_pose else None)
                   if path is not None and not path.exists()]
        if missing:
            raise FileNotFoundError(
                "MediaPipe model file(s) missing: " + ", ".join(missing)
                + ". Run: python scripts/download_models.py"
            )

        import mediapipe as mp

        vision = mp.tasks.vision
        base_options = mp.tasks.BaseOptions
        running_mode = vision.RunningMode.VIDEO
        hand_options = vision.HandLandmarkerOptions(
            base_options=base_options(model_asset_path=str(self.hand_model)),
            running_mode=running_mode,
            num_hands=2,
            min_hand_detection_confidence=0.55,
            min_hand_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self.hand_landmarker = vision.HandLandmarker.create_from_options(hand_options)

        if self.enable_pose:
            pose_options = vision.PoseLandmarkerOptions(
                base_options=base_options(model_asset_path=str(self.pose_model)),
                running_mode=running_mode,
                num_poses=1,
                min_pose_detection_confidence=0.5,
                min_pose_presence_confidence=0.5,
                min_tracking_confidence=0.5,
            )
            self.pose_landmarker = vision.PoseLandmarker.create_from_options(pose_options)

    def close(self) -> None:
        for landmarker in (self.hand_landmarker, self.pose_landmarker):
            if landmarker is not None:
                landmarker.close()
        self.hand_landmarker = None
        self.pose_landmarker = None

    def process(self, frame_bgr, timestamp_ms: int) -> tuple[object, MotionState]:
        import mediapipe as mp

        if self.hand_landmarker is None:
            raise RuntimeError("VisionProcessor.open() must be called before process().")
        timestamp_ms = max(timestamp_ms, self._last_timestamp_ms + 1)
        self._last_timestamp_ms = timestamp_ms
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        hand_result = self.hand_landmarker.detect_for_video(mp_image, timestamp_ms)
        pose_result = (
            self.pose_landmarker.detect_for_video(mp_image, timestamp_ms)
            if self.pose_landmarker is not None else None
        )

        hands: list[dict[str, float]] = []
        for landmarks in hand_result.hand_landmarks:
            points = [(float(point.x), float(point.y)) for point in landmarks]
            wrist = points[0]
            palm_width = max(0.035, hypot(points[5][0] - points[17][0], points[5][1] - points[17][1]))
            extension_ratios = [
                hypot(points[tip][0] - wrist[0], points[tip][1] - wrist[1]) / palm_width
                for tip in (8, 12, 16, 20)
            ]
            openness = clamp((sum(extension_ratios) / len(extension_ratios) - 1.15) / 1.25, 0.0, 1.0)
            pinch_ratio = hypot(
                points[4][0] - points[8][0], points[4][1] - points[8][1]
            ) / palm_width
            pinch = clamp(1.0 - pinch_ratio / 0.75, 0.0, 1.0)
            center = ((wrist[0] + points[9][0]) / 2.0, (wrist[1] + points[9][1]) / 2.0)
            hands.append({
                "x": center[0], "y": center[1], "openness": openness,
                "pinch": pinch, "fist": 1.0 - openness,
            })
            self._draw_hand(frame_bgr, points)

        hands.sort(key=lambda item: item["x"])
        centers = [(item["x"], item["y"]) for item in hands]
        speed = 0.0
        if self._previous_centers and centers:
            paired = min(len(self._previous_centers), len(centers))
            distances = [
                hypot(centers[i][0] - self._previous_centers[i][0],
                      centers[i][1] - self._previous_centers[i][1])
                for i in range(paired)
            ]
            speed = clamp((sum(distances) / len(distances)) * 18.0, 0.0, 1.0)
        self._previous_centers = centers
        self._smoothed_speed = self._smoothed_speed * 0.68 + speed * 0.32

        if hands:
            left_x = hands[0]["x"]
            right_x = hands[-1]["x"]
            hand_height = 1.0 - (sum(item["y"] for item in hands) / len(hands))
            openness = sum(item["openness"] for item in hands) / len(hands)
            pinch = max(item["pinch"] for item in hands)
            fist = sum(item["fist"] for item in hands) / len(hands)
            spread = abs(right_x - left_x) if len(hands) > 1 else 0.12
        else:
            left_x = right_x = 0.5
            hand_height, openness, pinch, fist, spread = 0.5, 0.18, 0.0, 0.0, 0.0

        body_energy, body_lean, body_vertical, pose_center = self._pose_metrics(pose_result)
        self._smoothed_body_energy = self._smoothed_body_energy * 0.72 + body_energy * 0.28
        if pose_center:
            self._draw_pose(frame_bgr, pose_result.pose_landmarks[0])

        gesture = self._classify_gesture(hands, self._smoothed_speed, pinch)
        state = MotionState(
            timestamp=timestamp_ms / 1000.0,
            hand_count=len(hands),
            left_x=left_x,
            right_x=right_x,
            hand_spread=spread,
            hand_height=hand_height,
            openness=openness,
            pinch=pinch,
            fist=fist,
            hand_speed=self._smoothed_speed,
            body_energy=self._smoothed_body_energy,
            body_lean=body_lean,
            body_vertical=body_vertical,
            gesture=gesture,
        )
        self._draw_hud(frame_bgr, state)
        return frame_bgr, state

    def _pose_metrics(self, pose_result):
        if not pose_result or not pose_result.pose_landmarks:
            return 0.0, 0.0, 0.5, None
        points = pose_result.pose_landmarks[0]
        # MediaPipe Pose indices: shoulders 11/12, hips 23/24.
        needed = (11, 12, 23, 24)
        if any(getattr(points[index], "visibility", 1.0) < 0.35 for index in needed):
            return 0.0, 0.0, 0.5, None
        shoulder_x = (points[11].x + points[12].x) / 2.0
        shoulder_y = (points[11].y + points[12].y) / 2.0
        hip_x = (points[23].x + points[24].x) / 2.0
        hip_y = (points[23].y + points[24].y) / 2.0
        center = (shoulder_x, shoulder_y)
        travel = 0.0
        if self._previous_shoulder_center:
            travel = hypot(center[0] - self._previous_shoulder_center[0],
                           center[1] - self._previous_shoulder_center[1])
        self._previous_shoulder_center = center
        lean = clamp((shoulder_x - hip_x) * 5.0, -1.0, 1.0)
        energy = clamp(travel * 20.0 + abs(lean) * 0.22, 0.0, 1.0)
        return energy, lean, clamp((shoulder_y + hip_y) / 2.0, 0.0, 1.0), center

    @staticmethod
    def _classify_gesture(hands: list[dict[str, float]], speed: float, pinch: float) -> str:
        if not hands:
            return "SEARCHING"
        if pinch > 0.72:
            return "PINCH / TRIGGER"
        openness = sum(hand["openness"] for hand in hands) / len(hands)
        if openness < 0.22:
            return "CLOSED / LOW"
        if speed > 0.62:
            return "MOTION / RHYTHM"
        if len(hands) == 2 and abs(hands[1]["x"] - hands[0]["x"]) > 0.38:
            return "WIDE / EXPAND"
        if openness > 0.7:
            return "OPEN / BRIGHT"
        return "FLOW / MELODY"

    @staticmethod
    def _draw_hand(frame, points: list[tuple[float, float]]) -> None:
        height, width = frame.shape[:2]
        pixels = [(int(x * width), int(y * height)) for x, y in points]
        for start, end in HAND_CONNECTIONS:
            cv2.line(frame, pixels[start], pixels[end], (190, 90, 255), 2, cv2.LINE_AA)
        for x, y in pixels:
            cv2.circle(frame, (x, y), 4, (255, 245, 255), -1, cv2.LINE_AA)
            cv2.circle(frame, (x, y), 6, (255, 80, 210), 1, cv2.LINE_AA)

    @staticmethod
    def _draw_pose(frame, points) -> None:
        height, width = frame.shape[:2]
        for start, end in POSE_CONNECTIONS:
            a, b = points[start], points[end]
            if min(getattr(a, "visibility", 1.0), getattr(b, "visibility", 1.0)) < 0.35:
                continue
            cv2.line(frame, (int(a.x * width), int(a.y * height)),
                     (int(b.x * width), int(b.y * height)), (70, 220, 210), 2, cv2.LINE_AA)

    @staticmethod
    def _draw_hud(frame, state: MotionState) -> None:
        cv2.rectangle(frame, (14, 14), (280, 82), (14, 18, 32), -1)
        cv2.rectangle(frame, (14, 14), (280, 82), (180, 70, 255), 1)
        cv2.putText(frame, f"TRACKING  {state.hand_count} HAND(S)", (28, 39),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.52, (225, 225, 245), 1, cv2.LINE_AA)
        cv2.putText(frame, state.gesture, (28, 65),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.50, (255, 125, 220), 1, cv2.LINE_AA)
