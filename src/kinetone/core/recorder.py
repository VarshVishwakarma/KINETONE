from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from time import monotonic

import mido


@dataclass(frozen=True, slots=True)
class NoteEvent:
    timestamp: float
    note: int
    velocity: int = 88


class PerformanceRecorder:
    """Records a lightweight monophonic MIDI performance from gesture mapping."""

    def __init__(self) -> None:
        self._events: list[NoteEvent] = []
        self._started_at = 0.0
        self._active = False
        self._last_note: int | None = None

    @property
    def is_recording(self) -> bool:
        return self._active

    @property
    def event_count(self) -> int:
        return len(self._events)

    def start(self) -> None:
        self._events.clear()
        self._started_at = monotonic()
        self._active = True
        self._last_note = None

    def add_note(self, midi_note: int, velocity: int = 88) -> None:
        if not self._active or midi_note == self._last_note:
            return
        self._events.append(NoteEvent(monotonic() - self._started_at, midi_note, velocity))
        self._last_note = midi_note

    def stop(self) -> None:
        self._active = False

    def export_midi(self, path: str | Path, default_duration: float = 0.45) -> Path:
        path = Path(path)
        if not self._events:
            raise ValueError("No gesture notes were captured. Move your hands while recording.")
        path.parent.mkdir(parents=True, exist_ok=True)
        midi = mido.MidiFile(ticks_per_beat=480)
        track = mido.MidiTrack()
        midi.tracks.append(track)
        track.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(120), time=0))

        absolute_events: list[tuple[float, mido.Message]] = []
        for index, event in enumerate(self._events):
            end_time = (
                self._events[index + 1].timestamp
                if index + 1 < len(self._events)
                else event.timestamp + default_duration
            )
            end_time = max(event.timestamp + 0.12, end_time)
            absolute_events.append(
                (event.timestamp, mido.Message("note_on", note=event.note, velocity=event.velocity))
            )
            absolute_events.append(
                (end_time, mido.Message("note_off", note=event.note, velocity=0))
            )
        absolute_events.sort(key=lambda item: item[0])

        previous_tick = 0
        for seconds, message in absolute_events:
            tick = round(seconds * 960)  # 120 BPM, 480 ticks/beat.
            message.time = max(0, tick - previous_tick)
            track.append(message)
            previous_tick = tick
        track.append(mido.MetaMessage("end_of_track", time=0))
        midi.save(path)
        return path
