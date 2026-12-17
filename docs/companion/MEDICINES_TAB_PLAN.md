# Medicines tab: implementation plan

Status: plan, not started. Branch: `companion-layer`. Written 2026-12-11.

The Medicines tab (`mobile/lib/features/medicines/medicines_screen.dart`) has four cards. Today
only "Set a medicine reminder" does real work (the add form). The other three open a chat that
asks for a Google Lens guide. This plan makes all four work on the phone itself.

## 1. What already exists (reuse, do not rebuild)

| Piece | Where | What it gives us |
|---|---|---|
| Reminder engine | `android/.../companion/med/ReminderEngine.kt`, `ReminderSchedule.kt`, `AlarmWakeScheduler.kt`, `ReminderNotifier.kt`, `MedReminderActivity.kt` | Saved reminders, exact alarms, full-screen reminder, dose log (due / taken / snoozed) |
| Reminder model + rules | `MedModel.kt` | `MedReminder{id,label,purpose,times(min),days,source,active}`; labels may not hold digit runs |
| Phone-only medicine answers | `MedQuestionRouter.kt`, `RedFlagDetector.kt` | Red flag first, "did I take it?", "I took it", label-only answers, safe medical decline. No LLM |
| Flutter bridge | `lib/companion/med/med_bridge.dart` | `med.list / upsert / remove / route / redFlagAction / dialFamily / status / exactAlarms` |
| Add form | `lib/companion/med/med_add_dialog.dart` | `addMedicineReminder()` (form, save, exact-alarm ask) |
| Medicine chat intercept | `lib/companion/med/med_intercept.dart`, `red_flag_card.dart` | Red-flag card (108 / call family), decline with "call family" |
| On-device OCR | `android/.../perception/ocr/PpOcrV5Engine.kt`, `OcrModelStore.kt`, `OcrScriptRouter.kt` | PP-OCRv5, Latin + Devanagari + Tamil, models downloaded on demand and SHA-checked |
| Privacy rules | `docs/PRIVACY.md` row "Local Medicine Reminders", `docs/decisions.md` D10/D11 | Prescriptions and conversations never leave the phone; medical questions get a warm decline |

## 2. Decisions needed before coding

These change what we build. Recommended choice first.

- **D1. What "use" and "how to take it" may say.**
  1. *(Recommended)* Only what is **printed on the label** plus what the family **saved** (purpose, times). No drug knowledge from an AI. Matches D10 and the safety card on the screen.
  2. A small, reviewed offline list of common medicines (name → plain purpose). Needs a pharmacist review per language.
  3. Ask the backend LLM. **Not recommended:** medical advice risk, and the label text would leave the phone.
- **D2. Voice for medicine content.**
  1. *(Recommended)* Read label text with the **on-device** Android voice only. Sarvam would send the label text to the backend, which breaks "prescriptions never leave the device".
  2. Sarvam with a one-time consent ("Read medicine labels with the natural voice? The text is sent to Saarthi's server.").
- **D3. OCR model download.** The models are downloaded on first use. Recommended: download on first tap with a progress line, and on Wi-Fi only unless the user agrees.

The rest of this plan assumes D1 = 1, D2 = 1, D3 = recommended.

## 3. User flows

### 3.1 Read a medicine label (camera)
1. Tap card → phone camera opens (system camera app, no CAMERA permission needed).
2. User photographs the strip → "Reading the label…" (on-device OCR, target < 4 s).
3. **Result screen** shows: the medicine name (big), strength, the printed instructions ("Take one tablet daily after food" only if printed), expiry with a green/red chip, and a "This is your BP medicine, next at 8:00 pm" line when it matches a saved reminder.
4. Buttons: **Read aloud**, **Set a reminder for this** (form prefilled), **Take another photo**.
5. Low confidence → "I couldn't read it clearly. Try in better light, hold the strip flat." with **Try again**.

### 3.2 Read from a photo (gallery)
Same as 3.1, but opens the Android Photo Picker (no storage permission) instead of the camera.

