from kinetone.core.gesture_mapper import GestureMapper
from kinetone.core.models import MotionState


def test_mapper_returns_bounded_controls_for_extreme_motion():
    mapper = GestureMapper()
    controls = mapper.map(MotionState(
        hand_count=2,
        left_x=1.0,
        right_x=1.0,
        hand_spread=1.0,
        hand_height=0.0,
        openness=1.0,
        pinch=1.0,
        fist=0.0,
        hand_speed=1.0,
        body_energy=1.0,
    ))
    assert 65 <= controls.frequency <= 1200
    assert 60 <= controls.bpm <= 160
    assert 0 <= controls.volume <= 0.65
    assert 0 <= controls.brightness <= 1


def test_sound_modes_change_harmony_character():
    motion = MotionState(hand_count=1, left_x=0.5, right_x=0.5)
    ambient = GestureMapper(mode="AMBIENT").map(motion)
    cyberpunk = GestureMapper(mode="CYBERPUNK").map(motion)
    cinematic = GestureMapper(mode="CINEMATIC").map(motion)
    assert ambient.bpm != cyberpunk.bpm
    assert ambient.harmony_frequency != cinematic.harmony_frequency
