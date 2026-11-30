from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = ROOT / "assets" / "models"
MODELS = {
    "hand_landmarker.task": (
        "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
        "hand_landmarker/float16/1/hand_landmarker.task"
    ),
    "pose_landmarker_lite.task": (
        "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
        "pose_landmarker_lite/float16/1/pose_landmarker_lite.task"
    ),
}


def download(name: str, url: str, destination: Path) -> None:
    if destination.exists() and destination.stat().st_size > 1_000_000:
        print(f"[ready] {name} already exists ({destination.stat().st_size:,} bytes)")
        return

    temporary = destination.with_suffix(destination.suffix + ".download")
    print(f"[download] {name}")
    request = urllib.request.Request(url, headers={"User-Agent": "KINETONE-setup/0.1"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response, temporary.open("wb") as output:
            total = response.headers.get("Content-Length")
            if total:
                print(f"          size: {int(total):,} bytes")
            while chunk := response.read(1024 * 1024):
                output.write(chunk)
        if temporary.stat().st_size < 1_000_000:
            raise RuntimeError(f"Downloaded file is unexpectedly small: {temporary.stat().st_size} bytes")
        temporary.replace(destination)
        print(f"[ok]      saved to {destination.relative_to(ROOT)}")
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def main() -> int:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    try:
        for filename, url in MODELS.items():
            download(filename, url, MODEL_DIR / filename)
    except Exception as exc:
        print(f"Model download failed: {exc}", file=sys.stderr)
        return 1
    print("\nModel setup complete. You can now launch KINETONE.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
