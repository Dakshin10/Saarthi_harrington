# Known limitations

- **Nothing here has run on a phone or with a real model.** Tests use fakes, saved screens and saved
  answers.
- "Done" needs a proof. In the saved Action answers 13 of 14 "done" named no element, because the old
  prompt did not ask for one. How often the new prompt gets one is unknown. If it is rare, runs that
  succeeded will end as "I could not check".
- The new app needs this branch's backend: the older one refuses the fields `paused_ms` and
  `disabled`.
- The window layers behind `WindowCover` and the times in `PageSettled` are reasoned, not measured.
- The second try at reading an answer on the phone (`PhoneClipReader`, `RecorderGuideMic`), the line "I
  could not understand that" and the overlay side of "I can't find it" have no automated test. The
  message of commit `2c683dd` says the speech part is tested with fakes; that is wrong.
- The phone can read a recording itself only on Android 13 and later, and only if its speech service
  accepts recordings.
- A page that gives Android no text (drawn or protected pages) still cannot be used. It is now
  explained, not solved; the solution is pictures, which are paused.
- The new lines in Indian languages were not checked by native speakers.
- The hint that a ride's place is not on the page works for names in Latin letters only.
- A repeated message is recognised only while the session's state is kept, and only over HTTP.
- `mypy --strict` reports 170 errors in `app/agent` and `app/safety`, the same number as before.
- The code of the Skydive-style surface is unchanged.
