# Coding prompt: make the Medicines tab work

Paste everything below the line into a new coding session opened at the repo root
(`Saarthi-r3`). It is self-contained.

---

You are working in the Saarthi repo (Flutter app in `mobile/lib`, native Android/Kotlin in
`mobile/android/app/src/main/kotlin/ai/saarthi`, FastAPI backend in `backend/`). Branch:
`companion-layer`. Do not push. Commit after each step with a conventional-commit message.

## Goal

The Medicines tab (`mobile/lib/features/medicines/medicines_screen.dart`) has four cards. Only
"Set a medicine reminder" works (add form). Make all four work **on the phone**, following
`docs/companion/MEDICINES_TAB_PLAN.md`. Read that plan first; this prompt is the binding spec
where they differ.

## Fixed decisions (do not change)

1. **No medical knowledge from an AI.** "Use" and "how to take it" come only from text printed
   on the label and from what the family saved (purpose, times). Medical questions get the
   existing warm decline from `MedQuestionRouter`.
2. **Nothing medicine-related leaves the phone.** No label photo, OCR text, medicine name or
   medicine question is sent to the backend, Sarvam, ElevenLabs or Groq. Medicine text is read
   aloud with the **on-device Android voice only** (bypass `NeuralVoicePlayer`).
3. **No new permissions.** Camera = system camera app via `ActivityResultContracts.TakePicture`
   + `FileProvider`. Gallery = Android Photo Picker (`PickVisualMedia(ImageOnly)`). No `CAMERA`,
   no `READ_MEDIA_IMAGES`, no storage permission in the manifest.
4. **Photos are never kept.** Decode, then delete the file immediately. Pixels stay native; Flutter
   only gets the parsed result.
5. **Never log** medicine text, OCR lines or labels (`Log.*`, `println`, `debugPrint`, `print`).
6. **OCR models** download on first use via `OcrModelStore`, Wi-Fi only unless the user taps
   "Download now on mobile data".
7. Saved reminder labels may not contain digit runs (rule in `MedModel.kt`): strip digits when
   saving from a scan ("Amlodipine 5 mg" → "Amlodipine").
8. All new user-facing strings in **en, ta, hi** via `pickLang(lang, en:, ta:, hi:)` in Flutter;
   spoken native lines via `TemplateLines`. Mark new ta/hi medicine strings with the comment
   `// TA/HI NEED NATIVE REVIEW` (existing convention).
9. Light theme only. Use the existing UI kit in `mobile/lib/core/saarthi_ui.dart`
   (`SaarthiWordmark`, `LeafSprig`, `SaarthiPageTitle`, `SaarthiMenuTile`, `SaarthiInfoCard`,
   `softCard`, `IconBadge`, `LandscapeFooter`, `kBigButtonText`) and `SaarthiPalette.of(context)`.
   Pill buttons (theme already does it). Text sizes: titles ≥ 22, body ≥ 18, tap targets ≥ 56 dp.

## Reuse, do not rebuild

- Reminder engine + dose log: `companion/med/ReminderEngine.kt`, `ReminderSchedule.kt`,
  `AlarmWakeScheduler.kt`, `ReminderNotifier.kt`, `MedReminderActivity.kt`, `MedModel.kt`.
- Native bridge: `companion/med/MedBridge.kt` (`med.list/upsert/remove/route/redFlagAction/
  dialFamily/flush/status/exactAlarms/askExactAlarms`). Flutter side:
  `mobile/lib/companion/med/med_bridge.dart`.
- Phone-only answers: `MedQuestionRouter.kt`, `RedFlagDetector.kt`, `RedFlagRules.normalize`.
- Flutter intercept + red-flag card: `lib/companion/med/med_intercept.dart`, `red_flag_card.dart`,
  `med_live.dart`. See how `lib/features/conversation/chat_screen.dart` builds `MedIntercept`.
- Add form + exact-alarm ask: `lib/companion/med/med_add_dialog.dart`
  (`showAddMedicineDialog`, `addMedicineReminder`, `medPurposes`, `medPurposeLabel`).
