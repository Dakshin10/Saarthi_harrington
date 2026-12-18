#!/usr/bin/env bash
# Action-mode isolation gate (docs/ACTION_MODE_PLAN.md section 1.5).
#
# Action mode (Saarthi acts on the screen) lives only in the `action` product flavor:
# src/action and src/testAction. This gate fails if:
#   1. an input-injection or gesture API appears in any other source set that is packaged
#      into an APK (main, guide, release, debug, demo, maga, medDemo, ...);
#   2. the Shizuku dependency is declared for anything but the action flavor;
#   3. the guide accessibility config asks for gestures or the IME connection;
#   4. a guide merged manifest (if built) contains a Shizuku provider or the action package.
#
# Instrumented and JVM test source sets (androidTest*, test*) are not packaged into an APK and
# are skipped: androidTest drives the UI with UiAutomation for device tests.
#
# Comment lines (// ... or * ...) are ignored so the APIs can be named in docs.
#
# Usage: scripts/check_action_isolation.sh [--require-merged]
#   --require-merged  also fail when no guide merged manifest has been built yet.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP="$ROOT/mobile/android/app"
APP_SRC="$APP/src"
REQUIRE_MERGED=0
[[ "${1:-}" == "--require-merged" ]] && REQUIRE_MERGED=1

API_PATTERN='(\bShizuku|rikka\.shizuku|\bUiAutomation\b|\binjectInputEvent\b|\bGestureDescription\b|\bdispatchGesture\b)'
fail=0

echo "=== Action isolation gate ==="

# 1. Action APIs only in src/action (packaged source sets only).
dirs=()
for d in "$APP_SRC"/*/; do
  name="$(basename "$d")"
  case "$name" in
    action|testAction|test*|androidTest*) continue ;;
  esac
  dirs+=("$d")
done
violations="$(
  grep -rnE --include='*.kt' --include='*.java' --include='*.xml' --include='*.aidl' "$API_PATTERN" "${dirs[@]}" \
    | grep -vE '^[^:]+:[0-9]+:[[:space:]]*(//|\*|<!--)' \
    || true
)"
if [[ -n "$violations" ]]; then
  echo "FAIL: action-only APIs outside src/action:" >&2
  echo "$violations" >&2
  fail=1
else
  echo "OK: no Shizuku / UiAutomation / injectInputEvent / GestureDescription / dispatchGesture outside src/action."
fi

# 2. Shizuku dependency declared only for the action flavor.
dep_hits="$(grep -nE 'shizuku' "$APP/build.gradle.kts" | grep -vE '^[0-9]+:[[:space:]]*//' | grep -vE '"actionImplementation"|actionImplementation\(' || true)"
if [[ -n "$dep_hits" ]]; then
  echo "FAIL: Shizuku declared outside actionImplementation in app/build.gradle.kts:" >&2
  echo "$dep_hits" >&2
  fail=1
else
  echo "OK: Shizuku is declared only as actionImplementation."
fi

# 3. Guide accessibility config: no gestures, no IME connection.
for xml in "$APP_SRC"/main/res/xml/saarthi_accessibility.xml "$APP_SRC"/guide/res/xml/saarthi_accessibility.xml; do
  [[ -f "$xml" ]] || continue
  if grep -qE 'canPerformGestures="true"|flagInputMethodEditor' "$xml"; then
    echo "FAIL: $xml requests gestures or the IME connection." >&2
    fail=1
  fi
done
[[ $fail -eq 0 ]] && echo "OK: guide accessibility config requests no gestures and no IME connection."

# 4. Guide merged manifests, when built.
merged=()
while IFS= read -r m; do merged+=("$m"); done < <(
  # Flutter moves the Android build dir to mobile/build/app; plain Gradle uses app/build.
  find "$APP/build/intermediates" "$ROOT/mobile/build/app/intermediates" -path '*guide*' -name AndroidManifest.xml \
    \( -path '*merged_manifest*' -o -path '*packaged_manifests*' \) 2>/dev/null || true
)
if [[ ${#merged[@]} -eq 0 ]]; then
  if [[ $REQUIRE_MERGED -eq 1 ]]; then
    echo "FAIL: no guide merged manifest found; build a guide variant first." >&2
    fail=1
  else
    echo "SKIP: no guide merged manifest built yet (run a guide build, then --require-merged)."
  fi
else
  bad="$(grep -lE 'ShizukuProvider|rikka\.shizuku|moe\.shizuku|ai\.saarthi\.action\.' "${merged[@]}" || true)"
  if [[ -n "$bad" ]]; then
    echo "FAIL: guide merged manifest declares Shizuku or action components:" >&2
    echo "$bad" >&2
    fail=1
  else
    echo "OK: ${#merged[@]} guide merged manifest(s) carry no Shizuku provider and no action component."
  fi
fi

exit $fail
