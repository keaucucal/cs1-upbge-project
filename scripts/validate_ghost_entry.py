"""Open an integration copy and run native automated menu/intro/gaze checks."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from native_ghost_runner import launch

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--report', type=Path, required=True)
parser.add_argument('--skip-intro', action='store_true')
args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
launch('native_ghost_entry', 'EntryDiagnostic', args.report, 'GHOST_ENTRY', settings={'SKIP': args.skip_intro})
