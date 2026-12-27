"""Container-aware HTTP TTS bridge for Drama 3 (DRAMA3_WORK_DIR)."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


PLUGIN_DIR = Path(__file__).resolve().parent.parent
HOST = os.environ.get("SERVE_HOST", "127.0.0.1")
PORT = int(os.environ.get("SERVE_PORT", "8094"))
CARD = os.environ.get("DRAMA3_CARD") or os.environ.get("MOATGATE_CARDS") or "0"
WORK_DIR = Path(os.environ.get("DRAMA3_WORK_DIR", str(PLUGIN_DIR / "engine")))
IN_CONTAINER = os.environ.get("DRAMA3_IN_CONTAINER") == "1" or Path("/run/.containerenv").exists()

_SECRET_SUBSTRINGS = (
    "PASSWORD", "PASSWD", "SECRET", "TOKEN", "API_KEY", "APIKEY",
    "PRIVATE_KEY", "ACCESS_KEY", "CREDENTIAL", "AUTH", "COOKIE",
    "OIDC", "JWT", "SIGNING_KEY",
)
_SAFE_ENV_EXACT = frozenset({
    "PATH", "HOME", "USER", "LOGNAME", "LANG", "TERM", "TZ", "SHELL",
    "TMPDIR", "TEMP", "TMP", "PYTHONPATH", "PYTHONUNBUFFERED",
    "PYTHONIOENCODING", "PYTHONDONTWRITEBYTECODE", "VIRTUAL_ENV",
    "LD_LIBRARY_PATH", "ARCH_NAME",
    "OMP_NUM_THREADS", "OMP_WAIT_POLICY", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
    "HF_HOME", "HF_HUB_CACHE", "HUGGINGFACE_HUB_CACHE", "TRANSFORMERS_CACHE",
    "TORCH_HOME", "HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE",
    "SYSTEMROOT", "COMSPEC", "WINDIR",
})
_SAFE_ENV_PREFIXES = ("LC_", "XDG_", "TT_", "TTNN_", "MOATGATE_", "DRAMA3_")


def _clean_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env: dict[str, str] = {}
    for k, v in os.environ.items():
        ku = k.upper()
        if any(s in ku for s in _SECRET_SUBSTRINGS):
            continue
        if k in _SAFE_ENV_EXACT or ku.startswith(_SAFE_ENV_PREFIXES):
            env[k] = v
    if extra:
        env.update(extra)
    return env


def _resolve_model_dir() -> Path | None:
    for p in os.environ.get("MOATGATE_MODEL_PATHS", "").split(os.pathsep):
        if p and Path(p).is_dir():
            return Path(p)
    cands = [
        Path(os.environ.get("MOATGATE_MODELS_DIR", "/data/models/hf")) / "exit-the-moat/drama-3-exit-the-moat-tenstorrent-p150@main",
    ]
    for env_key in ("MOATGATE_WEIGHTS_DIR", "DRAMA3_MODEL_DIR", "DRAMA3_SHIM_DIR"):
        val = os.environ.get(env_key, "").strip()
        if val:
            cands.append(Path(val))
    for cand in cands:
        if cand.is_dir():
            return cand
    return None


def _synthesize(text: str, voice: str) -> bytes:
    model_dir = _resolve_model_dir()
    if model_dir is None:
        raise RuntimeError("Drama 3 weights not found in MOATGATE_MODEL_PATHS")
    if not WORK_DIR.is_dir():
        raise RuntimeError(f"Drama 3 harness not mounted at {WORK_DIR}")
    with tempfile.TemporaryDirectory(prefix="mg_drama3_") as td:
        td_p = Path(td)
        lines_json = td_p / "lines.json"
        out_dir = td_p / "out"
        out_dir.mkdir(parents=True, exist_ok=True)
        lines_json.write_text(json.dumps([{"id": "line0", "text": text}]), encoding="utf-8")
        if IN_CONTAINER:
            gen_py = WORK_DIR / "drama3" / "host" / "generate_fast.py"
            if not gen_py.is_file():
                gen_py = WORK_DIR / "src" / "generate_fast.py"
            if not gen_py.is_file():
                raise RuntimeError(f"Drama 3 generator not found under {WORK_DIR}")
            py_path = os.environ.get("PYTHONPATH", "")
            py_path = f"{WORK_DIR}:{py_path}" if py_path else str(WORK_DIR)
            env = _clean_env({
                "TT_VISIBLE_DEVICES": CARD,
                "DRAMA3_MODEL_DIR": str(model_dir),
                "PYTHONPATH": py_path,
            })
            subprocess.run([sys.executable, "-u", str(gen_py), "--lines", str(lines_json), "--out", str(out_dir)],
                           cwd=str(WORK_DIR), env=env, check=True)
        else:
            fast_sh = WORK_DIR / "drama3_fast.sh"
            if not fast_sh.is_file():
                raise RuntimeError(f"Drama 3 launcher not found at {fast_sh}")
            subprocess.run(["bash", str(fast_sh), "--mode", "batch1c", "--cards", CARD,
                            "--lines-file", str(lines_json), "--out", str(out_dir)],
                           cwd=str(WORK_DIR), env=_clean_env(), check=True)
        wavs = sorted(out_dir.rglob("*.wav"))
        if not wavs:
            raise RuntimeError("Drama 3 produced no WAV output")
        return wavs[0].read_bytes()


class Handler(BaseHTTPRequestHandler):
    def _json(self, code: int, obj: dict) -> None:
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        if self.path.split("?", 1)[0] in ("/health", "/ready"):
            self._json(200, {"ready": True, "card": CARD, "model_dir": str(_resolve_model_dir() or "")})
            return
        self._json(404, {"error": {"message": "not found"}})

    def do_POST(self) -> None:
        n = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(n) if n > 0 else b"{}"
        try:
            body = json.loads(raw.decode("utf-8"))
        except ValueError:
            self._json(400, {"error": {"message": "invalid JSON body"}})
            return
        text = str(body.get("input") or "")
        voice = str(body.get("voice") or "none")
        try:
            wav = _synthesize(text, voice)
        except Exception as exc:  # noqa: BLE001
            self._json(500, {"error": {"message": str(exc), "type": "server_error"}})
            return
        self.send_response(200)
        self.send_header("Content-Type", "audio/wav")
        self.send_header("Content-Length", str(len(wav)))
        self.end_headers()
        self.wfile.write(wav)

    def log_message(self, fmt: str, *args) -> None:
        pass


def main() -> None:
    srv = ThreadingHTTPServer((HOST, PORT), Handler)

    def _stop(signum, frame):
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    print(f"[drama3_tts] listening on {HOST}:{PORT} card={CARD}", flush=True)
    try:
        srv.serve_forever()
    except SystemExit:
        pass
    finally:
        srv.server_close()
        print("drama3: device closed", flush=True)


if __name__ == "__main__":
    main()
