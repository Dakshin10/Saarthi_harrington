# Saarthi with Sico, without Gemini

Goal: a model that can run on the phone does the work, and Gemini in the cloud is only the backup.
This branch is the first step. **Sico runs on a laptop**, the phone is on the USB cable, and no cloud
model can be called.

The model is Sico-GUI-4B by Microsoft (MIT licence), in the 4-bit GGUF version of Xylolabs, run by
llama.cpp.

![Planned architecture](architecture.png)

## What happens in one step

1. The user's words become one clear English instruction (Sico, text only).
2. If Saarthi already knows the way, for example a settings page, it goes there without a model.
3. Private pages stop here. No picture is taken of a PIN, OTP or payment page that Saarthi recognises.
4. The server takes a picture of the phone over the cable. It is not stored and stays on this computer.
5. Sico gets the picture, the instruction and **facts from Android**: which names on the screen fit
   the request, and whether a switch is already on or off.
6. Its answer becomes a normal Saarthi step. All checks of Saarthi still apply: valid button, safety,
   final buttons, proof for "done".
7. Guide Mode shows the ring. Action Mode taps.

Three extra rules come from our own failed tests:

- A switch that is already as wanted is never pressed.
- Buttons such as Start, Add or Delete are pressed only when the request has a word for it. Otherwise
  Saarthi asks.
- Only words from the request are typed.

## Run it (Windows, PowerShell)

Needed: llama.cpp (`winget install llama.cpp`), the backend's `.venv`, Saarthi Dev built for port 8041,
and the phone on the cable.

    powershell -ExecutionPolicy Bypass -File scripts\sico_phone.ps1

Logs go to `debug_runs/`, which is not in git, because they hold text from the screen.

## Where the code is

| Part | File |
|---|---|
| Connection to the model | `backend/app/llm/sico.py` |
| Facts, picture, answer to step | `backend/app/agent/sico_step.py` |
| Microsoft's system prompt and licence | `backend/app/llm/sico_system_prompt.*` |
| Tests | `backend/tests/llm/test_sico.py` |
| Start | `scripts/sico_phone.ps1`, `scripts/sico_check.py` |
| Test with single screenshots | `tools/sico_screenshots/` |

## Limits today

- The model is not on the phone yet, and Saarthi's own logic still runs on the server.
- The picture comes over the cable, so this works only on a developer's computer.
- The time limits in `sico_phone.ps1` are longer than normal and are meant only for this test.
- The Gemini backup is not connected on this branch. That is on purpose: we want to see Sico alone.
