# Integration branch review

Fixed point: `main` (`039bd46`). Reviewed integration tip: `40059f4`. Diff: `git diff main...HEAD`. Both axes were reviewed independently.

## Standards

- **[P2] Record the agreed architecture decision in the required ADR location.** `docs/agents/domain.md:5` requires agreed decisions in `docs/adr/` and says to create that location when the first decision is agreed. The change records the shared one-round progress interface in `docs/scene-integration-spec.md:58–59` and implements it in `game_ui/escape_flow.py:22–38`, but `docs/adr/` does not exist. Add an ADR describing the accepted shared in-memory round state, room-transition integration, reset semantics, and the choice to keep the current scope without new failure sources; link the spec and validation evidence. This is a documented repository requirement, not a style preference.

No additional actionable baseline smells found. The compact task-state dispatch and explicit room assembly functions fit this fixed four-room scope; introducing polymorphic target classes would add abstraction without an evidenced benefit.

Standards: **1 finding**; worst is the missing required ADR (P2).

## Spec

Reviewed `git diff main...HEAD` at `40059f4` against `main` (`039bd46`) and the originating spec/tickets.

No verified implementation defect or material scope creep found. The shared round state enforces the key → power → crowbar/lab → USB/computer → designated-exit chain; UI reset/retry, item persistence, line-of-sight E targeting, movie completion/skip and native success evidence align with the specified behavior. The M-to-menu action supports the requested partial-progress restart; collider calibration supports the explicit room/collision integration work.

**Outstanding acceptance requirement, not a demonstrated code defect:** the spec requires “另以 UPBGE 實際試玩確認影片、碰撞與場景跳轉” and “確認無法從非指定出口繞過任務” (`docs/scene-integration-spec.md`, Testing Decisions). The native diagnostic teleports to selected standoffs and calls the interaction handler; it does not prove continuous walking routes, actual keyboard/mouse/jump handling, audible synchronization, or inability to bypass the exit. This is accurately disclosed at `docs/validation/ticket-7-complete.md:43` and in `tests/native_gameplay.py`. Complete that manual playtest before closing the affected acceptance tickets or reporting the entire spec accepted.

Spec findings: 0 verified code defects; 1 documented acceptance gap. No additional code change is justified by the review alone.

## Resolution

The standards finding is addressed by the architecture decision under `docs/adr/`. The remaining spec acceptance gap is the manual playtest documented in `ticket-7-complete.md`; it remains open. No verified code defects or additional code changes were identified.
