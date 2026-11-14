# drawbridge-plugin-drama3

A [Drawbridge](https://github.com/exit-the-moat/drawbridge) plugin: **Drama 3 text to speech** (built with Fish Audio)
on one Tenstorrent p150a. OpenAI `POST /v1/audio/speech` through Drawbridge's gateway; model name `drama3`; voice
`none` (the model's own voice) or a voice reference uploaded with the speaker's consent.

Status: **skeleton**. The manifest and a fake runner work (Drawbridge fake mode, no cards; it splits input into
sentence chunks of at most 130 characters like the real wrapper will). The real server wrapper around the Episode 0
port is a TODO (Drawbridge roadmap phases 0 and 1a).

Numbers from the Episode 0 port (public `CLAUDE.md` of `exit-the-moat/tenstorrent`): RTF 0.381, first audio
0.41-0.47 s with `--interactive`, measured on card 0 (PCIe x16). Card DRAM, host RAM and CPU threads are
**unmeasured** until phase 0.

## Licence

Plugin code: Apache-2.0 (`LICENSE`, `NOTICE`). **Model licence: Fish Audio's** (`MODEL_LICENCE.md`): no hosted TTS
service for others without a separate licence, no imitation of an identifiable person's voice without consent, the
watermark stays in. Built with Fish Audio. Not affiliated with or endorsed by Fish Audio or Tenstorrent.

## Test

```sh
pip install <path or URL of drawbridge> pytest
pytest -q tests/fake
```
