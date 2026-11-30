from kinetone.core.models import MusicControls, MotionState


def test_idle_motion_has_safe_defaults():
    state = MotionState.idle()
    assert state.hand_count == 0
    assert state.gesture == "WAITING"


def test_music_controls_are_clamped():
    controls = MusicControls(frequency=-100, bpm=999, volume=8).bounded()
    assert controls.frequency == 65
    assert controls.bpm == 160
    assert controls.volume == 0.65
