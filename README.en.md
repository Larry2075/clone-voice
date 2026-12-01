# 制作克隆音 (Clone Voice)

This local edition is based on [Kaikou by Yiyang](https://github.com/syydaniel/kaikou). It adds browser confirmations and navigation between the recording and review steps.

**Make a cloned voice sound like a person the moment it opens its mouth.**

Open-source voice cloning models are already strong, yet the same person with the same model can get wildly different results. The "AI flavour" is not only in the words; it is also in the sound: the room you recorded in, the style of the reference, which take you keep, how the script is written, how the audio is finished.

Kaikou is a skill for AI coding assistants (Claude Code, Codex and others) that runs the whole chain:

1. **Record and prepare**: record 5 s of room tone first and measure the noise floor; clean the reference, de-reverb when the room rings.
2. **References by scene**: explaining, chatting, storytelling, mixed English and numbers, an energetic opener. Use the style that matches the content.
3. **Clone**: three open-source models with no emotion switch and commercial-friendly licences (Qwen3-TTS, VoxCPM1.5, LongCat-AudioDiT), run locally, one sentence at a time, four takes each.
4. **Pick takes**: another AI listens back. Accuracy first, then speaker similarity, then pitch consistency with the neighbouring lines.
5. **Rewrite the script**: listen to the voiced draft and fix the lines that sound machine-written: complete sentences, mostly two-character words instead of terse one-character written forms (but not all of them), varied sentence length, a few particles and catchphrases, idioms used sparingly. Mainly tuned for Chinese.
6. **Post**: tempo change without pitch change, pauses re-timed by meaning, per-line loudness matching, a light chain.
7. **Voice effects** (optional): canyon echo, old tape recorder, underwater.

Unlike tools that only rewrite text, Kaikou covers everything from the microphone to the finished narration.

## Install

Ask Codex to install the skill from https://github.com/Larry2075/clone-voice. For a manual installation on an Apple-silicon Mac, have Git, Python 3.11 or 3.12, FFmpeg and Node.js 20 or later available.

```sh
git clone https://github.com/Larry2075/clone-voice.git ~/.codex/skills/clone-voice
cd ~/.codex/skills/clone-voice
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r tools/requirements.txt
python tools/doctor.py
```

For Claude Code, use `~/.claude/skills/clone-voice` as the installation directory. Start a new chat and ask for a narration using your own voice.

## Requirements

An Apple-silicon Mac (models run locally via mlx-audio; `tools/doctor.py` lists alternatives for other platforms), about 20 minutes of recording, no paid APIs.

## Licence

Code is distributed under MIT, and documentation under CC BY 4.0. See [LICENSE](LICENSE). Model licences: Qwen3-TTS and VoxCPM are Apache-2.0, LongCat-AudioDiT is MIT. Check their latest terms before use. Get consent before cloning anyone else's voice.
