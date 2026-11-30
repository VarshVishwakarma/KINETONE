from __future__ import annotations

import threading
import wave
from pathlib import Path

import numpy as np

from kinetone.config import AUDIO_CHANNELS, SAMPLE_RATE
from kinetone.core.models import MusicControls


class SynthEngine:
    """Small procedural synthesizer backed by a PortAudio callback.

    Every audible tone is generated mathematically at runtime. No bundled songs,
    sound packs, loops, or third-party recordings are used.
    """

    def __init__(self, sample_rate: int = SAMPLE_RATE) -> None:
        self.sample_rate = sample_rate
        self._lock = threading.Lock()
        self._controls = MusicControls()
        self._stream = None
        self._sample_cursor = 0
        self._phase_lead = 0.0
        self._phase_harmony = 0.0
        self._phase_bass = 0.0
        self._phase_kick = 0.0
        self._smoothed_volume = 0.0
        self._delay_size = int(sample_rate * 0.17)
        self._delay_left = np.zeros(self._delay_size, dtype=np.float32)
        self._delay_right = np.zeros(self._delay_size, dtype=np.float32)
        self._delay_pos = 0
        self._recording = False
        self._recorded_chunks: list[np.ndarray] = []
        self._recorded_frames = 0
        self._max_recording_frames = sample_rate * 60 * 8
        self.last_error: str | None = None

    @property
    def is_running(self) -> bool:
        return self._stream is not None

    def set_controls(self, controls: MusicControls) -> None:
        bounded = controls.bounded()
        with self._lock:
            self._controls = bounded

    def start(self) -> None:
        if self._stream is not None:
            return
        try:
            import sounddevice as sd

            self._stream = sd.OutputStream(
                samplerate=self.sample_rate,
                channels=AUDIO_CHANNELS,
                dtype="float32",
                blocksize=256,
                latency="low",
                callback=self._audio_callback,
            )
            self._stream.start()
            self.last_error = None
        except Exception as exc:  # PortAudio device errors vary by operating system.
            self._stream = None
            self.last_error = str(exc)
            raise RuntimeError(
                "Could not start audio output. Check your speakers/audio device and "
                f"PortAudio installation. Details: {exc}"
            ) from exc

    def stop(self) -> None:
        stream, self._stream = self._stream, None
        if stream is not None:
            try:
                stream.stop()
            finally:
                stream.close()

    def start_recording(self) -> None:
        with self._lock:
            self._recorded_chunks = []
            self._recorded_frames = 0
            self._recording = True

    def stop_recording(self) -> np.ndarray:
        with self._lock:
            self._recording = False
            chunks = self._recorded_chunks[:]
            self._recorded_chunks.clear()
            self._recorded_frames = 0
        if not chunks:
            return np.empty((0, AUDIO_CHANNELS), dtype=np.float32)
        return np.concatenate(chunks, axis=0)

    def save_wav(self, path: str | Path, audio: np.ndarray | None = None) -> Path:
        path = Path(path)
        if audio is None:
            audio = self.stop_recording()
        if audio.size == 0:
            raise ValueError("There is no recorded audio to export yet.")
        path.parent.mkdir(parents=True, exist_ok=True)
        pcm = np.clip(audio, -1.0, 1.0)
        pcm = (pcm * 32767.0).astype("<i2", copy=False)
        with wave.open(str(path), "wb") as wav_file:
            wav_file.setnchannels(AUDIO_CHANNELS)
            wav_file.setsampwidth(2)
            wav_file.setframerate(self.sample_rate)
            wav_file.writeframes(pcm.tobytes())
        return path

    def _audio_callback(self, outdata, frames, _time_info, status) -> None:
        del status  # Audio underruns are surfaced by PortAudio; callback must stay lean.
        with self._lock:
            controls = self._controls
            recording = self._recording and self._recorded_frames < self._max_recording_frames

        index = np.arange(frames, dtype=np.float64)
        phase_step = (2.0 * np.pi) / self.sample_rate
        lead_phase = self._phase_lead + phase_step * controls.frequency * index
        harmony_phase = self._phase_harmony + phase_step * controls.harmony_frequency * index
        bass_phase = self._phase_bass + phase_step * controls.bass_frequency * index

        brightness = controls.brightness
        lead = (
            np.sin(lead_phase) * 0.68
            + np.sin(2.0 * lead_phase) * (0.10 + brightness * 0.12)
            + np.sin(3.0 * lead_phase) * (brightness * 0.055)
        )
        pad = (
            np.sin(harmony_phase) * 0.22
            + np.sin(harmony_phase * 0.5) * 0.08
            + np.sin(harmony_phase * 1.004) * 0.07
        )
        bass = np.sin(bass_phase) * 0.25

        bpm = controls.bpm
        beat_position = ((self._sample_cursor + index) * bpm / (60.0 * self.sample_rate)) % 1.0
        kick_envelope = np.exp(-beat_position * 22.0)
        kick_phase = self._phase_kick + phase_step * (48.0 + 26.0 * kick_envelope) * index
        kick = np.sin(kick_phase) * kick_envelope * controls.rhythmic_intensity * 0.20
        # A short, synthesized high tone supplies a restrained off-beat tick.
        half_beat = ((self._sample_cursor + index) * bpm / (30.0 * self.sample_rate)) % 1.0
        tick_envelope = np.exp(-half_beat * 65.0)
        tick = np.sin(phase_step * 1_850.0 * (self._sample_cursor + index))
        tick *= tick_envelope * controls.rhythmic_intensity * 0.018

        dry = lead * 0.56 + pad + bass + kick + tick
        target_volume = controls.volume
        volume_curve = np.linspace(self._smoothed_volume, target_volume, frames, dtype=np.float32)
        dry = dry.astype(np.float32) * volume_curve
        self._smoothed_volume = float(target_volume)

        # A lightweight stereo cross-delay adds space without sample libraries.
        delay_indices = (self._delay_pos + np.arange(frames)) % self._delay_size
        delayed_left = self._delay_left[delay_indices].copy()
        delayed_right = self._delay_right[delay_indices].copy()
        mix = controls.reverb_mix
        left = dry + delayed_right * mix
        right = dry * 0.92 + delayed_left * mix
        feedback = 0.34
        self._delay_left[delay_indices] = dry + delayed_right * feedback
        self._delay_right[delay_indices] = dry * 0.92 + delayed_left * feedback
        self._delay_pos = int((self._delay_pos + frames) % self._delay_size)

        output = np.column_stack((left, right))
        np.clip(output, -0.92, 0.92, out=output)
        outdata[:] = output.astype(np.float32, copy=False)

        self._phase_lead = float((lead_phase[-1] + phase_step * controls.frequency) % (2.0 * np.pi))
        self._phase_harmony = float(
            (harmony_phase[-1] + phase_step * controls.harmony_frequency) % (2.0 * np.pi)
        )
        self._phase_bass = float((bass_phase[-1] + phase_step * controls.bass_frequency) % (2.0 * np.pi))
        self._phase_kick = float((kick_phase[-1] + phase_step * 48.0) % (2.0 * np.pi))
        self._sample_cursor += frames

        if recording:
            with self._lock:
                remaining = self._max_recording_frames - self._recorded_frames
                chunk = output[:remaining].copy()
                if chunk.size:
                    self._recorded_chunks.append(chunk)
                    self._recorded_frames += len(chunk)
