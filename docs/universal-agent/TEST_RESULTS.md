# Test results

Only results that were measured on this branch, or copied from a saved log, are listed here.

## Baseline (commit 6d4cb23, 2026-12-26)

| Suite | Result | Notes |
|---|---|---|
| Backend `pytest` | 1,950 passed, 0 failed | Nine parallel parts, each with its own SQLite file (74 s). With one shared database file, 3 tests fail because the parts drop each other's tables. |
| Kotlin `:app:testActionDebugUnitTest` | passed | |
| Flutter `flutter test` | 863 passed, 50 failed | From the saved log of the audit, not run again. 48 are golden pictures, 2 are behaviour. |

## Branch (code of `e00613b`, 2026-12-26)

| Suite | Result | Against the baseline |
|---|---|---|
| Backend `pytest` | 2,032 passed, 0 failed | 82 more tests |
| Kotlin Action, whole suite | 1,293 passed | |
| Kotlin Guide, whole suite | 1,037 passed at `2c683dd` | 1,034 in the audit |
| Flutter `flutter test` | 863 passed, 50 failed | Same numbers; no Dart file was changed |
| `mypy --strict` on `app/agent`, `app/safety` | 170 errors | Same number, no new message |
| Guide-only, isolation and secret scripts | pass | |
| "Saarthi Dev" APK | built, `ai.saarthi.action.dev`, not installed | |
| Isolated backend, port 8031, stub model | started; one calendar run went up to the question before "Save"; a repeated message got the same answer | Before this check it did not start without an env file (`JWT_SECRET`), now fixed |

## Replay of saved runs (187 runs, 683 turns, no model call)

| | Baseline | Branch |
|---|---|---|
| Turns answered as they were | 417 | 409 |
| Runs the same to the end | 135 | 129 |

The differences were read one by one. One location dialog is now left to the user, one ride waits for
its fares, six "done" need a proof, and two empty pages are waited for instead of sent to the model;
one run that failed as a loop now fails as an invalid answer. The replay shows what changed. It cannot
show that a run would now succeed.

Phase 1 had no run on a phone and no call to a paid model. Phase 2 did:
see [REAL_DEVICE_ACCURACY_AUDIT.md](REAL_DEVICE_ACCURACY_AUDIT.md).