- OCR: `perception/ocr/PpOcrV5Engine.kt` (`recognize(frame: PixelFrame, scripts)`),
  `perception/OcrEngine.kt` (`OcrScript`, `OcrLine`, `OcrResult`, `OcrFailure`),
  `perception/ocr/OcrModelStore.kt`, `perception/PixelFrame.kt`.
- Speech: `voice/TtsSpeaker.kt`; bridge `"speak"` in `bridge/SaarthiHostApiImpl.kt`;
  Flutter `SaarthiBridge.speak`, `SaarthiBridge.listenAndTranscribe`.

## Steps (in this order; commit each)

### Step 1 — Reminders card complete
- Check what `med.status` returns. If it lacks today's per-dose state, add native `med.today`
  returning `List<Map>`: `{reminderId, label, timeMin, state: "due"|"taken"|"snoozed"|"missed",
  source: "local"|"family"}` for today, sorted by time, from `ReminderEngine`'s dose log.
  Add `MedBridge.today()` in Dart with a `MedDoseToday` model.
- `medicines_screen.dart`: replace the reminder list with a "Today" section: one soft card per
  dose (time big, label, purpose, state chip: Due = primary, Taken = success, Missed = danger,
  Snoozed = muted; "From family" tag when `source == family`). Below it "All reminders" with
  tap-to-edit and delete-with-confirm dialog.
- `med_add_dialog.dart`: add edit mode (`initial: MedReminderInfo?`, keeps `id` on save),
  several times (add/remove time rows, at least one), weekday chips (all on by default).
  `MedBridge.upsert` already takes `times` and `days`; pass the id when editing.
- Banner on the tab when `MedBridge.exactAlarmsAllowed()` is false: "Reminders may ring late."
  + "Turn on" → `MedBridge.askExactAlarms()`.
- Tests: Kotlin `MedBridgeTodayTest` (states, ordering, family source); Flutter: dialog edit
  keeps id, multi-time, weekday chips; tab shows each state; delete asks first.

### Step 2 — Image intake (native)
- New `companion/med/scan/MedImageIntake.kt` with a host interface used by `MainActivity`:
  - `takePhoto()`: `registerForActivityResult(TakePicture())` into
    `cacheDir/medscan/<uuid>.jpg` via `FileProvider` (authority `${applicationId}.medscan`;
    add `<provider>` to `AndroidManifest.xml` and `res/xml/medscan_paths.xml` with
    `<cache-path name="medscan" path="medscan/"/>`).
  - `pickPhoto()`: `registerForActivityResult(PickVisualMedia())` with `ImageOnly`.
  - `decode(uri)`: two-pass `BitmapFactory` with `inSampleSize` so the long side ≤ 1600 px,
    apply EXIF orientation (`androidx.exifinterface`), convert to `PixelFrame`.
  - Delete the cache file in `finally`. Picker URIs are not deleted (not ours), just not kept.
  - Cancel → `null`. Errors → typed failure (`CANCELLED`, `DECODE_FAILED`).
- Register `ActivityResultLauncher`s in `MainActivity.onCreate` (they must be registered before
  STARTED). Expose MethodChannel methods `medscan.takePhoto` / `medscan.pickPhoto` that run
  intake → Step 3 reader → Step 4 parser and return the parsed map (Step 5 contract). Run OCR off
  the main thread.
- Tests (Robolectric): decode downsamples, EXIF 90° rotated, file deleted after decode, cancel.

### Step 3 — OCR on the photo
- New `companion/med/scan/MedLabelReader.kt`:
  `read(frame: PixelFrame): MedReadResult` = `Lines(List<OcrLine>)` | `Failed(reason)`.
  - Ensure models with `OcrModelStore`; if missing return `Failed(MODEL_NOT_AVAILABLE)` and
    add `medscan.downloadModels(allowMobileData: Boolean)` returning progress/done/failed.
  - Recognize with scripts `{LATIN, DEVANAGARI, TAMIL}`. If fewer than 3 lines, retry rotated
    90° then 270°; keep the result with the most characters.
  - Timeout 8 s per attempt → `Failed(TIMEOUT)`.
