from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QMainWindow, QMessageBox, QPushButton, QSizePolicy, QVBoxLayout,
    QWidget,
)

from kinetone.audio.synth import SynthEngine
from kinetone.core.gesture_mapper import GestureMapper
from kinetone.core.models import MotionState, MusicControls
from kinetone.core.recorder import PerformanceRecorder
from kinetone.ui.visualizer import VisualizerWidget
from kinetone.vision.camera_worker import CameraWorker


STYLESHEET = """
QMainWindow, QWidget { background: #080b14; color: #e8f0ff; font-family: 'Segoe UI', 'Arial'; }
QFrame#panel { background: #101626; border: 1px solid #25314b; border-radius: 14px; }
QFrame#subpanel { background: #0b1120; border: 1px solid #1c2941; border-radius: 10px; }
QLabel#brand { color: #f1f6ff; font-size: 25px; font-weight: 800; letter-spacing: 4px; }
QLabel#eyebrow { color: #7a8ba8; font-size: 10px; font-weight: 700; letter-spacing: 2px; }
QLabel#section { color: #dce8ff; font-size: 12px; font-weight: 700; letter-spacing: 1px; }
QLabel#muted { color: #8290aa; font-size: 11px; }
QLabel#metric { color: #66f2e4; font-size: 21px; font-weight: 700; }
QLabel#metric_caption { color: #7787a3; font-size: 9px; font-weight: 700; letter-spacing: 1px; }
QLabel#status { color: #63eadb; font-size: 10px; font-weight: 700; letter-spacing: 1px; }
QPushButton { background: #18243a; border: 1px solid #344462; color: #e7f0ff; padding: 10px 14px; border-radius: 8px; font-weight: 600; }
QPushButton:hover { border: 1px solid #66f2e4; background: #1c2b43; }
QPushButton:pressed { background: #263958; }
QPushButton#primary { background: #6c4cf6; border: 1px solid #8d78ff; color: white; }
QPushButton#primary:hover { background: #8065ff; }
QPushButton#danger { background: #421d3b; border: 1px solid #ad4c98; color: #ffd8f4; }
QComboBox { background: #0b1120; border: 1px solid #344462; border-radius: 7px; padding: 8px; color: #eaf1ff; min-width: 120px; }
QComboBox QAbstractItemView { background: #101626; selection-background-color: #493d91; }
QCheckBox { color: #b8c5dd; spacing: 8px; }
QCheckBox::indicator { width: 15px; height: 15px; }
"""


