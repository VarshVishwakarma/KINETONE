from __future__ import annotations

from dataclasses import dataclass
from kinetone.core.models import MotionState, MusicControls, clamp

# A pentatonic scale keeps expressive, continuous gestures musical.
SCALE_SEMITONES = (0, 2, 4, 7, 9, 12, 14, 16, 19, 21, 24)
NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


@dataclass(slots=True)
class GestureMapper:
    mode: str = "AMBIENT"
    body_control_enabled: bool = True
    _last_note: str = "C4"
    _last_motion: MotionState | None = None

    def set_mode(self, mode: str) -> None:
        if mode not in {"AMBIENT", "CYBERPUNK", "CINEMATIC"}:
            raise ValueError(f"Unsupported sound mode: {mode}")
        self.mode = mode

    @staticmethod
    def _midi_to_hz(midi_note: int) -> float:
        return 440.0 * (2.0 ** ((midi_note - 69) / 12.0))

    @staticmethod
    def _note_label(midi_note: int) -> str:
        return f"{NOTE_NAMES[midi_note % 12]}{midi_note // 12 - 1}"

    def map(self, motion: MotionState) -> MusicControls:
        # The dominant hand position selects a note from a two-octave C pentatonic scale.
        x = clamp((motion.left_x + motion.right_x) / 2.0, 0.0, 1.0)
        index = min(len(SCALE_SEMITONES) - 1, int(x * len(SCALE_SEMITONES)))
        base_midi = 60 + SCALE_SEMITONES[index]

        # Height gently moves the selected pitch by an octave range.
        height_shift = int(round((clamp(motion.hand_height, 0.0, 1.0) - 0.5) * 12.0))
        midi_note = max(48, min(88, base_midi + height_shift))
        note_hz = self._midi_to_hz(midi_note)

        # Separate musical characters; all source tones are oscillator-generated.
        if self.mode == "CYBERPUNK":
            harmony_midi = midi_note + 7
            bpm_base, brightness_base, reverb_base = 126.0, 0.78, 0.08
        elif self.mode == "CINEMATIC":
            harmony_midi = midi_note + 4
            bpm_base, brightness_base, reverb_base = 78.0, 0.42, 0.28
        else:
            harmony_midi = midi_note + 3
            bpm_base, brightness_base, reverb_base = 92.0, 0.30, 0.22

        spread = clamp(motion.hand_spread, 0.0, 1.0)
        body = clamp(motion.body_energy, 0.0, 1.0) if self.body_control_enabled else 0.0
        speed = clamp(motion.hand_speed, 0.0, 1.0)
        openness = clamp(motion.openness, 0.0, 1.0)
        pinch = clamp(motion.pinch, 0.0, 1.0)

        bpm = bpm_base + (spread * 22.0) + (body * 18.0)
        volume = 0.075 + (openness * 0.22) + (body * 0.08)
        # No detected performer means silence, rather than an instrument that drones unattended.
        if motion.hand_count == 0 and body <= 0.02:
            volume = 0.0
        # A closed fist mutes the sound smoothly; open hands brighten it.
        volume *= 1.0 - (clamp(motion.fist, 0.0, 1.0) * 0.78)
        brightness = clamp(brightness_base + openness * 0.46 + speed * 0.16, 0.0, 1.0)
        rhythmic_intensity = clamp(0.08 + speed * 0.68 + body * 0.38 + pinch * 0.18, 0.0, 1.0)

        self._last_note = self._note_label(midi_note)
        self._last_motion = motion
        return MusicControls(
            frequency=note_hz,
            harmony_frequency=self._midi_to_hz(harmony_midi),
            bass_frequency=self._midi_to_hz(max(36, midi_note - 24)),
            bpm=bpm,
            brightness=brightness,
            volume=volume,
            rhythmic_intensity=rhythmic_intensity,
            reverb_mix=reverb_base + (spread * 0.07),
            mode=self.mode,
            note=self._last_note,
        ).bounded()

    @property
    def current_note(self) -> str:
        return self._last_note

    def midi_number(self, note: str | None = None) -> int:
        """Return the MIDI note number associated with the most recent mapping."""
        label = note or self._last_note
        name = label[:-1]
        octave = int(label[-1])
        return (octave + 1) * 12 + NOTE_NAMES.index(name)