### 3.3 Check a medicine
A small screen, not the general chat:
- A big mic button plus a text field: "Say the medicine name or your question."
- Saved medicines as chips ("Amlo", "Thyronorm"), tap = check that one.
- The answer comes from `med.route`:
  - RED_FLAG → existing red-flag card.
  - ANSWER → saved purpose, times, taken today.
  - DECLINE → the warm decline with "Call <family>" / "Read the label" buttons.
  - Unknown name → "I don't have this medicine saved. You can read its label or ask your doctor." with **Read the label**.
- Nothing is sent to the backend (same rule as the chat intercept).

### 3.4 Set a medicine reminder (finish what exists)
- Today's list: each medicine with times and **today's status** (Due 8:00 / Taken / Missed), a "From family" tag for family-added ones.
- Tap a reminder → edit (label, purpose, times, days); delete with a confirm.
- Add form gains: **several times a day** and **days of the week** (the engine already supports both).
- Banner when exact alarms are off: "Reminders may ring late. Turn on" (reuse `exactAlarms` / `askExactAlarms`).

## 4. Build steps

Each step is a separate commit with its tests. Steps 1, 2, 4 and 6 can run in parallel; 2 → 3 → 5 are in order.

### Step 1. Reminders card complete (Flutter + small native)
- `medicines_screen.dart`: replace the plain list with `_TodayList` (status per dose).
- Native: confirm what `med.status` returns; if it has no per-dose state for today, add `med.today` → `[{reminderId, label, timeMin, state: due|taken|snoozed|missed, source}]` in `MedBridge.kt` from `ReminderEngine`.
- `med_add_dialog.dart`: times list (add/remove time rows), weekday chips, edit mode (`initial: MedReminderInfo?`). `MedBridge.upsert` already takes `times` and `days`.
- Tests: Kotlin `MedBridgeTodayTest`; Flutter dialog edit/multi-time tests; Medicines list states.

### Step 2. Image intake (native, no new permissions)
- New `android/.../companion/med/scan/MedImageIntake.kt` + MethodChannel methods `medscan.takePhoto` and `medscan.pickPhoto` in `MainActivity`/`SaarthiHostApiImpl`:
  - takePhoto: `ActivityResultContracts.TakePicture` into `cacheDir/medscan/<uuid>.jpg` through a `FileProvider` (add `<provider>` + `res/xml/medscan_paths.xml`). No `CAMERA` permission: the system camera app takes the photo.
  - pickPhoto: `ActivityResultContracts.PickVisualMedia(ImageOnly)` (Android Photo Picker; works without storage permission).
  - Decode with `inSampleSize` to ≤ 1600 px long side, apply EXIF rotation, convert to `PixelFrame`.
  - Delete the file right after decoding; never keep the photo.
- Return to Flutter only an opaque `scanId`; the pixels stay native.
- Tests: Robolectric decode/rotation with fixture JPEGs; cancel returns `null`.

### Step 3. OCR on the photo
- New `MedLabelReader.kt`: wraps `PpOcrV5Engine.recognize(frame, scripts = {LATIN, DEVANAGARI, TAMIL})`.
  - If < 3 lines are found, retry at 90°/270° (strips are often photographed sideways).
  - Timeout 8 s; ensure models via `OcrModelStore` (D3); return `MODEL_NOT_AVAILABLE` so the UI can offer the download.
- The OCR text never leaves the phone and is never logged (same rule as `MedQuestionRouter`).
- Tests: engine fake returning fixed lines; rotation retry; timeout path.

### Step 4. Label parser (pure Kotlin, most tests here)
- New `MedLabelParser.kt` → `MedLabelInfo{name, altName, strength, form, printedDirections[], expiry: YearMonth?, expired, mfg, confidence}`:
  - **name:** tallest box among the top text lines, skipping words like "Tablets IP", "Rx only", "Schedule H" and company names (keep a small stop-list).
  - **strength:** `(\d+(\.\d+)?)\s?(mg|mcg|g|ml|IU)`.
  - **form:** tablet / capsule / syrup / drops / injection / ointment (en + hi + ta words).
  - **printedDirections:** lines with "take", "dose", "daily", "after food", "before food", "खाने", "உணவு". Shown and read **as printed**, never rewritten.
  - **expiry:** `EXP`, `Exp. Date`, `Use before` + `MM/YYYY`, `MM/YY`, `MMM YYYY`; `expired` = before this month.
  - Ignore and never show: batch numbers, MRP, licence numbers, barcodes.