class MetricTile(QFrame):
    def __init__(self, caption: str, value: str = "—") -> None:
        super().__init__()
        self.setObjectName("subpanel")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(11, 9, 11, 9)
        layout.setSpacing(3)
        self.value_label = QLabel(value)
        self.value_label.setObjectName("metric")
        self.caption_label = QLabel(caption.upper())
        self.caption_label.setObjectName("metric_caption")
        layout.addWidget(self.value_label)
        layout.addWidget(self.caption_label)

    def set_value(self, value: str) -> None:
        self.value_label.setText(value)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("KINETONE — Motion to Music")
        self.setMinimumSize(1120, 720)
        self.resize(1440, 900)
        self.setStyleSheet(STYLESHEET)

        self.audio = SynthEngine()
        self.mapper = GestureMapper()
        self.midi_recorder = PerformanceRecorder()
        self.camera: CameraWorker | None = None
        self.latest_motion = MotionState.idle()
        self.latest_controls = MusicControls()
        self._last_audio = None
        self._camera_is_active = False

        self._build_ui()
        self.audio.set_controls(self.latest_controls)

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(14)

        header = QHBoxLayout()
        brand_stack = QVBoxLayout()
        brand = QLabel("KINETONE")
        brand.setObjectName("brand")
        eyebrow = QLabel("MOTION BECOMES MUSIC  /  INTERACTIVE INSTRUMENT")
        eyebrow.setObjectName("eyebrow")
        brand_stack.addWidget(brand)
        brand_stack.addWidget(eyebrow)
        header.addLayout(brand_stack)
        header.addStretch(1)
        self.status_label = QLabel("SYSTEM READY · CAMERA IDLE")
        self.status_label.setObjectName("status")
        header.addWidget(self.status_label, alignment=Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(header)

        toolbar = QHBoxLayout()
        self.camera_button = QPushButton("◉  START CAMERA")
        self.camera_button.setObjectName("primary")
        self.camera_button.clicked.connect(self.toggle_camera)
        self.audio_button = QPushButton("♫  START AUDIO")
        self.audio_button.clicked.connect(self.toggle_audio)
        self.record_button = QPushButton("●  RECORD PERFORMANCE")
        self.record_button.clicked.connect(self.toggle_recording)
        self.record_button.setEnabled(False)
        self.wav_button = QPushButton("EXPORT WAV")
        self.wav_button.clicked.connect(self.export_wav)
        self.wav_button.setEnabled(False)
        self.midi_button = QPushButton("EXPORT MIDI")
        self.midi_button.clicked.connect(self.export_midi)
        self.midi_button.setEnabled(False)
        for button in (self.camera_button, self.audio_button, self.record_button,
                       self.wav_button, self.midi_button):
            toolbar.addWidget(button)
        toolbar.addStretch(1)
        root.addLayout(toolbar)

        content = QHBoxLayout()
        content.setSpacing(14)
        left_column = QVBoxLayout()
        left_column.setSpacing(14)
        right_column = QVBoxLayout()
        right_column.setSpacing(14)

        camera_panel = QFrame()
        camera_panel.setObjectName("panel")
        camera_layout = QVBoxLayout(camera_panel)
        camera_layout.setContentsMargins(14, 12, 14, 14)
        camera_header = QHBoxLayout()
        camera_title = QLabel("VISION INPUT")
        camera_title.setObjectName("section")
        camera_hint = QLabel("LIVE HAND + BODY TRACKING")
        camera_hint.setObjectName("muted")
        camera_header.addWidget(camera_title)
        camera_header.addStretch(1)
        camera_header.addWidget(camera_hint)
        camera_layout.addLayout(camera_header)
        self.camera_preview = QLabel("CAMERA FEED OFFLINE\n\nStart the camera to begin tracking")
        self.camera_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.camera_preview.setMinimumSize(560, 330)
        self.camera_preview.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.camera_preview.setStyleSheet(
            "background:#050812; border:1px dashed #33405e; border-radius:10px; "
            "color:#62718d; font-size:13px; letter-spacing:1px;"
        )
        camera_layout.addWidget(self.camera_preview, 1)
        left_column.addWidget(camera_panel, 5)

        visual_panel = QFrame()
        visual_panel.setObjectName("panel")
        visual_layout = QVBoxLayout(visual_panel)
        visual_layout.setContentsMargins(14, 11, 14, 12)
        visual_header = QHBoxLayout()
        visual_title = QLabel("SYNTHESIS / LIVE OUTPUT")
        visual_title.setObjectName("section")
        self.note_badge = QLabel("C4")
        self.note_badge.setStyleSheet("color:#ff78d0; font-size:12px; font-weight:800;")
        visual_header.addWidget(visual_title)
        visual_header.addStretch(1)
        visual_header.addWidget(self.note_badge)
        visual_layout.addLayout(visual_header)
        self.visualizer = VisualizerWidget()
        visual_layout.addWidget(self.visualizer)
        left_column.addWidget(visual_panel, 2)

        metrics_panel = QFrame()
        metrics_panel.setObjectName("panel")
        metrics_layout = QVBoxLayout(metrics_panel)
        metrics_layout.setContentsMargins(14, 13, 14, 14)
        metrics_title = QLabel("MOTION TELEMETRY")
        metrics_title.setObjectName("section")
        metrics_layout.addWidget(metrics_title)
        grid = QGridLayout()
        grid.setSpacing(8)
        self.hand_tile = MetricTile("Hands", "0")
        self.pitch_tile = MetricTile("Pitch", "C4")
        self.tempo_tile = MetricTile("Tempo", "92 BPM")
        self.energy_tile = MetricTile("Motion", "0%")
        for index, tile in enumerate((self.hand_tile, self.pitch_tile, self.tempo_tile, self.energy_tile)):
            grid.addWidget(tile, index // 2, index % 2)
        metrics_layout.addLayout(grid)
        self.gesture_label = QLabel("WAITING FOR MOVEMENT")
        self.gesture_label.setObjectName("status")
        self.gesture_label.setWordWrap(True)
        metrics_layout.addWidget(self.gesture_label)
        right_column.addWidget(metrics_panel)

        mode_panel = QFrame()
        mode_panel.setObjectName("panel")
        mode_layout = QVBoxLayout(mode_panel)
        mode_layout.setContentsMargins(14, 13, 14, 14)
        mode_title = QLabel("SOUND ENVIRONMENT")
        mode_title.setObjectName("section")
        mode_layout.addWidget(mode_title)
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["AMBIENT", "CYBERPUNK", "CINEMATIC"])
        self.mode_combo.currentTextChanged.connect(self.change_mode)
        mode_layout.addWidget(self.mode_combo)
        self.body_checkbox = QCheckBox("Enable body movement modulation")
        self.body_checkbox.setChecked(True)
        self.body_checkbox.stateChanged.connect(self.toggle_body_control)
        mode_layout.addWidget(self.body_checkbox)
        mode_copy = QLabel(
            "AMBIENT  ·  evolving pads\nCYBERPUNK  ·  bright electronic pulse\n"
            "CINEMATIC  ·  wide, dramatic harmony"
        )
        mode_copy.setObjectName("muted")
        mode_copy.setWordWrap(True)
        mode_layout.addWidget(mode_copy)
        right_column.addWidget(mode_panel)

        mapping_panel = QFrame()
        mapping_panel.setObjectName("panel")
        mapping_layout = QVBoxLayout(mapping_panel)
        mapping_layout.setContentsMargins(14, 13, 14, 14)
        mapping_title = QLabel("GESTURE MAP")
        mapping_title.setObjectName("section")
        mapping_layout.addWidget(mapping_title)
        mapping_text = QLabel(
            "HAND POSITION  →  PITCH\n"
            "HAND HEIGHT  →  OCTAVE SHIFT\n"
            "PALM OPENNESS  →  BRIGHTNESS + VOLUME\n"
            "HAND SPREAD  →  TEMPO\n"
            "MOVEMENT SPEED  →  RHYTHMIC INTENSITY\n"
            "BODY MOTION  →  ENERGY"
        )
        mapping_text.setObjectName("muted")
        mapping_text.setWordWrap(True)
        mapping_text.setStyleSheet("line-height:1.7;")
        mapping_layout.addWidget(mapping_text)
        right_column.addWidget(mapping_panel)
        right_column.addStretch(1)

        content.addLayout(left_column, 7)
        content.addLayout(right_column, 3)
        root.addLayout(content, 1)

        footer = QHBoxLayout()
        footer_label = QLabel("GENERATIVE AUDIO ENGINE  ·  NO SONG SAMPLES  ·  LOCAL PROCESSING")
        footer_label.setObjectName("eyebrow")
        footer.addWidget(footer_label)
        footer.addStretch(1)
        self.record_status = QLabel("READY TO PERFORM")
        self.record_status.setObjectName("muted")
        footer.addWidget(self.record_status)
        root.addLayout(footer)

    def toggle_camera(self) -> None:
        if self.camera and self.camera.isRunning():
            self.camera.stop()
            self.camera = None
            self._camera_is_active = False
            self.camera_button.setText("◉  START CAMERA")
            self.status_label.setText("SYSTEM READY · CAMERA IDLE")
            self.camera_preview.setPixmap(QPixmap())
            self.camera_preview.setText("CAMERA FEED OFFLINE\n\nStart the camera to begin tracking")
            self.record_button.setEnabled(self.audio.is_running)
            self.update_motion(MotionState.idle())
            return

        self.camera = CameraWorker()
        worker = self.camera
        worker.finished.connect(lambda worker=worker: self.on_camera_finished(worker))
        self.camera.frame_ready.connect(self.update_camera_frame)
        self.camera.motion_ready.connect(self.update_motion)
        self.camera.status_changed.connect(self.status_label.setText)
        self.camera.error_occurred.connect(self.show_camera_error)
        self.camera.start()
        self._camera_is_active = True
        self.camera_button.setText("■  STOP CAMERA")
        self.record_button.setEnabled(self.audio.is_running)

    def toggle_audio(self) -> None:
        if self.audio.is_running:
            if self.midi_recorder.is_recording:
                self.toggle_recording()
            self.audio.stop()
            self.audio_button.setText("♫  START AUDIO")
            self.record_button.setEnabled(False)
            self.status_label.setText("AUDIO ENGINE STOPPED")
            return
        try:
            self.audio.set_controls(self.latest_controls)
            self.audio.start()
            self.audio_button.setText("Ⅱ  STOP AUDIO")
            self.record_button.setEnabled(True)
            self.status_label.setText("AUDIO ENGINE ONLINE")
        except RuntimeError as exc:
            QMessageBox.warning(self, "Audio unavailable", str(exc))

    def toggle_recording(self) -> None:
        if not self.audio.is_running:
            return
        if not self.midi_recorder.is_recording:
            self.audio.start_recording()
            self.midi_recorder.start()
            self.record_button.setText("■  STOP RECORDING")
            self.record_button.setObjectName("danger")
            self.record_button.setStyleSheet("background:#421d3b; border:1px solid #ad4c98; color:#ffd8f4;")
            self.record_status.setText("RECORDING · CAPTURE YOUR MOVEMENT")
            self.wav_button.setEnabled(False)
            self.midi_button.setEnabled(False)
        else:
            self._last_audio = self.audio.stop_recording()
            self.midi_recorder.stop()
            self.record_button.setText("●  RECORD PERFORMANCE")
            self.record_button.setStyleSheet("")
            self.record_status.setText("TAKE CAPTURED · EXPORT WAV / MIDI")
            self.wav_button.setEnabled(self._last_audio is not None and self._last_audio.size > 0)
            self.midi_button.setEnabled(self.midi_recorder.event_count > 0)

    def on_camera_finished(self, worker: CameraWorker) -> None:
        if self.camera is worker:
            self.camera = None
            self.camera_button.setText("◉  START CAMERA")
            self._camera_is_active = False
            self.record_button.setEnabled(self.audio.is_running)
            self.status_label.setText("CAMERA OFFLINE · READY TO RETRY")

    def update_camera_frame(self, image) -> None:
        pixmap = QPixmap.fromImage(image)
        self.camera_preview.setPixmap(
            pixmap.scaled(self.camera_preview.size(), Qt.AspectRatioMode.KeepAspectRatio,
                          Qt.TransformationMode.SmoothTransformation)
        )

    def update_motion(self, motion: MotionState) -> None:
        self.latest_motion = motion
        controls = self.mapper.map(motion)
        self.latest_controls = controls
        self.audio.set_controls(controls)
        if self.midi_recorder.is_recording and motion.hand_count > 0:
            midi_note = self.mapper.midi_number()
            velocity = int(52 + controls.volume / 0.65 * 72)
            self.midi_recorder.add_note(midi_note, max(1, min(127, velocity)))

        self.hand_tile.set_value(str(motion.hand_count))
        self.pitch_tile.set_value(controls.note)
        self.tempo_tile.set_value(f"{controls.bpm:.0f} BPM")
        self.energy_tile.set_value(f"{int(max(motion.hand_speed, motion.body_energy) * 100):d}%")
        self.gesture_label.setText(motion.gesture)
        self.note_badge.setText(controls.note)
        self.visualizer.set_state(motion, controls)

    def change_mode(self, mode: str) -> None:
        self.mapper.set_mode(mode)
        self.update_motion(self.latest_motion)

    def toggle_body_control(self, state: int) -> None:
        self.mapper.body_control_enabled = state == Qt.CheckState.Checked.value
        self.update_motion(self.latest_motion)

    def export_wav(self) -> None:
        if self._last_audio is None or self._last_audio.size == 0:
            return
        filename, _ = QFileDialog.getSaveFileName(self, "Export generated audio", "kinetone-performance.wav",
                                                  "WAV Audio (*.wav)")
        if not filename:
            return
        try:
            saved = self.audio.save_wav(filename, self._last_audio)
            QMessageBox.information(self, "Export complete", f"WAV saved to:\n{saved}")
        except Exception as exc:
            QMessageBox.warning(self, "WAV export failed", str(exc))

    def export_midi(self) -> None:
        filename, _ = QFileDialog.getSaveFileName(self, "Export MIDI performance", "kinetone-performance.mid",
                                                  "MIDI File (*.mid)")
        if not filename:
            return
        try:
            saved = self.midi_recorder.export_midi(filename)
            QMessageBox.information(self, "Export complete", f"MIDI saved to:\n{saved}")
        except Exception as exc:
            QMessageBox.warning(self, "MIDI export failed", str(exc))

    def show_camera_error(self, message: str) -> None:
        self.status_label.setText("CAMERA / TRACKING ERROR")
        self.record_status.setText("CHECK CAMERA + MODEL SETUP")
        QMessageBox.warning(self, "Camera setup", message)

    def closeEvent(self, event) -> None:
        if self.camera and self.camera.isRunning():
            self.camera.stop()
        if self.audio.is_running:
            self.audio.stop()
        event.accept()
