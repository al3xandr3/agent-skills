---
name: text-to-speech
description: "Turn text, a file, or a Markdown note into a spoken WAV file on the local CPU with Gradium's open Phonon model: no cloud service, no API key. Use when the user says TTS, text to speech, read this aloud, convert this to audio, make an audio version of a note or document, or wants audiobook or podcast-style narration."
license: MIT
compatibility: "Needs Python 3.9+ and Gradium's ptts command line (Windows x64, macOS, Linux). The first run downloads the Phonon 31m model and the chosen voice from Hugging Face (about 70 MB). Later runs use the cache, but ptts still contacts the Hugging Face Hub on each run unless HF_HUB_OFFLINE=1 is set."
---

# Text to speech

`scripts/tts.py` (in this skill's folder) wraps `ptts`, the official command line of Gradium's [Phonon](https://github.com/gradium-ai/xn-ptts) model. It adds file and pipe input, Markdown cleanup, long texts rendered in chunks, and one WAV output. Standard library only.

- **Model:** Phonon 31m (English, Apache-2.0) by default.
- **Voice:** `Easton`. `python scripts/tts.py --list-voices` lists the English voices.
- **Output:** one 24 kHz mono 16-bit WAV. The **last line of stdout is the output path**. A WAV file holds at most 4 GiB, about 24.8 hours of audio; for longer texts `tts.py` stops before writing and asks you to split the text.
- **Privacy:** the text goes only to the local `ptts` process, as a command-line argument. Synthesis runs on this computer. `tts.py` sets ptts's log level to `warn` and hides its output; on a failure it prints only the exit code, so the text is not repeated in error output.
- **Network:** the first run downloads the model and voice. Later runs read them from the Hugging Face cache, but ptts still asks the Hub for the model's file list. Like other Hugging Face Hub clients, these requests can carry a saved Hugging Face token (from `hf auth login`, `huggingface-cli login` or `HF_TOKEN`) even for the public 31m model. Set `HF_HUB_OFFLINE=1` to make no network request; it works only when the model and the chosen voice are already cached.

## Setup check (first use)

Run `python scripts/tts.py --check`. Exit code 0 means `ptts` was found and runs. If it prints `ptts: NOT FOUND`, tell the user and ask before installing. If it prints `does not run`, the computer is probably below the release requirements below; tell the user.

| OS | Install |
|---|---|
| Windows x64 | `powershell -ExecutionPolicy Bypass -File scripts/install-ptts.ps1`. It downloads the latest release, checks its SHA-256, and installs to `%LOCALAPPDATA%\Programs\ptts`, where `tts.py` finds it. Run it again to update. |
| macOS, Linux | `brew install gradium-ai/tap/ptts`, or a release archive from [gradium-ai/xn-ptts releases](https://github.com/gradium-ai/xn-ptts/releases) with its `SHA256SUMS`. Put `ptts` on `PATH` or set `PTTS` to its full path. |

Release requirements (from Gradium's CLI docs): an x86-64-v3 CPU (AVX2, FMA, F16C) on Windows 10+, Linux (glibc 2.35+) and Intel Macs; any ARM64 CPU on Linux; macOS 15+ on Macs. Other machines need a source build from the same repo.

## Pick the input

| The user means | Run |
|---|---|
| Text in the chat ("convert this to audio" after a message, or quoted text) | Write the exact text to a UTF-8 file in the temp folder, then `python scripts/tts.py -f <file> -o <out.wav>` |
| A file or note | `python scripts/tts.py -f "<path>"`. `.md` files are cleaned of Markdown automatically. For other files that contain Markdown, add `--clean`. |
| A short phrase | `python scripts/tts.py "the phrase"` |
| Your own previous answer | Save that answer's text to a file, then use `-f`. Don't add a spoken preamble. |

Prefer `-f` over a long quoted argument: it has no length limit. Text that isn't Markdown is spoken exactly as written. When chat text contains Markdown (headings, `**`, links, `>`), save it as a `.md` file or pass `--clean`.

## Output

- Default folder: `TTS_OUT` if set, otherwise the current folder. The file is named after the input file, or `tts-<timestamp>.wav`; a name already taken gets a timestamp or number suffix, so nothing is overwritten. Pass `-o` for a meaningful name.
- Report the path and the duration (printed on stderr). Add `--play` only if the user wants to listen right away.

## Options

```text
python scripts/tts.py [TEXT] | -f FILE | (stdin)
  -o OUT.wav           output path
  -v VOICE             catalog voice (default Easton, env TTS_VOICE)
  -m MODEL             31m (default), 40m, a local model folder or hf:// URI (env TTS_MODEL)
  --pace F             slower (+) or faster (-); about -0.5 to 0.2
  --pad SEC            silence at start and end (use --pad 1 for audiobook-style output)
  --seed N / --temperature F / --threads N / --cfg-coef F
  --clean / --raw      force / disable Markdown cleanup (default: only .md files are cleaned)
  --play               open the WAV when done
  --check              show which ptts, model and output folder would be used
```

Environment: `PTTS` (absolute path to the executable; a relative path is rejected), `TTS_MODEL`, `TTS_VOICE`, `TTS_OUT`, `HF_HUB_OFFLINE` (passed to ptts), `TTS_PTTS_LOG=1` (show ptts's own log; it includes the text). Without `PTTS`, `tts.py` looks for `ptts` (`ptts.exe` on Windows) only in absolute `PATH` folders and the install folder, never in the current folder.

## Speed and long texts

- On a laptop CPU, Phonon runs at about 1 to 3 times real time (measured 3.4x on an idle Intel i7-1265U, slower under load).
- Rough cost: 1,000 words is about 7 minutes of audio.
- For more than about 3,000 words, run the command in the background and tell the user the expected wait.
- Text is rendered in chunks of up to 10,000 characters, split at paragraphs, with 0.5 s gaps between chunks.

## The 40m model (optional)

Phonon 40m scored slightly higher with listeners (Elo 2117 vs 2098 on Gradium's model card) but is gated on Hugging Face and licensed CC BY-NC 4.0 (non-commercial). To use it, the user accepts the terms on [gradium/phonon-40m-en](https://huggingface.co/gradium/phonon-40m-en), logs in with `hf auth login` in their own terminal, then runs with `-m 40m` or sets `TTS_MODEL=40m`. Never ask for a Hugging Face token in chat. A downloaded model folder also works: `TTS_MODEL=<folder>` needs no login.

## When it fails

- **`ptts not found`:** run the setup check above.
- **Unknown voice:** run `--list-voices` and pick from that list.
- **Cleanup warning about leftover artifacts:** the audio is still made. Mention that symbols such as `>` may be read aloud.
- **`ptts failed ... (exit code N)`:** the error shows only the exit code, because ptts's log includes the text. To see the cause, rerun a short test phrase with `TTS_PTTS_LOG=1`, not the user's text.
- **40m fails:** the user has probably not accepted the model terms or is not logged in (the `TTS_PTTS_LOG=1` log shows a 401 or access error). Use `-m 31m`.
