# Known limitations

- Tested once per task on one phone; see [REAL_DEVICE_ACCURACY_AUDIT.md](REAL_DEVICE_ACCURACY_AUDIT.md).
  The held-out tasks and most fixes were not run on the phone, because the model credit ran out.
- "My Files" opens Google Files, and the task is then called done.
- An app named "Aadhaar" in a list makes the whole settings page private, and the task is refused.
- A street address on a shop page is not masked before it goes to the model.
- "Done" needs a proof. In 53 runs 2 finished tasks were not recognised; both causes are fixed.
- The new app needs this branch's backend: the older one refuses the fields `paused_ms` and
  `disabled`.
- The window layers behind `WindowCover` and the times in `PageSettled` are reasoned, not measured.
- Fixed after `f13ad44`: the speech fallback and "I can't find it" now have automated tests.
- The phone can read a recording itself only on Android 13 and later, and only if its speech service
  accepts recordings.
- A page that gives Android no text (drawn or protected pages) still cannot be used. It is now
  explained, not solved; the solution is pictures, which are paused.
- The new lines in Indian languages were not checked by native speakers.
- The hint that a ride's place is not on the page works for names in Latin letters only.
- A repeated message is recognised only while the session's state is kept, and only over HTTP.
- `mypy --strict` reports 170 errors in `app/agent` and `app/safety`, the same number as before.
- The code of the Skydive-style surface is unchanged.
