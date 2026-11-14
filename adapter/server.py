"""Real runner: a long-lived server around Drama 3 (fish-drama3-p150) behind the Drawbridge runner contract.

TODO(phase 0/1a, needs the cards; plan section 3 "Drama 3"):
- wrap host/generate_fast.py (one stream, lowest time to first audio) or host/cbatch.py (continuous batching);
- POST /v1/audio/speech: input, voice ("none" = the model's own voice, or a voice id from /data/voices with consent),
  response_format wav | pcm | mp3 (mp3 via ffmpeg on the host CPU), streaming as chunked PCM;
- warm up every suffix prefill bucket it will accept ("never compile while a trace is parked"), split long input at
  sentence ends (<= 130 characters, like the channel's card_chunks);
- clean device close on SIGTERM, then print the manifest's close line;
- the converted weights on HF are tied to tt-metal 70222e90 (1.x); 2.x converts locally on the unified release.
Never ship a voice reference of a real person as a default voice.
"""

import sys


def main() -> None:
    sys.stderr.write("drama3: the real card adapter is not implemented yet (phase 0/1a). "
                     "Run Drawbridge with DRAWBRIDGE_FAKE=1 to use the fake runner.\n")
    sys.exit(2)


if __name__ == "__main__":
    main()
