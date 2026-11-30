# KINETONE

**Turn movement into music.** KINETONE is a local-first desktop instrument that uses computer vision to translate hand gestures and body movement into a live, procedurally synthesized soundtrack.

> Current release: **0.1.0 — runnable MVP**. This is a working foundation, not a finished commercial instrument. Hardware-specific camera, audio-device and latency behavior still needs testing on the target machine.

## What it does

- Tracks up to two hands with MediaPipe Hand Landmarker.
- Tracks upper-body pose with MediaPipe Pose Landmarker Lite.
- Maps hand position to pitch, height to octave movement, palm openness to brightness/volume, hand spread to tempo, and motion energy to rhythmic intensity.
- Generates original tones at runtime with oscillators, harmonic layers, synthesized kick/tick transients and a lightweight delay effect.
- Provides Ambient, Cyberpunk and Cinematic sound environments.
- Records a performance to WAV and exports gesture-derived notes to MIDI.
- Runs locally; camera frames are not uploaded by the app.

## Architecture

```text
┌───────────────────────────────────────────────────────────┐
│                    PySide6 Desktop UI                      │
│  Camera preview · motion telemetry · modes · record/export │
└───────────────────────┬───────────────────────────────────┘
                        │ Qt signals / typed domain objects
          ┌─────────────┴──────────────┐
          ▼                            ▼
┌─────────────────────┐      ┌─────────────────────────┐
│   Vision Pipeline   │      │   Gesture Mapper        │
│ OpenCV camera loop  │─────▶│ MotionState → Controls  │
│ MediaPipe Hands     │      │ pentatonic note mapping │
│ MediaPipe Pose      │      └────────────┬────────────┘
└─────────────────────┘                   │
                                          ▼
                              ┌─────────────────────────┐
                              │      Audio Engine       │
                              │ sounddevice callback    │
                              │ procedural DSP synth    │
                              │ delay / recording       │
                              └────────────┬────────────┘
                                           │
                           ┌───────────────┴───────────────┐
                           ▼                               ▼
                    WAV renderer                    MIDI recorder
```

### Module boundaries

| Module | Responsibility |
|---|---|
| `vision/camera_worker.py` | Owns camera capture in a worker thread; emits frames and motion state to Qt. |
| `vision/processor.py` | Runs MediaPipe Tasks, draws landmarks, derives normalized hand/body features. |
| `core/models.py` | Framework-independent `MotionState` and `MusicControls` data contracts. |
| `core/gesture_mapper.py` | Converts normalized motion to musical controls and scale notes. |
| `audio/synth.py` | Real-time procedural synthesis, delay, audio streaming and WAV output. |
| `core/recorder.py` | Converts detected note changes into MIDI events. |
| `ui/` | PySide6 desktop UI and custom QPainter visualizer. |

## Project tree

```text
kinetone/
├── assets/
│   └── models/                 # downloaded .task models (not committed)
├── scripts/
│   ├── download_models.py
│   └── doctor.py
├── src/kinetone/
│   ├── audio/synth.py
│   ├── core/
│   │   ├── gesture_mapper.py
│   │   ├── models.py
│   │   └── recorder.py
│   ├── ui/
│   │   ├── main_window.py
│   │   └── visualizer.py
│   ├── vision/
│   │   ├── camera_worker.py
│   │   └── processor.py
│   ├── app.py
│   ├── config.py
│   └── __main__.py
├── tests/
├── requirements.txt
├── pyproject.toml
├── setup_windows.ps1
└── run_windows.bat
```

## Windows setup (recommended)

Use **64-bit Python 3.11**. Python 3.12 may also work depending on the available MediaPipe wheel for your platform.

1. Extract/clone the repository and open PowerShell in the project folder.
2. Run the setup script:

   ```powershell
   Set-ExecutionPolicy -Scope Process Bypass
   .\setup_windows.ps1
   ```

3. Launch the desktop app:

   ```powershell
   .\.venv\Scripts\python.exe -m kinetone
   ```

   Or double-click `run_windows.bat`.

The setup script installs Python packages and downloads the two MediaPipe task models into `assets/models/`. The `.task` files are intentionally excluded from Git so the repository stays lightweight; the downloader fetches them from Google's public MediaPipe model storage.

### Manual setup

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python scripts/download_models.py
python scripts/doctor.py
python -m kinetone
```

## First performance

1. Connect headphones or speakers. Start with a low system volume.
2. Click **START CAMERA** and allow camera access.
3. Click **START AUDIO**.
4. Hold your hands in view, roughly chest-to-head height, with even lighting.
5. Move one hand horizontally to explore the pitch scale. Raise/lower it for pitch movement.
6. Open the palms to brighten/lift the sound. Spread both hands to increase tempo.
7. Move your upper body to add rhythmic energy. The body-control checkbox can disable this layer.
8. Click **RECORD PERFORMANCE**, perform, then stop. Export WAV and/or MIDI.

## Gesture mapping

| Input | Musical parameter |
|---|---|
| Average horizontal hand position | Selects a note in a C-pentatonic scale |
| Hand height | Transposes the note over a small range |
| Palm openness | Controls brightness and volume |
| Closed fist | Reduces volume |
| Distance between hands | Raises/lowers tempo |
| Hand movement speed | Adds rhythmic intensity |
| Pinch gesture | Adds a small accent/intensity contribution |
| Upper-body movement/lean | Adds performance energy |

The mapping is intentionally bounded to keep sudden movements from creating extreme frequencies, volumes or tempos.

## Audio and originality

KINETONE does **not** use songs, loops, commercial recordings or sampled music. The synth generates audio from mathematical oscillators and envelopes at runtime. The WAV export is a recording of the user's KINETONE performance. The MIDI export contains the note events derived from motion.

The app itself contains no music library. For public release, keep the code license and the model/framework notices separate: third-party libraries and MediaPipe model assets retain their own licenses and terms. Model files are downloaded from Google's MediaPipe model storage at setup time.

## Tests and quality checks

```powershell
python -m pip install -e ".[dev]"
python -m pytest
python scripts/doctor.py
```

The unit tests cover bounded motion-to-music mapping and the core data contracts. Real-time camera/audio testing must be done on a machine with a webcam and a working output device.

## Known MVP limitations

- Gesture-to-note mapping is monophonic in the MIDI export. The live synthesizer adds harmony and bass layers.
- The current body controller uses upper-body pose movement and lean as a general energy control; it is not a full dance classifier.
- The delay effect is intentionally lightweight. A future audio pass can add proper stereo reverb, filters, per-voice envelopes and latency profiling.
- The MVP assumes a default webcam and default audio output device. Device selectors and calibration are planned next.
- MediaPipe model initialization and camera FPS vary by hardware; there is no guaranteed real-time FPS/latency figure yet.

## Roadmap

**0.2 — Performance quality:** device selectors, camera calibration, smoothing/dead-zones, note quantization, true beat-synced note triggering, audio latency/FPS telemetry.

**0.3 — Instrument design:** polyphonic voice allocation, scale/key selector, chord progressions, mode-specific synthesis, MIDI clock and richer effects.

**0.4 — Performance mode:** gesture recording/playback, preset scenes, customizable gesture mapping, audio-reactive particle renderer and a polished full-screen stage view.

**1.0 — Release readiness:** installer, cross-platform packaging, crash handling, accessibility pass, benchmark suite and reproducible demo workflow.

## References

- [MediaPipe Hand Landmarker — Python video workflow](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker)
- [MediaPipe Pose Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker)
- [Qt for Python: QThread](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QThread.html)
- [python-sounddevice: callback streams](https://python-sounddevice.readthedocs.io/en/latest/)
