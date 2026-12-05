# /// script
# requires-python = "==3.13.*"
# dependencies = [
#   "sherpa-onnx",
#   "numpy",
#   "sounddevice; sys_platform == 'darwin'",
#   "catap; sys_platform == 'darwin'",
#   "PyAudioWPatch; sys_platform == 'win32'",
# ]
# ///

import argparse
import collections
import difflib
import http.server
import json
import os
import queue
import secrets
import shutil
import subprocess
import sys
import tarfile
import threading
import time
import urllib.request
import wave
import webbrowser
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

RELEASE = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
MODEL = "sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8"
DEFAULT_DIR = Path.home() / "Documents" / "Meeting notes"
STATE = Path.home() / ".meeting-notetaker.json"
RATE = 16000
PAGE = Path(__file__).parent / "page.html"


def say(msg):
    print(msg, file=sys.stderr, flush=True)


def fetch(url, name):
    r = urllib.request.urlopen(url)
    total, seen = int(r.headers.get("Content-Length", 0)), [0, -1]

    def read(n=-1):
        chunk = r.read(n)
        seen[0] += len(chunk)
        if total and seen[0] * 10 // total != seen[1]:
            seen[1] = seen[0] * 10 // total
            say(f"  {name}: {seen[0] / 1e6:.0f} of {total / 1e6:.0f} MB")
        return chunk

    return SimpleNamespace(read=read)


def setup(d):
    tools = d / ".tools"
    tools.mkdir(parents=True, exist_ok=True)
    if not (tools / "silero_vad.onnx").exists():
        say("Downloading the pause detector")
        urllib.request.urlretrieve(RELEASE + "silero_vad.onnx", tools / "silero_vad.part")
        (tools / "silero_vad.part").replace(tools / "silero_vad.onnx")
    if not (tools / MODEL / "tokens.txt").exists():
        say("Downloading and unpacking the speech model (about 490 MB)")
        part = tools / ".part"
        shutil.rmtree(part, ignore_errors=True)
        with tarfile.open(fileobj=fetch(RELEASE + MODEL + ".tar.bz2", "speech model"), mode="r|bz2") as t:
            t.extractall(part, filter="data")
        shutil.rmtree(tools / MODEL, ignore_errors=True)
        (part / MODEL).replace(tools / MODEL)
        shutil.rmtree(part)
    say(f"Ready: {tools}")


def to_mono(data, dtype, channels, scale=1.0):
    import numpy as np

    x = np.frombuffer(data, dtype=dtype).astype(np.float32) / scale
    return x.reshape(-1, channels).mean(axis=1) if channels > 1 else x


def resampler(rate):
    import numpy as np

    if rate == RATE:
        return lambda x: x
    step, k = rate / RATE, max(1, round(rate / RATE))
    s = {"tail": np.zeros(k - 1, np.float32), "prev": np.zeros(0, np.float32), "pos": 0.0}

    def f(x):
        x = np.concatenate([s["tail"], x])
        s["tail"] = x[len(x) - (k - 1):]
        x = np.concatenate([s["prev"], np.convolve(x, np.ones(k) / k, "valid")])
        pos = np.arange(s["pos"], len(x) - 1, step)
        nxt = pos[-1] + step if len(pos) else s["pos"]
        s["prev"], s["pos"] = x[int(nxt):], nxt - int(nxt)
        return np.interp(pos, np.arange(len(x)), x).astype(np.float32)

    return f


