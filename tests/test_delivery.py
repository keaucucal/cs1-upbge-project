"""Public delivery verifier rejects altered or missing shipped bytes."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class DeliveryIntegrityTests(unittest.TestCase):
    def test_verifier_accepts_manifest_bytes_and_rejects_corruption_and_missing_file(self):
        with tempfile.TemporaryDirectory(prefix='delivery with spaces ') as directory:
            root = Path(directory)
            asset = root / 'shipped.txt'
            asset.write_bytes(b'abc')
            (root / 'manifest.json').write_text(json.dumps({'files': {
                'shipped.txt': {'bytes': 3, 'sha256': 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad'}
            }}))
            command = [sys.executable, str(ROOT / 'scripts/package_ghost_delivery.py'), '--verify', str(root)]
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 0)
            asset.write_bytes(b'abd')
            self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
            asset.unlink()
            self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)


if __name__ == '__main__':
    unittest.main()
