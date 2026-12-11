"""Real card runner: bridges Moatgate TTS streaming route to Drama 3 (Fish Audio on Blackhole)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

PLUGIN_DIR = Path(__file__).resolve().parent.parent


def main() -> None:
    if os.environ.get("MOATGATE_FAKE", "").lower() in ("1", "true", "yes"):
        from adapter import fake_runner

        fake_runner.main()
        return

    from moatgate_runner import Runner
    from moatgate_runner.bridge import HttpBridgeAdapter

    r = Runner("drama3", close_marker=os.environ.get("MOATGATE_CLOSE_MARKER_TEXT", "MOATGATE_CLOSED"))
    bridge = HttpBridgeAdapter(
        r,
        cmd_env_var="MOATGATE_DRAMA3_CMD",
        script_candidates=[
            PLUGIN_DIR / "serve.sh",
            PLUGIN_DIR / "adapter" / "tts_server.py",
            Path("/opt/drama3/serve.sh"),
        ],
        health_paths=("/health", "/ready"),
        routes=("/v1/audio/speech",),
    )
    try:
        r.run(bridge.load)
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write(f"drama3 bridge error: {exc}\n")
        sys.exit(2)


if __name__ == "__main__":
    main()
