"""Run fixed-pose native safe-room/protection checks against an integration copy."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from native_ghost_runner import launch

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--report', type=Path, required=True)
args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
launch('native_ghost_safety', 'SafetyDiagnostic', args.report, 'GHOST_SAFETY')
