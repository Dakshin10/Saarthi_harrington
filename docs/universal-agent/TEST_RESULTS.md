# Test results

Only results that were measured on this branch, or copied from a saved log, are listed here.

## Baseline (commit 6d4cb23, 2026-12-26)

| Suite | Result | Notes |
|---|---|---|
| Backend `pytest` | 1,950 passed, 0 failed | Nine parallel parts, each with its own SQLite file (74 s). With one shared database file, 3 tests fail because the parts drop each other's tables. |
| Kotlin `:app:testActionDebugUnitTest` | passed | |
| Flutter `flutter test` | 863 passed, 50 failed | From the saved log of the audit, not run again. 48 are golden pictures, 2 are behaviour. |

No physical-device run and no call to a paid model has been made on this branch.
