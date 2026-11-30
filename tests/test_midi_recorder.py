import mido

from kinetone.core.recorder import PerformanceRecorder


def test_recorder_exports_note_events_as_midi(tmp_path):
    recorder = PerformanceRecorder()
    recorder.start()
    recorder.add_note(60)
    recorder.add_note(64)
    recorder.stop()

    target = recorder.export_midi(tmp_path / "take.mid")
    midi = mido.MidiFile(target)
    note_ons = [message.note for track in midi.tracks for message in track
                if message.type == "note_on"]
    assert note_ons == [60, 64]
