## What it does

`text-to-speech` turns text, a file or a Markdown note into a spoken WAV file on your own CPU, with Gradium's open Phonon model. No cloud service and no API key: after the first run downloads the model and a voice (about 70 MB), it works offline.

It wraps `ptts`, Phonon's official command line, and adds what the command line lacks: input from a file or a pipe, Markdown cleanup (so `**` and `>` are not read aloud), any text length (rendered in 10,000-character chunks and joined), and one WAV with the path printed last.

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
| `PTTS` | `ptts` on PATH | full path to the executable |

## Common questions

**31m or 40m?**
31m is open (Apache-2.0) and the default. 40m scored slightly higher with listeners on Gradium's model card, but it is gated on Hugging Face and non-commercial (CC BY-NC 4.0). Accept its terms, run `hf auth login` in your own terminal, then use `-m 40m`.

**How fast is it?**
About 1 to 3 times real time on a laptop CPU. 1,000 words is about 7 minutes of audio.

## It's working if

- The last line of output is a WAV path, and the audio says your text with no symbols read aloud.
- Long documents come back as one file with short pauses between sections.
