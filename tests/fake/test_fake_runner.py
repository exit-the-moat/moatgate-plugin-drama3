from pathlib import Path

import httpx

from adapter.fake_runner import chunks


def test_manifest_valid():
    from drawbridge.plugins.manifest import load_manifest
    m = load_manifest(Path(__file__).resolve().parents[2] / "drawbridge.yaml")
    assert m.id == "drama3" and m.licence.restrictions


def test_chunking():
    text = "Short one. " + "word " * 60 + "End."
    cs = chunks(text)
    assert all(len(c) <= 130 for c in cs) and "".join(cs).replace(" ", "") == text.replace(" ", "")


def test_speech(runner):
    base, _ = runner
    r = httpx.post(base + "/v1/audio/speech", json={"model": "drama3", "input": "Hello. This is a test.",
                                                     "voice": "none"}, timeout=10)
    assert r.status_code == 200 and r.content[:4] == b"RIFF"
    assert r.headers["x-drawbridge-chunks"] == "1"
    assert httpx.post(base + "/v1/audio/speech", json={"input": "x", "response_format": "mp3"}).status_code == 400
