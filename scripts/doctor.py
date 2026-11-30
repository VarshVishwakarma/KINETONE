from __future__ import annotations

import importlib
import platform
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main() -> int:
    print("KINETONE environment check")
    print(f"Python: {platform.python_version()} ({platform.architecture()[0]})")
    if not ((3, 11) <= sys.version_info[:2] < (3, 13)):
        print("[warning] Recommended Python version is 3.11 or 3.12.")

    packages = ("PySide6", "mediapipe", "cv2", "numpy", "sounddevice", "mido")
    failed = False
    for package in packages:
        try:
            module = importlib.import_module(package)
            version = getattr(module, "__version__", "installed")
            print(f"[ok] {package}: {version}")
        except Exception as exc:
            failed = True
            print(f"[missing] {package}: {exc}")

    for model in ("hand_landmarker.task", "pose_landmarker_lite.task"):
        path = ROOT / "assets" / "models" / model
        print(f"[{'ok' if path.exists() else 'missing'}] {path.relative_to(ROOT)}")

    try:
        import sounddevice as sd
        devices = sd.query_devices()
        outputs = [device for device in devices if device.get("max_output_channels", 0) > 0]
        print(f"Audio output devices: {len(outputs)}")
        for device in outputs[:5]:
            print(f"  - {device['name']}")
    except Exception as exc:
        print(f"[warning] Could not enumerate audio devices: {exc}")

    if failed:
        print("\nInstall missing requirements with: python -m pip install -r requirements.txt")
        return 1
    print("\nDependency check complete. Camera permissions and physical devices are checked at runtime.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
