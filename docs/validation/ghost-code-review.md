# Ghost escape integration: two-axis review

Reviewed `git diff 089ea7d...8adb219` after implementing tickets #9–#16's automatic portion. Windows human and physical-camera acceptance were explicitly deferred by the user and remain pending.

## Standards

No documented-standard violations found.

One judgement-call finding:

- **[P3] Possible Duplicated Code — native diagnostic launchers.** `scripts/validate_ghost_power.py:10–35` and `scripts/validate_ghost_quest.py:10–35` duplicate report setup, embedded driver registration, game execution, report validation, and shutdown. The same structure appears in the entry, capture, safety, and camera launchers. Both contain `records = json.loads(args.report.read_text()) if args.report.exists() else []` followed by the same final-`done` gate and engine termination. Extract a small shared native-runner helper, retaining each script's actual driver and flags.

Standards: **0 hard violations, 1 heuristic finding**; worst finding is duplicated native-launcher infrastructure.

## Spec

1. **[P1] Refresh camera health before capture or movement gates.** At reviewed `game_ui/round_ui.py:34`, `is_playing()` trusts cached camera readiness/error. The ghost controller calls capture at `scripts/ghost_pursuit_controller.py:1230` without first polling health. After a healthy connection then 2.001 seconds without packets, capture can lock failure before the UI reports the fault. This violates the requirement to pause movement, interaction, capture, and gameplay timing after more than two seconds of operational loss. Gates must enforce current health independently of callback order.
2. **[P2] Preserve the runtime timeout while waiting for fresh tracking.** At reviewed `game_ui/round_camera.py:59`, requesting freshness clears readiness and resets startup time; the later timeout branch disables the two-second runtime check. After a room return or retry, a live silent process can wait ten seconds instead of the operational two-second limit. Preserve the established connection's last valid frame deadline.

Spec: **2 findings**; worst is P1 capture during an expired camera connection.

## Resolution

All three findings are implemented in the single `codex/ghost-review-fixes` branch:

- P1: every active gameplay gate refreshes the camera before permitting a callback. A newly observed fault immediately suspends player and ghost physics. The approved public round test first reproduced capture before the UI poll, then passed after the fix; a further clock-boundary regression ensures a fault discovered during UI synchronization cannot dispatch result-screen buttons; the native simulated-camera driver exercises the same callback order without locking a result.
- P2: a previously established camera keeps the last valid frame's two-second operational deadline while waiting for a fresh frame. Only a camera that has never delivered a valid frame uses the ten-second startup limit. The room-return regression first failed then passed at the exact two-second boundary; native simulation confirms a live silent process faults during freshness wait.
- P3: `scripts/native_ghost_runner.py` now owns report preparation, driver embedding and registration, execution, completion validation, and shutdown. Six launchers retain their own drivers, flags, and collision fixture.

Focused validation: 37 automated tests pass (14 gameplay, 23 boundary/eye/delivery tests); native simulated recovery, complete quest with actual downstairs/upstairs pursuit, capture/reset, and entry/gaze diagnostics pass. Final reviewed scene/archive identities and remaining Windows acceptance are recorded in `ticket-16-reviewed-delivery.md`. Initial native head-gaze fixture instability remains documented separately in `ticket-16-delivery.md`; it was not silently assigned a gameplay cause.
