#!/bin/zsh
set -e
cd "${0:A:h}"
mkdir -p .scratch
open -n "/Applications/UPBGE 0.50/Blender.app" --stdout "$PWD/.scratch/story15-launch.log" --stderr "$PWD/.scratch/story15-launch-errors.log" --args "$PWD/artifacts/v15-story.blend" -P "$PWD/scripts/play_tutorial.py"
