"""Record target dependencies and asset integrity; never claims a webcam test."""
import argparse
import hashlib
import importlib
import importlib.metadata
import json
from pathlib import Path
import platform
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
ASSETS = {
    'scripts/models/face_landmarker.task': '64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff',
    'assets/opening.mp4': '64c4ff61ef158edc61ee3ccb4c535b4be86c9ae2c2adedb7a824f0bd17999ef9',
    'assets/fonts/NotoSansTC.ttf': '864727d210d54f2537bbe23b3a839436c3992af72de9322af5270897246bd44f',
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, default=ROOT / 'artifacts/camera-environment.json')
    args = parser.parse_args()
    errors = []
    report = {'python': sys.version, 'executable': sys.executable, 'platform': platform.platform(),
              'machine': platform.machine(), 'pointer_bits': struct.calcsize('P') * 8,
              'webcam_test': 'NOT RUN', 'assets': {}, 'dependencies': {}}
    if sys.version_info[:2] not in ((3, 11), (3, 12)) or struct.calcsize('P') != 8:
        errors.append('Installer requires 64-bit Python 3.11 or 3.12')
    for name, expected in ASSETS.items():
        path = ROOT / name
        actual = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
        report['assets'][name] = actual
        if actual != expected:
            errors.append(f'Missing or changed asset: {name}')
    for module, distribution in [('cv2', 'opencv-python'), ('mediapipe', 'mediapipe')]:
        try:
            importlib.import_module(module)
            report['dependencies'][distribution] = importlib.metadata.version(distribution)
        except Exception as error:
            errors.append(f'{module}: {error}')
    report['errors'] = errors
    report['status'] = 'FAILED' if errors else 'DEPENDENCIES_READY; WEBCAM UNTESTED'
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(report['status'])
    for error in errors:
        print(error)
    return bool(errors)


if __name__ == '__main__':
    raise SystemExit(main())
