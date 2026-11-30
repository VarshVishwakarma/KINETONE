from __future__ import annotations

from math import sin, pi

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QLinearGradient
from PySide6.QtWidgets import QWidget

from kinetone.core.models import MotionState, MusicControls


class VisualizerWidget(QWidget):
    """Animated oscilloscope / spectrum panel drawn directly with QPainter."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(190)
        self.setMaximumHeight(230)
        self.motion = MotionState.idle()
        self.controls = MusicControls()
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)

    def set_state(self, motion: MotionState, controls: MusicControls) -> None:
        self.motion = motion
        self.controls = controls
        self.update()

    def _tick(self) -> None:
        self._phase += 0.075 + self.motion.hand_speed * 0.16
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bounds = self.rect()
        painter.fillRect(bounds, QColor("#090d18"))

        # Subtle grid.
        grid_pen = QPen(QColor(30, 43, 65), 1)
        painter.setPen(grid_pen)
        for x in range(0, bounds.width(), 32):
            painter.drawLine(x, 0, x, bounds.height())
        for y in range(0, bounds.height(), 28):
            painter.drawLine(0, y, bounds.width(), y)

        center_y = bounds.height() * 0.53
        amplitude = 18 + self.motion.openness * 27 + self.motion.hand_speed * 22
        path = QPainterPath()
        path.moveTo(0, center_y)
        for x in range(bounds.width() + 1):
            unit = x / max(1, bounds.width())
            envelope = 0.35 + 0.65 * (0.5 + 0.5 * sin(unit * pi * 2.0 + self._phase * 0.35))
            y = center_y + sin(unit * 22.0 + self._phase) * amplitude * envelope
            y += sin(unit * 47.0 - self._phase * 0.7) * amplitude * 0.16
            path.lineTo(x, y)
        gradient = QLinearGradient(0, center_y - 50, bounds.width(), center_y + 50)
        gradient.setColorAt(0.0, QColor("#56f5e8"))
        gradient.setColorAt(0.55, QColor("#8e71ff"))
        gradient.setColorAt(1.0, QColor("#ff58cb"))
        painter.setPen(QPen(gradient, 2.2))
        painter.drawPath(path)

        # Spectrum bars respond to the movement-derived intensity.
        intensity = self.controls.rhythmic_intensity
        bar_count = 48
        baseline = bounds.height() - 10
        available = bounds.height() * 0.25
        for index in range(bar_count):
            wave = abs(sin(index * 0.47 + self._phase * 0.8))
            harmonic = abs(sin(index * 0.17 - self._phase * 0.3))
            height = 3 + available * (0.15 + wave * 0.45 + harmonic * 0.30) * (0.25 + intensity)
            x = 8 + index * (bounds.width() - 16) / bar_count
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(80 + int(wave * 75), 105 + int(harmonic * 65), 220 + int(wave * 25), 180))
            painter.drawRoundedRect(int(x), int(baseline - height), 4, int(height), 2, 2)

        painter.setPen(QColor("#8b9bb7"))
        painter.drawText(14, 20, "LIVE SIGNAL  /  PROCEDURAL AUDIO")
        painter.setPen(QColor("#e9f5ff"))
        painter.drawText(bounds.width() - 95, 20, self.controls.note)
        painter.end()
