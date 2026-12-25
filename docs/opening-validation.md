# Opening playback — ticket #2

Runtime entry: existing main-menu Start/Enter → movie → active play. Hold Space continuously for 0.8 seconds to skip; release resets the hold. Both completion paths close video/audio and restore player physics through one phase transition. Retry starts directly in play. Starting again after returning to the menu replays the movie. Development result shortcuts default to disabled. Media errors display an error and Enter-to-menu instead of silently omitting the opening.

## Movie version audit (2026-11-18)

README requests a November 18 replacement at `releases/download/untagged-4304d4acdc37d14a4026/default.mp4`. The tag API and direct download both returned HTTP 404; `3D場景/開場影片.mp4` also returned 404. Thus the latest requested version is **not validated**. The integration uses the existing spec-referenced `轉場影片/開場影片 (2).mp4` as an explicit fallback, not as a claim that the replacement is identical.

Pinned Git blob: `dbc6181f97a37cc743c969a76e3078d935f84b10` in `keaucucal/cs1-upbge-project`; 51,588,386 bytes. SHA-256: `64c4ff61ef158edc61ee3ccb4c535b4be86c9ae2c2adedb7a824f0bd17999ef9`.

Run `python3 scripts/fetch_opening.py` from an authenticated gh environment. It downloads to `assets/opening.mp4`, verifies the pinned checksum before replacing any existing movie, and leaves the binary untracked. Keep this location when moving the generated game.

## Checks actually run

- `python3 -m unittest discover -s tests -p test_opening.py`: start/natural completion, continuous skip with release, retry/menu replay, and visible missing-media failure. These exercise the round interface with UPBGE/audio/clock/filesystem boundaries substituted; they do not certify real rendering/audio output.
- `ffprobe`: H.264, 1920×1080, 30 fps, 42.100 s video; AAC stereo, 44.1 kHz, 42.121 s total.
- `ffmpeg -v error -i assets/opening.mp4 -f null -`: full video/audio decode completed with no errors.
- Installed UPBGE 0.50 / Blender 5.0.1 `aud.Sound(movie).specs`: `(44100.0, 2)`.
- Isolated foreground native game: movie source started at 1920×1080, remained PLAYING after 2.005 seconds, audio playback clock advanced to 2.005 seconds, and the process exited cleanly. A native screenshot showed the actual opening frame via the dedicated camera; see `artifacts/opening-native-smoke.png`. This confirms decoded picture display and active audio playback state; human-audited sound is not claimed.
- Complete isolated native playback then a fresh hold-to-skip playback passed in the same engine process. Natural completion occurred at **42.147 s** (movie range ends at 42.120998 s); skip completed at **0.869 s** after a continuous hold. Each playback was consumed through one completion transition, with audio inactive, source `SOURCE_STOPPED` (3), and repeated cleanup calls succeeding. The process exited normally after `DURATION_ALL_PASS`. Evidence: `artifacts/opening-duration-result.json` and `artifacts/opening-duration-native.log`. The harness stopped advancing each movie at its first terminal result, matching RoundUI's single transition to play; it then created a new movie for the second run.
- Camera-view launch matters: set the editor VIEW_3D perspective to CAMERA (Numpad 0) before P. A perspective-viewport launch can retain its editor camera despite changing `active_camera`.

## Required runtime acceptance

Build with `game_ui/build_scene.py`, open the generated blend in UPBGE 0.50, start the game (P), choose Start. Observe video and sound through natural completion, then confirm WASD/mouse/jump. Repeat and hold Space; confirm playback/audio stop and controls resume. Return to menu and restart to check replay; trigger the retained failure event and Retry to check no intro. Inspect wide/narrow windows for letterboxing and readable skip text.

Human-audited sound and full-scene control handoff remain pending until the integrated UPBGE playtest records them. Native end-of-stream and hold-to-skip media cleanup passed the isolated runtime checks above. A decode or unit-test pass alone does not close ticket #2.

API reference: [UPBGE video textures](https://upbge.org/docs/latest/api/bge.texture.html). The installed Jan-4 UPBGE 0.50 build differs from current 0.5x docs: `Texture(surface, 0, 0)` requires an integer texture index, and direct `Texture.gpuTexture` inspection for video is unsafe (one isolated test crashed). Runtime therefore displays `VideoFFmpeg` through an emission-textured quad and a dedicated orthographic camera, with audio-master timestamps on `refresh`; the UI draws only skip/error text and letterbox borders. It never samples the unsafe movie GPUTexture proxy.