- `matchSaved(info, reminders)`: normalized name or alt-name equals a saved label (reuse `RedFlagRules.normalize`).
- `labelForReminder(info)`: name with digit runs removed ("Amlodipine 5 mg" → "Amlodipine"), as `MedModel` requires.
- Tests: about 25 synthetic label fixtures (en/hi/ta, sideways, glare-missing lines, expired, no expiry, combination drugs). Never real patient photos in the repo.

### Step 5. Result screen (Flutter)
- `lib/features/medicines/med_scan_flow.dart`: `takePhoto/pickPhoto → read → MedLabelResultScreen`.
- `MedLabelResultScreen`: name 32 bold, strength/form row, "Printed on the label" card, expiry chip (red "Expired in 08/2025" with "Do not take it. Ask your doctor or pharmacist."), saved-match line, buttons Read aloud / Set a reminder for this / Try again, and the same "For your safety" card.
- Read aloud → new bridge flag `speakLocal(text, lang)` that skips `NeuralVoicePlayer` (D2) in `TtsSpeaker.kt`.
- "Set a reminder for this" → `showAddMedicineDialog` with `initialLabel` and the purpose from a saved match.
- Wire cards: Read a medicine label → `takePhoto` flow; Read from a photo → `pickPhoto` flow. Remove the Google Lens prompts.
- Tests: widget tests for every result state (good, low confidence, expired, saved match, model missing); goldens en/ta/hi.

### Step 6. Check a medicine screen (Flutter)
- `lib/features/medicines/med_check_screen.dart`: mic + text field + saved chips; uses `MedIntercept` with `MedBridge.route` exactly as the chat does, so red flags and declines behave the same.
- Voice: `SaarthiBridge.listenAndTranscribe` → on-device text when available. If only cloud speech-to-text is available, say so once ("Your words go to Saarthi's server to be understood") and keep the text field as the offline path.
- Unknown medicine → offer **Read the label** (opens Step 5 flow).
- Wire the card: Check a medicine → `MedCheckScreen`.
- Tests: red flag shows the card; saved name answers; unknown name offers scan; nothing calls `SaarthiBackendApi`.

### Step 7. Safety and privacy pass
- Test-time grep: no medicine text in logs (`Log.`/`debugPrint`) in the new files.
- `docs/PRIVACY.md`: add rows "Medicine label photo" (on device, deleted after reading, never sent) and "Medicine check" (phone only).
- `docs/PLAY_POLICY.md`: note no CAMERA / storage permission (system camera + Photo Picker).
- Template lines (en/ta/hi) for all new spoken text go through `TemplateLines`; Tamil/Hindi lines get a native-speaker review flag like the existing medicine strings.

### Step 8. On-phone checks (Samsung SM-S721B, Redmi if available)
1. Photograph a real strip in good light → name and expiry correct, Read aloud uses the local voice, airplane mode still works.
2. Sideways photo → read after rotation retry.
3. Expired strip → red chip and warning.
4. Gallery photo → same result.
5. Check: "what is Amlo for" (saved) → saved purpose; "chest pain" → red-flag card; unknown name → scan offer.
6. Reminder with two times and weekdays → rings on time; Taken shows in today's list.
7. First use with no OCR models → download prompt, then works.

## 5. Order and size

| Step | Size | Depends on |
|---|---|---|
| 1 Reminders complete | M | — |
| 2 Image intake | S | — |
| 3 OCR on photo | S | 2 |
| 4 Label parser | M | — (fixtures only) |
| 5 Result screen + wiring | M | 3, 4 |
| 6 Check screen | M | — |
| 7 Safety/privacy docs + checks | S | 5, 6 |
| 8 Phone checks | S | all |

## 6. Risks

- **OCR quality on foil strips** (glare, curved text). Mitigation: rotation retry, "hold flat, avoid light reflection" tip, honest low-confidence state; never guess a name.
- **Wrong name read** could mislead. Mitigation: always show the photo thumbnail next to the result, show confidence, never give advice, and keep the doctor line visible.
- **Model download size** on mobile data (D3).
- **Tamil/Hindi label text** is rarer on Indian strips (mostly English); parser must still handle Hindi/Tamil instructions on syrups and Ayurvedic products.
