# Saarthi with Sico

Goal: a model that can run on the phone looks at the screen and does the heavy work. The cloud is used as
little as possible. This branch, `feat/sico`, is the first step: **Sico runs on a laptop** and the phone is
on the USB cable.

| Document | What it holds |
|---|---|
| This page | How it works and how to run it |
| [FINDINGS.md](FINDINGS.md) | What we learned, in short |
| [TEST_LOG_2026-12-28.md](TEST_LOG_2026-12-28.md) | Everything: devices, model, each run, each fix, next steps |

**State on 29 December 2026:** an experiment. Four of six tasks in Guide Mode were finished. Action
Mode with Sico had one short run, which failed.

## Who does what

| Part | Job |
|---|---|
| Saarthi's rules | Known tasks without any model, safety, proof that a task is done |
| Gemini 3.1 Flash-Lite | Names the app and the usual way through it, once per task. Words only, never a picture |
| Sico-GUI-4B | Looks at the screen and picks the next step |
| Android | Names, places and switch states, more reliable than a picture |

Sico-GUI-4B is made by Microsoft (MIT licence, built on Qwen3.5-4B). We use the 4-bit GGUF version of
Xylolabs, run by llama.cpp.

## What happens in one step

1. The phone looks for the name of an installed app in the request.
2. The user's words become one clear English instruction (Sico, text only).
3. If Saarthi knows the task, for example a settings page, it goes there without a model.
4. Private pages stop here. No picture is taken of a PIN, OTP or payment page that Saarthi recognises.
5. For a new task Gemini is asked for the usual way. The answer is remembered for 30 days.
6. If Android clearly names the next step of that way, it is taken without a model.
7. Otherwise the server takes a picture of the phone over the cable. It is not stored and stays on this
   computer. Sico gets it with the instruction, the last steps and **facts from Android**.
8. The answer becomes a normal Saarthi step. All checks still apply: valid button, safety, final buttons,
   proof for "done".
9. Guide Mode shows the ring. Action Mode taps.

A diagram of this is in the [test log](TEST_LOG_2026-12-28.md#2-architecture).

Extra rules that come from our own failed tests:

- A switch that is already as wanted is never pressed.
- Buttons such as Start, Add or Delete are pressed only when the request has a word for it. Otherwise
  Saarthi asks.
- Only words from the request are typed.
- A press on Saarthi's own card is dropped.
- A place without a name gets a ring in Guide Mode and is never pressed in Action Mode.

## What leaves the computer

Only the restated request, and only to Gemini, for the way. Not sent: pictures, names from the screen, steps
that were taken, requests to write, call or pay, and requests with long numbers or quoted words.
`cloud_guard.py` blocks every other use of a cloud language model. If a voice service is set up, spoken
requests go to that service, as in the rest of Saarthi.

## Run it (Windows, PowerShell)

Needed: llama.cpp (`winget install llama.cpp`), the backend's `.venv`, Saarthi Dev built for port 8041, and the
phone on the cable. The first start of the model downloads about 3 GB.

1. Start the model in its own window and leave it open:

       llama-server -hf Xylolabs/Sico-GUI-4B-GGUF:Q4_K_M --jinja -c 8192 -np 1 --port 8080

2. For the planner, put `GEMINI_API_KEY` into `backend/.env`. This file is not in git.
3. Start Saarthi in a second window:

       $env:SICO_IMAGE_WIDTH = "540"
       powershell -ExecutionPolicy Bypass -File scripts\sico_phone.ps1

   Add `-NoGemini` to use Sico alone, with no cloud language model.
4. Open Saarthi Dev on the phone and type a request.

Logs go to `debug_runs/`, which is not in git, because they hold text from the screen.

| Setting | Default | Meaning |
|---|---|---|
| `LLM_PROVIDER` | – | `sico` switches this mode on |
| `SICO_BASE_URL` | `http://127.0.0.1:8080` | The model server; only this computer is allowed |
| `SICO_IMAGE_WIDTH` | 720 | Width of the picture. 540 was about twice as fast. Do not use 1080: it stopped the model on our laptop |
| `SICO_PLANNER` | `off` | `gemini` switches the planner on; the start script does this |
| `SICO_PLANNER_MODEL` | `gemini-3.1-flash-lite` | The model for the way |
| `SICO_ROUTES_PATH` | empty | File that keeps the ways between starts |

## Where the code is

| Part | File |
|---|---|
| Connection to the model | `backend/app/llm/sico.py` |
| Facts, picture, answer to step | `backend/app/agent/sico_step.py` |
| Way from Gemini, and following it by name | `backend/app/agent/route_hint.py` |
| Buttons that need a word in the request | `backend/app/agent/unasked.py` |
| Block for all other cloud calls | `backend/app/llm/cloud_guard.py` |
| Microsoft's system prompt and licence | `backend/app/llm/sico_system_prompt.*` |
| App names on the phone | `mobile/android/app/src/action/.../core/AppNames.kt` |
| Tests | `backend/tests/llm/test_sico.py`, `backend/tests/llm/test_route_hint.py` |
| Start | `scripts/sico_phone.ps1`, `scripts/sico_check.py` |
| Test with single screenshots | `tools/sico_screenshots/` |

## Limits today

- The model is not on the phone yet, and Saarthi's own logic still runs on the server.
- The picture comes over the cable, so this works only on a developer's computer.
- One Sico step takes 9 to 16 seconds.
- The time limits in `sico_phone.ps1` are longer than normal and are meant only for this test.

## The plan for later

This picture shows the earlier plan, with everything on the phone. It is not what runs today.

![Planned architecture](architecture.png)
