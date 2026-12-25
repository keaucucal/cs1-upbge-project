"""Open the integration copy and run native fixed-pose capture/retry checks."""
import argparse
from pathlib import Path
import sys
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from native_ghost_runner import launch

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--report', type=Path, required=True)
args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
# Unsaved collision fixture checks capture through an actual physical wall.
bpy.ops.mesh.primitive_cube_add(size=1, location=(45.4, -33, 3.98))
wall = bpy.context.object
wall.name = 'Capture Diagnostic Wall'
wall.dimensions = (.08, 3, 3)
wall.game.physics_type = 'STATIC'
launch('native_ghost_capture', 'CaptureDiagnostic', args.report, 'GHOST_CAPTURE')
