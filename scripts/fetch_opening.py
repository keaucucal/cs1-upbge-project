"""Fetch the pinned, verified fallback movie; requires authenticated gh CLI."""
import hashlib
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'assets/opening.mp4'
SHA256 = '64c4ff61ef158edc61ee3ccb4c535b4be86c9ae2c2adedb7a824f0bd17999ef9'
BLOB = 'dbc6181f97a37cc743c969a76e3078d935f84b10'


def fetch():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    temporary = OUTPUT.with_suffix('.download')
    try:
        with temporary.open('wb') as stream:
            subprocess.run(['gh', 'api', '-H', 'Accept: application/vnd.github.raw+json',
                'repos/keaucucal/cs1-upbge-project/git/blobs/' + BLOB], stdout=stream, check=True)
        if hashlib.sha256(temporary.read_bytes()).hexdigest() != SHA256:
            raise RuntimeError('Opening movie checksum mismatch; original file preserved')
        temporary.replace(OUTPUT)
    finally:
        temporary.unlink(missing_ok=True)
    print(OUTPUT)


if __name__ == '__main__':
    fetch()