def read_wav(path, q, stop, fast):
    import numpy as np

    with wave.open(str(path)) as w:
        rate, ch, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
        fix, start, n = resampler(rate), time.time(), 0
        while not stop.is_set() and (data := w.readframes(rate // 10)):
            if width == 1:
                x = to_mono(data, "u1", ch, 128) - 1
            elif width == 3:
                b = np.zeros((len(data) // 3, 4), "u1")
                b[:, 1:] = np.frombuffer(data, "u1").reshape(-1, 3)
                x = to_mono(b.tobytes(), "<i4", ch, 2**31)
            else:
                x = to_mono(data, {2: "<i2", 4: "<i4"}[width], ch, 2 ** (8 * width - 1))
            q.put(("Them", fix(x), None))
            n += len(data) // (width * ch)
            if not fast:
                time.sleep(max(0, start + n / rate - time.time()))
    q.put(("Them", None, None))


def open_devices(q):
    closers, inputs = [], []

    def opened(label, open_one):
        try:
            closers.append(open_one())
            inputs.append(label)
        except Exception as e:
            say(f"Recording without {'the microphone' if label == 'You' else 'the call audio'}: {e}")

    if sys.platform == "darwin":
        import catap
        import sounddevice as sd

        def mic():
            s = sd.InputStream(
                channels=1, dtype="float32", samplerate=RATE, blocksize=RATE // 10,
                callback=lambda indata, frames, t, status: q.put(("You", indata[:, 0].copy(), time.time())),
            )
            s.start()
            return lambda: (s.stop(), s.close())

        def call_audio():
            fix = {}

            def on_buffer(b):
                f = b.format
                if f.is_float:
                    dtype, scale = "<f4", 1.0
                else:
                    dtype, scale = {16: "<i2", 32: "<i4"}[f.bits_per_sample], 2.0 ** (f.bits_per_sample - 1)
                if f.sample_rate not in fix:
                    fix[f.sample_rate] = resampler(int(f.sample_rate))
                q.put(("Them", fix[f.sample_rate](to_mono(b.data, dtype, f.num_channels, scale)), time.time()))

            tap = catap.record_system_audio(mono=True, on_buffer=on_buffer)
            tap.start()
            return tap.stop

        opened("You", mic)
        opened("Them", call_audio)

    elif sys.platform == "win32":
        import pyaudiowpatch as pyaudio

        p = pyaudio.PyAudio()

        def stream(label, device):
            def open_one():
                dev = device()
                rate, ch = int(dev["defaultSampleRate"]), dev["maxInputChannels"]

                def cb(in_data, frame_count, time_info, status, fix=resampler(rate)):
                    q.put((label, fix(to_mono(in_data, "<i2", ch, 32768)), time.time()))
                    return (in_data, pyaudio.paContinue)

                s = p.open(format=pyaudio.paInt16, channels=ch, rate=rate, frames_per_buffer=1024,
                           input=True, input_device_index=dev["index"], stream_callback=cb)
                return lambda: (s.stop_stream(), s.close())
            return open_one

        opened("You", stream("You", lambda: p.get_default_wasapi_device(d_in=True)))
        opened("Them", stream("Them", p.get_default_wasapi_loopback))
        closers.append(p.terminate)

    else:
        sys.exit("Live recording works on macOS and Windows. Use --file on this computer.")

    if not inputs:
        sys.exit("Neither the microphone nor the call audio could be opened.")

    def stop():
        for close in closers:
            close()
        q.put(("You", None, None))
        q.put(("Them", None, None))

    return stop


def words(text):
    return ["".join(c for c in w.lower() if c.isalnum()) for w in text.split()]


def without_echo(text, heard):
    tokens, mine = text.split(), words(text)
    heard = [w for w in heard if w]
    if not heard or not tokens:
        return text
    blocks = [b for b in difflib.SequenceMatcher(None, mine, heard, autojunk=False).get_matching_blocks() if b.size]
    same, longest = sum(b.size for b in blocks), max((b.size for b in blocks), default=0)
    if longest >= min(3, len(tokens)) and (
            same >= 0.6 * len(tokens) or (len(tokens) <= 8 and same >= 0.5 * len(tokens))):
        return None
    if longest < 5:
        return text
    echo = [False] * len(tokens)
    for b in blocks:
        if b.size >= 3:
            echo[b.a:b.a + b.size] = [True] * b.size
    kept, run = [], []
    for token, is_echo in zip(tokens + [""], echo + [True]):
        if not is_echo:
            run.append(token)
            continue
        if len(run) >= 4:
            kept.append(" ".join(run))
        run = []
    return " ... ".join(kept) or None


def page_state(folder):
    def read(name):
        try:
            return (folder / name).read_text(encoding="utf-8")
        except OSError:
            return ""

    try:
        status = json.loads(read("status.json") or "{}")
    except ValueError:
        status = {}
    return {"name": folder.name, "folder": str(folder.resolve()), "now": time.time(), "status": status,
            "transcript": read("transcript.md").splitlines()[-60:], "notes": read("notes.md")}


def serve(folder):
    token, port = secrets.token_urlsafe(16), None

    class Page(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def answer(self, code, body=b"", kind="text/plain; charset=utf-8"):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def ours(self, name):
            return (self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")
                    and self.path == f"/{token}/{name}")

        def do_GET(self):
            if self.ours(""):
                self.answer(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            elif self.ours("state"):
                self.answer(200, json.dumps(page_state(folder)).encode(), "application/json")
            else:
                self.answer(404)

        def do_POST(self):
            if not self.ours("end"):
                return self.answer(404)
            stop_file = folder / ".stop"
            if not stop_file.exists():
                stop_file.write_text("page", encoding="utf-8")
            self.answer(200, b"{}", "application/json")

    try:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Page)
    except OSError:
        return None
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{port}/{token}/"


def record(folder, tools, file, fast):
    page = serve(folder)
    import numpy as np
    import sherpa_onnx

    q, stop, t0 = queue.Queue(), threading.Event(), time.time()
    if file:
        threading.Thread(target=read_wav, args=(file, q, stop, fast), daemon=True).start()
        labels, close = {"Them"}, stop.set
    else:
        labels, close = {"You", "Them"}, open_devices(q)

    vads, status_file, last_status = {}, folder / "status.json", 0.0

    def write_status(state, ended_by=None):
        doc = {"state": state, "at": time.time(), "startedAt": t0, "page": page, "inputs": {
            label: {"levels": v["levels"], "isSpeaking": v["vad"].is_speech_detected(), "heardAt": v["heard"]}
            for label, v in vads.items()}}
        if ended_by:
            doc["endedBy"] = ended_by
        part = folder / "status.json.part"
        part.write_text(json.dumps(doc), encoding="utf-8")
        part.replace(status_file)

    write_status("starting")
    m = tools / MODEL
    asr = sherpa_onnx.OfflineRecognizer.from_transducer(
        str(m / "encoder.int8.onnx"), str(m / "decoder.int8.onnx"), str(m / "joiner.int8.onnx"),
        str(m / "tokens.txt"), num_threads=min(4, os.cpu_count() or 1), decoding_method="greedy_search",
        model_type="nemo_transducer",
    )
    cfg = sherpa_onnx.VadModelConfig()
    cfg.silero_vad.model = str(tools / "silero_vad.onnx")
    cfg.sample_rate = RATE
    win = cfg.silero_vad.window_size
    out = open(folder / "transcript.md", "a", encoding="utf-8")
    held, heard = [], collections.deque()

    def write(at, label, text):
        out.write(f"[{at}] {label}: {text}\n")
        out.flush()

    def clock(v, n):
        at = v["marks"][-1][1]
        for end, t in reversed(v["marks"]):
            if end < n:
                break
            at = t - (end - n) / RATE
        return at

    def stamp(t):
        return datetime.fromtimestamp(t).strftime("%H:%M:%S")

    def release(final=False):
        them, now = vads.get("Them"), time.time()
        while heard and heard[0][1] < now - 300:
            heard.popleft()
        while held:
            start, end, text = held[0]
            settled = them is None or "Them" not in labels or (q.empty() and now - them["at"] > 3) or (
                them["at"] >= end + 1 and not them["vad"].is_speech_detected())
            if not (final or settled or now >= end + 45):
                break
            held.pop(0)
            text = without_echo(text, [w for s, e, ws in heard if e >= start - 5 and s <= end + 5 for w in ws])
            if text:
                write(stamp(start), "You", text)

    def drain(label):
        v = vads[label]
        while not v["vad"].empty():
            seg = v["vad"].front
            s = asr.create_stream()
            s.accept_waveform(RATE, seg.samples)
            asr.decode_stream(s)
            text = s.result.text.strip()
            if text and file:
                sec = int(seg.start / RATE)
                write(f"{sec // 3600:02d}:{sec // 60 % 60:02d}:{sec % 60:02d}", label, text)
            elif text:
                start, end = clock(v, seg.start), clock(v, seg.start + len(seg.samples))
                if label == "Them":
                    heard.append((start, end, words(text)))
                    write(stamp(start), label, text)
                else:
                    held.append((start, end, text))
            v["vad"].pop()

    stop_file, stopping, ended_by = folder / ".stop", False, "file" if file else "stop"
    while labels:
        if not stopping and stop_file.exists():
            stopping = True
            close()
        if time.time() - last_status >= 0.5:
            last_status = time.time()
            for v in vads.values():
                v["levels"] = (v["levels"] + [round(v["peak"], 4)])[-16:]
                v["peak"] = 0.0
            write_status("recording")
        release()
        try:
            label, x, at = q.get(timeout=0.2)
        except queue.Empty:
            continue
        if label not in vads:
            vads[label] = {"vad": sherpa_onnx.VoiceActivityDetector(cfg, buffer_size_in_seconds=60),
                           "buf": np.zeros(0, np.float32), "levels": [], "peak": 0.0, "heard": None,
                           "n": 0, "at": 0.0, "marks": collections.deque([(0, t0)])}
        v = vads[label]
        if x is None:
            labels.discard(label)
            v["vad"].accept_waveform(np.concatenate([v["buf"], np.zeros(win, np.float32)])[:win])
            v["vad"].flush()
        else:
            if len(x):
                v["peak"] = max(v["peak"], float(np.abs(x).max()))
            v["n"] += len(x)
            if at is not None:
                v["at"] = at
                v["marks"].append((v["n"], at))
                while v["marks"][0][1] < at - 300:
                    v["marks"].popleft()
            v["buf"] = np.concatenate([v["buf"], x])
            while len(v["buf"]) >= win:
                v["vad"].accept_waveform(v["buf"][:win])
                v["buf"] = v["buf"][win:]
            if v["vad"].is_speech_detected():
                v["heard"] = time.time()
        drain(label)
    release(final=True)
    out.close()
    if stopping:
        ended_by = stop_file.read_text(encoding="utf-8").strip() or "stop"
    write_status("ended", ended_by)
    stop_file.unlink(missing_ok=True)


def alive(pid):
    if os.name == "nt":
        import ctypes

        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)
        if not h:
            return False
        code = ctypes.c_ulong()
        k.GetExitCodeProcess(h, ctypes.byref(code))
        k.CloseHandle(h)
        return code.value == 259
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    try:
        return Path(f"/proc/{pid}/stat").read_text().split(") ")[1][0] != "Z"
    except OSError:
        return True


def state():
    if not STATE.exists():
        sys.exit("No meeting has been started yet.")
    return json.loads(STATE.read_text())


def start(d, name, file, fast, show):
    tools = d / ".tools"
    if not (tools / MODEL / "tokens.txt").exists():
        sys.exit(f"Run setup first: uv run {Path(__file__).name} setup --dir \"{d}\"")
    when = datetime.fromtimestamp(Path(file).stat().st_mtime) if file else datetime.now()
    folder = d / f"{when:%Y-%m-%d %H%M} {name}".strip()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "transcript.md").touch()
    (folder / "status.json").unlink(missing_ok=True)
    cmd = [sys.executable, str(Path(__file__).resolve()), "record", str(folder), str(tools)]
    if file:
        cmd += ["--file", str(Path(file).resolve())] + (["--fast"] if fast else [])
    log = open(folder / "recorder.log", "a")
    if os.name == "nt":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=log, creationflags=flags)
    else:
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
    STATE.write_text(json.dumps({"folder": str(folder), "pid": p.pid}))
    page, deadline = None, time.time() + 30
    while page is None and time.time() < deadline and alive(p.pid):
        try:
            page = json.loads((folder / "status.json").read_text(encoding="utf-8")).get("page")
        except (OSError, ValueError):
            pass
        if page is None:
            time.sleep(0.2)
    print(folder)
    if page:
        print(f"page: {page}")
        if show:
            webbrowser.open(page)


def wait(since):
    s = state()
    transcript, begin = Path(s["folder"]) / "transcript.md", time.time()
    while True:
        lines = transcript.read_text(encoding="utf-8").splitlines() if transcript.exists() else []
        new, ended = lines[since:], not alive(s["pid"])
        waited = time.time() - begin
        if ended or (new and waited >= 15) or waited >= 50:
            break
        time.sleep(1)
    for line in new:
        print(line)
    why = ""
    if ended:
        try:
            by = json.loads((Path(s["folder"]) / "status.json").read_text(encoding="utf-8")).get("endedBy")
        except (OSError, ValueError):
            by = None
        where = {"panel": " in the panel", "page": " on the meeting page"}.get(by)
        why = "  (the recorder has ended" + (f": the person pressed End meeting{where})" if where else ")")
    print(f"next: {len(lines)}{why}")


def stop():
    s = state()
    folder = Path(s["folder"])
    if alive(s["pid"]):
        (folder / ".stop").touch()
        deadline = time.time() + 120
        while alive(s["pid"]) and time.time() < deadline:
            time.sleep(0.2)
    print(folder)


def main():
    ap = argparse.ArgumentParser(description='Meeting recorder: setup | start | wait | stop. Transcribes on this computer; no audio is saved.')
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("setup", help="download the speech model")
    p.add_argument("--dir", type=Path, default=DEFAULT_DIR, help="notes folder")
    p = sub.add_parser("start", help="start recording in the background and print the meeting folder")
    p.add_argument("--dir", type=Path, default=DEFAULT_DIR, help="notes folder")
    p.add_argument("--name", default="Meeting", help="meeting name")
    p.add_argument("--file", help="transcribe this WAV recording instead of the microphone and call audio")
    p.add_argument("--fast", action="store_true", help="with --file, go as fast as the computer can")
    p.add_argument("--open", action="store_true", help="open the meeting page in the browser")
    p = sub.add_parser("wait", help="print new transcript lines (returns within a minute)")
    p.add_argument("--since", type=int, default=0, help="line to start from (the last 'next:' value)")
    sub.add_parser("stop", help="end the recording and print the meeting folder")
    p = sub.add_parser("record")
    p.add_argument("folder", type=Path)
    p.add_argument("tools", type=Path)
    p.add_argument("--file")
    p.add_argument("--fast", action="store_true")
    a = ap.parse_args()
    if a.cmd == "setup":
        setup(a.dir.expanduser())
    elif a.cmd == "start":
        start(a.dir.expanduser(), a.name, a.file, a.fast, a.open)
    elif a.cmd == "wait":
        wait(a.since)
    elif a.cmd == "stop":
        stop()
    else:
        record(a.folder, a.tools, a.file, a.fast)


if __name__ == "__main__":
    main()
