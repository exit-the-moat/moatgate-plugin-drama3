"""Fake runner for DRAWBRIDGE_FAKE=1: Drama 3's API shape without a card.

Splits the input at sentence ends into chunks of <= 130 characters (like the real wrapper will), returns one short
tone per chunk as a single WAV, and reports the chunk count in an `x-drawbridge-chunks` header. voice: "none" or any id.
"""

import io
import re
import wave

from drawbridge_runner import Runner
from drawbridge_runner.fakes import fake_load, sine_wav
from fastapi import Request
from fastapi.responses import JSONResponse, Response

MAX_CHARS = 130


def chunks(text: str) -> list:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    out, cur = [], ""
    for p in parts:
        while len(p) > MAX_CHARS:
            cut = p.rfind(" ", 0, MAX_CHARS)
            cut = cut if cut > 0 else MAX_CHARS
            if cur:
                out.append(cur)
                cur = ""
            out.append(p[:cut].strip())
            p = p[cut:].strip()
        if len(cur) + len(p) + 1 <= MAX_CHARS:
            cur = (cur + " " + p).strip()
        else:
            out.append(cur)
            cur = p
    if cur:
        out.append(cur)
    return [c for c in out if c]


def error(msg: str):
    return JSONResponse({"error": {"message": msg, "type": "invalid_request_error"}}, status_code=400)


def main() -> None:
    r = Runner("drama3", close_marker="drama3: device closed (fake)")

    @r.app.post("/v1/audio/speech")
    async def speech(request: Request):
        body = await request.json()
        text = body.get("input", "")
        if not text.strip():
            return error("input is empty")
        fmt = body.get("response_format", "wav")
        if fmt not in ("wav", "pcm"):
            return error(f"response_format {fmt}: fake mode has wav and pcm")
        cs = chunks(text)
        frames = b""
        for i, c in enumerate(cs):
            frames += sine_wav(min(4.0, 0.3 + 0.04 * len(c)), freq=330 + 40 * (i % 4))[44:]
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(24000)
            wf.writeframes(frames)
        data = buf.getvalue()
        headers = {"x-drawbridge-chunks": str(len(cs)), "x-drawbridge-voice": str(body.get("voice", "none"))}
        if fmt == "pcm":
            return Response(data[44:], media_type="audio/pcm", headers=headers)
        return Response(data, media_type="audio/wav", headers=headers)

    r.on_close(lambda: r.log("closing device"))
    r.run(lambda rr: fake_load(rr, open_s=0.5, load_s=1.0, warm_s=1.0, cache_s=3.0))


if __name__ == "__main__":
    main()
