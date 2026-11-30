from __future__ import annotations

from dataclasses import dataclass
from time import monotonic


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, float(value)))


@dataclass(frozen=True, slots=True)
class MotionState:
    """Normalized motion features emitted by the vision pipeline.

    Coordinates and expressive values are normalized to [0, 1] unless noted.
    The dataclass deliberately contains no OpenCV or MediaPipe objects, keeping
    the UI/audio boundary clean and easy to test.
    """

    timestamp: float = 0.0
    hand_count: int = 0
    left_x: float = 0.5
    right_x: float = 0.5
    hand_spread: float = 0.0
    hand_height: float = 0.5
    openness: float = 0.25
    pinch: float = 0.0
    fist: float = 0.0
    hand_speed: float = 0.0
    body_energy: float = 0.0
    body_lean: float = 0.0  # -1 = lean left, +1 = lean right
    body_vertical: float = 0.5
    gesture: str = "WAITING"

    @classmethod
    def idle(cls) -> "MotionState":
        return cls(timestamp=monotonic())


@dataclass(frozen=True, slots=True)
class MusicControls:
    """Safe, bounded parameters consumed by the audio callback."""

    frequency: float = 261.63
    harmony_frequency: float = 329.63
    bass_frequency: float = 130.81
    bpm: float = 92.0
    brightness: float = 0.35
    volume: float = 0.18
    rhythmic_intensity: float = 0.15
    reverb_mix: float = 0.12
    mode: str = "AMBIENT"
    note: str = "C4"

    def bounded(self) -> "MusicControls":
        return MusicControls(
            frequency=clamp(self.frequency, 65.0, 1_200.0),
            harmony_frequency=clamp(self.harmony_frequency, 65.0, 1_500.0),
            bass_frequency=clamp(self.bass_frequency, 32.0, 300.0),
            bpm=clamp(self.bpm, 60.0, 160.0),
            brightness=clamp(self.brightness, 0.0, 1.0),
            volume=clamp(self.volume, 0.0, 0.65),
            rhythmic_intensity=clamp(self.rhythmic_intensity, 0.0, 1.0),
            reverb_mix=clamp(self.reverb_mix, 0.0, 0.45),
            mode=self.mode,
            note=self.note,
        )
