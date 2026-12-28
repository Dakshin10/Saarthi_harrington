"""Shows where Sico-GUI would tap on a screenshot. Needs only Python; nothing leaves this laptop.

Start llama-server with the model first, then:  python sico_test.py
The instructions in backend/app/llm/sico_system_prompt.txt are Microsoft's (github.com/microsoft/Sico, MIT License).
"""
import csv, datetime, json, os, re, shutil, subprocess, sys, time, urllib.error, urllib.request, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.environ.get("SICO_URL", "http://127.0.0.1:8080") + "/v1/chat/completions"
PORT = 7870
SYSTEM = open(os.path.join(HERE, "..", "..", "backend", "app", "llm", "sico_system_prompt.txt"), encoding="utf-8").read().strip()
RESULTS = os.path.join(HERE, "..", "..", "debug_runs", "sico_screenshots.csv")


def in_words(a):
    """The answer in plain English, and the places to mark."""
    kind, at = a.get("action_type"), a.get("coordinate")
    if kind in ("click", "double_tap", "long_press") and at:
        return {"click": "Tap here", "double_tap": "Tap twice here", "long_press": "Press long here"}[kind], [at]
    if kind == "drag":
        return "Drag from one mark to the other", [a["start_coordinate"], a["end_coordinate"]]
    if kind == "status":
        return ("The task is finished" if a.get("goal_status") == "complete" else "It says this cannot be done"), []
    fixed = {"navigate_home": "Go to the home screen", "navigate_back": "Go back", "wait": "Wait", "keyboard_enter": "Press Enter"}
    if kind in fixed:
        return fixed[kind], []
    if kind == "scroll":
        return "Scroll " + str(a.get("direction")), []
    if kind == "input_text":
        return "Type: " + str(a.get("text")), []
    if kind == "answer":
        return "Answer: " + str(a.get("text")), []
    return "Unknown answer: " + json.dumps(a), []


def ask(q):
    done = f"1. {q['history']}" if q.get("history") else ""
    text = q["task"] if q.get("free") else f"Task:\n{q['task']}\n\nHistory:\n{done}".strip()
    messages = [{"role": "user", "content": [{"type": "text", "text": text},
                                             {"type": "image_url", "image_url": {"url": q["image"]}}]}]
    if not q.get("free"):
        messages.insert(0, {"role": "system", "content": SYSTEM})
    body = {"model": "sico", "messages": messages, "temperature": 0, "max_tokens": 2048,
            "chat_template_kwargs": {"enable_thinking": not q.get("free")}}
    began = time.time()
    try:
        r = urllib.request.Request(MODEL, json.dumps(body).encode(), {"Content-Type": "application/json"})
        m = json.load(urllib.request.urlopen(r, timeout=600))["choices"][0]["message"]
    except urllib.error.HTTPError as e:
        return {"error": f"The model server answered with an error ({e.code}): {e.read().decode(errors='replace')[:300]}"}
    except (OSError, KeyError, ValueError) as e:
        return {"error": f"No answer from the model at {MODEL}. Is llama-server running? ({type(e).__name__})"}
    seconds = round(time.time() - began, 1)
    out = m.get("content") or ""
    thought = m.get("reasoning_content") or ""
    if "</think>" in out:  # the thinking came in the same text
        before, out = out.rsplit("</think>", 1)
        thought = thought or before.replace("<think>", "").strip()
    if q.get("free"):
        return {"say": "Answer", "why": out.strip() or thought, "points": [], "seconds": seconds}
    call = re.search(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", out, re.S)
    try:
        action = json.loads(call.group(1))
        say, points = in_words(action)
    except (AttributeError, ValueError, KeyError):
        return {"say": "No usable answer", "why": (thought + "\n" + out).strip()[:1500], "points": [], "seconds": seconds}
    summary = re.search(r"<summary>(.*?)</summary>", out, re.S)
    why = [thought, summary.group(1) if summary else ""]
    return {"say": say, "why": "\n\n".join(w.strip() for w in why if w.strip()), "points": points, "seconds": seconds,
            "action": action, "summary": why[1].strip()}


def judge(q):
    os.makedirs(os.path.dirname(RESULTS), exist_ok=True)
    new = not os.path.exists(RESULTS)
    with open(RESULTS, "a", newline="", encoding="utf-8-sig" if new else "utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time", "right", "request", "answer", "seconds"])
        w.writerow([datetime.datetime.now().isoformat(timespec="seconds"), "yes" if q["right"] else "no", q["task"], q["say"], q["seconds"]])
    rows = list(csv.DictReader(open(RESULTS, encoding="utf-8-sig")))
    return f"{sum(r['right'] == 'yes' for r in rows)} of {len(rows)} right so far"


def phone():
    adb = shutil.which("adb") or os.path.join(os.environ.get("LOCALAPPDATA", ""), "Android", "Sdk", "platform-tools", "adb.exe")
    try:
        r = subprocess.run([adb, "exec-out", "screencap", "-p"], capture_output=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.stdout.startswith(b"\x89PNG") else None


class Page(BaseHTTPRequestHandler):
    port = PORT

    def send(self, body, kind="text/plain; charset=utf-8", code=200):
        body = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def mine(self):  # only this page may ask, not another website
        here = f"127.0.0.1:{self.port}"
        return self.headers.get("Host") == here and self.headers.get("Origin", "http://" + here) == "http://" + here

    def do_GET(self):
        if self.path != "/" or not self.mine():
            return self.send("not found", code=404)
        self.send(open(os.path.join(HERE, "page.html"), "rb").read(), "text/html; charset=utf-8")

    def do_POST(self):
        if not self.mine():
            return self.send("not allowed", code=403)
        data = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if self.path == "/ask":
            return self.send(json.dumps(ask(json.loads(data))), "application/json")
        if self.path == "/judge":
            return self.send(judge(json.loads(data)))
        if self.path == "/phone":
            shot = phone()
            return self.send(shot, "image/png") if shot else self.send("No phone found. Connect it and allow USB debugging.", code=503)
        self.send("not found", code=404)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print(f"Open http://127.0.0.1:{PORT}  (Ctrl+C stops it)")
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Page)
    if "--no-browser" not in sys.argv:
        webbrowser.open(f"http://127.0.0.1:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