- Engine is injected (interface) so tests use a fake.
- Tests: fake engine lines; rotation retry chosen; model missing; timeout.

### Step 4 — Label parser (pure Kotlin, no Android types)
- New `companion/med/scan/MedLabelParser.kt`:
  ```kotlin
  data class MedLabelInfo(
      val name: String?, val altName: String?, val strength: String?, val form: String?,
      val printedDirections: List<String>, val expiry: java.time.YearMonth?, val expired: Boolean,
      val confidence: Float, // 0..1
  )
  fun parse(lines: List<OcrLine>, today: java.time.LocalDate): MedLabelInfo
  fun matchSaved(info: MedLabelInfo, saved: List<MedReminder>): MedReminder?
  fun labelForReminder(info: MedLabelInfo): String? // digits removed, trimmed, ≤ 40 chars
  ```
  - name: tallest box among the upper half of lines, skipping a stop-list ("tablets ip",
    "capsules", "rx", "schedule h", "only", "mfd", "mfg", "marketed by", "manufactured by",
    "pvt", "ltd", "store", "keep", "composition", "each film coated"). altName = generic name
    from "Composition/Each tablet contains <X>" when present.
  - strength: `(\d+(?:\.\d+)?)\s?(mg|mcg|µg|g|ml|iu)` (case-insensitive), first match.
  - form: tablet/capsule/syrup/drops/injection/ointment/cream + Hindi/Tamil words
    (गोली, कैप्सूल, सिरप, மாத்திரை, சிரப்).
  - printedDirections: whole lines containing take/dose/daily/twice/after food/before food/
    as directed/खाने/भोजन/உணவு/தினமும். Keep verbatim. Max 3.
  - expiry: after `EXP`, `Exp.`, `Expiry`, `Use before`, `Best before`: `MM/YYYY`, `MM/YY`,
    `MM-YYYY`, `MMM YYYY`, `MMM.YY`. `expired = expiry < YearMonth.from(today)`. Ignore MFG dates
    for expiry.
  - Drop and never return: batch/lot numbers, MRP/price, licence numbers, barcodes, phone numbers.
  - confidence: mean OCR confidence of the name line × (name present ? 1 : 0.3).
  - matchSaved: `RedFlagRules.normalize` equality or containment either way on name/altName vs
    active reminders' labels.
- Fixtures in `src/test/resources/medlabels/*.json` (synthetic only, about 25): typical strip,
  sideways, glare-missing lines, expired, no expiry, combination drug, syrup with Hindi/Tamil
  directions, Ayurvedic product, MRP/batch noise, two strengths. **No real patient photos.**
- Tests: `MedLabelParserTest` covering every fixture and each field rule.

### Step 5 — Result screen + card wiring (Flutter)
- Dart: `lib/companion/med/med_scan_bridge.dart` with
  `MedScanResult{status: ok|cancelled|lowConfidence|modelMissing|failed, info: MedLabelInfo?,
  savedMatch: MedReminderInfo?}` and `takePhoto()`, `pickPhoto()`, `downloadModels()`.
- `lib/features/medicines/med_scan_flow.dart`: `runMedScan(context, {required bool camera})`:
  shows "Reading the label…" while waiting, handles `modelMissing` (download sheet with
  Wi-Fi rule and progress), `cancelled` (do nothing), then pushes `MedLabelResultScreen`.
- `lib/features/medicines/med_label_result_screen.dart` (same header style as Medicines):
  - name 32 bold (or "Name not clear"), strength · form row;
  - card "Printed on the label" with `printedDirections` (or "No directions found on the label.");
  - expiry chip: green "Use before MM/YYYY", red "Expired MM/YYYY" + line
    "Do not take it. Ask your doctor or pharmacist.";
  - saved-match line: "This is your <purpose> medicine. Next at <time>.";
  - low confidence: "I couldn't read it clearly. Hold the strip flat, in good light, without
    shine." + Try again as the main button;
  - buttons: **Read aloud** (local voice), **Set a reminder for this** (opens
    `showAddMedicineDialog` prefilled with `labelForReminder` and the saved purpose; extend the
    dialog with optional `initialLabel`/`initialPurpose`), **Take another photo**;
  - the existing "For your safety" `SaarthiInfoCard`.
