"""Run native camera lifecycle checks using an explicit synthetic UDP process."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from native_ghost_runner import launch

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--report', type=Path, required=True)
parser.add_argument('--python', default='/usr/bin/python3')
parser.add_argument('--recovery', action='store_true', help='Exercise faults, reconnect and room freshness')
args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
driver = 'native_ghost_camera_recovery' if args.recovery else 'native_ghost_camera'
launch(driver, 'CameraDiagnostic', args.report, 'CAMERA_NATIVE',
       settings={'PYTHON': args.python}, success='CAMERA_NATIVE_PASSED_SIMULATION_ONLY')
