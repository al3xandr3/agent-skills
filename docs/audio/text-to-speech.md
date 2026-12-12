## What it does

`text-to-speech` turns text, a file or a Markdown note into a spoken WAV file on your own CPU, with Gradium's open Phonon model. No cloud service and no API key: your text stays on this computer. The first run downloads the model and a voice (about 70 MB). Later runs use the cache, but `ptts` still checks the Hugging Face Hub on each run. Like other Hugging Face Hub clients, those requests can carry a Hugging Face token you saved earlier (with `hf auth login`, `huggingface-cli login` or `HF_TOKEN`), even though the default model is public. Set `HF_HUB_OFFLINE=1` to run with no network access once the model and voice are cached.

It wraps `ptts`, Phonon's official command line, and adds what the command line lacks: input from a file or a pipe, Markdown cleanup (so `**` and `>` are not read aloud), long texts (rendered in 10,000-character chunks and joined), and one WAV with the path printed last. One WAV file holds at most 4 GiB, about 24.8 hours of 24 kHz mono 16-bit audio; split longer texts into several files.

## When to reach for it

Type `/text-to-speech`, or the agent reaches for it automatically when you say "TTS", "read this aloud", "convert this to audio", or ask for an audio version of a note or document.

## Prerequisites

Python 3.9 or later and `ptts`. On first use the agent runs `scripts/tts.py --check` and, if `ptts` is missing or does not run, tells you and asks before installing it:

- **Windows x64:** `scripts/install-ptts.ps1` downloads the latest release, verifies its SHA-256 and installs it where the skill finds it.
- **macOS and Linux:** `brew install gradium-ai/tap/ptts`, or a release archive from [gradium-ai/xn-ptts](https://github.com/gradium-ai/xn-ptts/releases). These are Gradium's documented routes; this repo has only tested the Windows script.

Gradium's release builds need an x86-64-v3 CPU (AVX2, FMA, F16C) on Windows 10+, Linux (glibc 2.35+) and Intel Macs, or ARM64; Macs need macOS 15+. Older machines need a source build.

## Settings

| Variable | Default | Use |
|---|---|---|
| `TTS_OUT` | current folder | where WAV files go |
| `TTS_VOICE` | `Easton` | any English catalog voice (`--list-voices`) |
| `TTS_MODEL` | `31m` | `40m`, a model folder, or an `hf://` URI |
| `PTTS` | `ptts` on PATH | absolute path to the executable (a relative path is rejected) |
| `HF_HUB_OFFLINE` | unset | `1`: load the model and voices only from the cache, with no network request |
| `TTS_PTTS_LOG` | unset | `1`: show `ptts`'s own log to debug a failure. The log includes your text. |

## Common questions

**31m or 40m?**
31m is open (Apache-2.0) and the default. 40m scored slightly higher with listeners on Gradium's model card, but it is gated on Hugging Face and non-commercial (CC BY-NC 4.0). Accept its terms, run `hf auth login` in your own terminal, then use `-m 40m`.

**How fast is it?**
About 1 to 3 times real time on a laptop CPU. 1,000 words is about 7 minutes of audio.

## It's working if

- The last line of output is a WAV path, and the audio says your text with no symbols read aloud.
- Long documents come back as one file with short pauses between sections.