- Local voice: add bridge method `speakLocal(text, language)` → new
  `TtsSpeaker.speakLocal(text, locale)` that calls the Android TTS path directly, never
  `speakNeural`. Add `SaarthiBridge.speakLocal`.
- Wire `medicines_screen.dart`: "Read a medicine label" → `runMedScan(camera: true)`;
  "Read from a photo" → `runMedScan(camera: false)`. Remove the Google Lens chat prompts and
  update `test/medicines_screen_test.dart`. Keep the `openChat` test hook only if still used.
- Tests: widget tests for ok / lowConfidence / expired / saved match / modelMissing / cancelled;
  Read aloud calls `speakLocal` not `speak`; reminder prefill has no digits; goldens for the
  result screen (en/ta/hi light) added to `test/golden/screens_golden_test.dart`.

### Step 6 — Check a medicine screen (Flutter)
- `lib/features/medicines/med_check_screen.dart`: header + title "Check a medicine", big mic
  button, text field ("Say or type the medicine name or your question"), chips of saved
  medicine labels (tap = ask "What is <label> for?").
- Build a `MedIntercept` exactly like `chat_screen.dart` does (route = `MedBridge.route`,
  red-flag choice, redFlagAction, confirm/dial family) but `say` = `SaarthiBridge.speakLocal`.
  Show replies as large cards.
- If `MedIntercept` returns not handled: if text names no saved medicine → "I don't have this
  medicine saved. You can read its label, or ask your doctor." + **Read the label** button
  (→ `runMedScan(camera: true)`); otherwise show the decline line from TemplateLines.
- Voice: use `SaarthiBridge.listenAndTranscribe(lang)`; use only its on-device `text`. If it
  returns only `wav` (needs cloud STT), do **not** upload: show "Please type the name" and focus
  the text field.
- **Never** call `SaarthiBackendApi` from this screen.
- Wire "Check a medicine" card → push `MedCheckScreen`.
- Tests: red-flag text shows `RedFlagCard`; saved name answers from route; unknown name offers
  scan; wav-only voice result does not call the backend (inject a fake api and assert zero calls).

### Step 7 — Safety, privacy, docs
- Add a test (Dart) that scans the new Dart files for `debugPrint(`/`print(` and a Kotlin test
  (or a simple source check) that new `companion/med/scan/*.kt` files contain no `Log.`.
- `docs/PRIVACY.md`: rows "Medicine label photo" (on device only, deleted right after reading,
  never sent) and "Medicine check" (answered on the phone; voice only if on-device recognition).
- `docs/PLAY_POLICY.md`: no CAMERA/storage permission; system camera + Photo Picker.
- Update `docs/companion/MEDICINES_TAB_PLAN.md` status lines.

## Done means

- `cd mobile && dart analyze lib test` → no issues.
- `cd mobile && flutter test` → all pass (update goldens with `--update-goldens` only for
  screens you changed, then rerun without it).
- `cd mobile/android && ./gradlew.bat :app:testDebugUnitTest` → all pass.
- `cd mobile && flutter build apk --debug` succeeds.
- Manifest diff adds only the `FileProvider`; no new `<uses-permission>`.
- `grep` shows no network call reachable from the medicine scan/check code paths.
- Report: what changed per step, test counts, anything not verified on a phone. Then list the
  phone checks from plan section "Step 8" for the user to run (Samsung SM-S721B; install with
  `adb install -r` keeps data but turns Saarthi's Accessibility service off — tell the user).

## Do not

- Add `camera`, `image_picker`, `google_mlkit_*` or any new pub/Gradle dependency except
  `androidx.exifinterface` and `androidx.activity` if not already present.
- Call any LLM, vision or TTS cloud API with medicine data.
- Store photos or OCR text in prefs, files, history or the family outbox.
- Change guidance-engine code (`resolve/`, `session/`, `accessibility/`) or the dark palette.
- Push, open a PR, or reinstall the app on the phone without asking.
