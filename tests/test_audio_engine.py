import wave

import numpy as np

from kinetone.audio.synth import SynthEngine
from kinetone.core.models import MusicControls


def test_audio_callback_generates_finite_stereo_and_can_export_wav(tmp_path):
    engine = SynthEngine(sample_rate=8_000)
    engine.set_controls(MusicControls(volume=0.25, frequency=440.0, harmony_frequency=550.0))
    engine.start_recording()

    output = np.zeros((512, 2), dtype=np.float32)
    engine._audio_callback(output, 512, None, None)
    recorded = engine.stop_recording()

    assert output.shape == (512, 2)
    assert np.isfinite(output).all()
    assert recorded.shape == (512, 2)
    assert np.max(np.abs(recorded)) > 0

    path = engine.save_wav(tmp_path / "take.wav", recorded)
    with wave.open(str(path), "rb") as wav_file:
        assert wav_file.getnchannels() == 2
        assert wav_file.getframerate() == 8_000
        assert wav_file.getnframes() == 512
