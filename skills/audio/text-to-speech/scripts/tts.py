"""tts: text to speech on the CPU with Gradium's Phonon model, through the `ptts` command.

    python tts.py "Text to speak"         speak a string
    python tts.py -f notes.md             speak a text or Markdown file (up to the 4 GiB WAV limit, about 24.8 hours)
    cat notes.txt | python tts.py         speak piped text
    python tts.py --list-voices           English voices
    python tts.py --check                 show which ptts, model and output folder would be used

Text is spoken exactly as given. Markdown files (-f *.md / *.markdown) and --clean runs are first cleaned of
Markdown and ebook artifacts (audiobook_clean.py; --raw turns that off). The text is then split into chunks
of at most 10,000 characters at paragraph breaks (ptts only takes text as a command-line argument), rendered
chunk by chunk and joined into one 24 kHz mono 16-bit WAV. The output path is printed as the last line.
Standard library only.

Environment:
    PTTS        absolute path to the ptts executable; a relative path is rejected (default: ptts.exe on
                Windows, ptts elsewhere, in an absolute PATH folder, then the install-ptts.ps1 folder under
                an absolute %LOCALAPPDATA%; never the current folder)
    TTS_MODEL   31m (default, open), 40m (gated, needs a Hugging Face login), a local model folder or hf:// URI
    TTS_VOICE   catalog voice name (default Easton)
    TTS_OUT     folder for output files (default: the current folder)
    HF_HUB_OFFLINE=1  passed to ptts: load the model and voices only from the Hugging Face cache, with no
                network request (ptts otherwise asks the Hub for the model's file list on every run)
    TTS_PTTS_LOG=1  show ptts's own output and info-level log while rendering. That log includes the
                normalized text, so the text appears in the terminal; use it only to debug a failure.

The text is handed to the local ptts process. Its log level is set to warn and its output is not shown;
on a failure only the exit code is printed, so error output never repeats the text.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
import time
import wave
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audiobook_clean import audit_text, clean_audiobook_text  # noqa: E402

# None = the model ptts pins by default (Phonon 31m, Apache-2.0).
MODELS = {"31m": None, "40m": "hf://gradium/phonon-40m-en"}
DEFAULT_MODEL = os.environ.get("TTS_MODEL", "31m")
DEFAULT_VOICE = os.environ.get("TTS_VOICE", "Easton")
OUT_DIR = Path(os.environ.get("TTS_OUT", "."))
# Chunk WAVs live in a per-user app folder, not the system temp folder: temp cleaners can delete
# a long render's chunks while it is still running. An empty or relative LOCALAPPDATA / XDG_CACHE_HOME
# is ignored, so the folder never depends on the current folder.
_base_var, _base_default = (("LOCALAPPDATA", Path.home() / "AppData" / "Local") if sys.platform == "win32"
                            else ("XDG_CACHE_HOME", Path.home() / ".cache"))
_base = os.environ.get(_base_var, "")
WORK_DIR = (Path(_base) if os.path.isabs(_base) else _base_default) / "tts-phonon" / "work"
CHUNK_CHARS = 10_000
CHUNK_GAP_S = 0.5
# The RIFF header stores sizes as 32-bit unsigned numbers; the data chunk header and RIFF fields take 36 bytes.
WAV_MAX_DATA = 0xFFFFFFFF - 36


def find_ptts() -> Path | None:
    """PTTS env var, then ptts in an absolute PATH folder, then the default install-ptts.ps1 location.

    Not shutil.which: on Windows it searches the current folder first and accepts .cmd/.bat scripts.
    """
    if os.environ.get("PTTS"):
        explicit = Path(os.environ["PTTS"])
        if not explicit.is_absolute():
            raise SystemExit(f"error: PTTS must be an absolute path, got {explicit}")
        return explicit
    name = "ptts.exe" if sys.platform == "win32" else "ptts"
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        folder = folder.strip('"')
        if not folder or not os.path.isabs(folder):
            continue  # empty, "." and other relative entries mean the current folder
        candidate = Path(folder) / name
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return candidate
    local = os.environ.get("LOCALAPPDATA", "")
    if sys.platform == "win32" and os.path.isabs(local):
        default = Path(local) / "Programs" / "ptts" / "ptts.exe"
        if default.is_file():
            return default
    return None


def read_text(args) -> tuple[str, str | None]:
    """Return the text and, for -f, the source stem used to name the output."""
    if args.file:
        return Path(args.file).read_text(encoding="utf-8-sig"), Path(args.file).stem
    if args.text:
        return " ".join(args.text), None
    if not sys.stdin.isatty():
        return sys.stdin.buffer.read().decode("utf-8-sig", errors="replace"), None
    raise SystemExit("error: give TEXT, -f FILE, or pipe text in (tts.py --help)")


def chunks(text: str, limit: int = CHUNK_CHARS) -> list[str]:
    """Pack paragraphs into chunks of at most `limit` characters; split oversized paragraphs at sentences."""
    out: list[str] = []
    cur = ""
    for para in (p.strip() for p in re.split(r"\n\s*\n", text)):
        if not para:
            continue
        pieces = re.split(r"(?<=[.!?])\s+", para) if len(para) > limit else [para]
        for j, piece in enumerate(pieces):
            sep = "\n\n" if j == 0 else " "
            if cur and len(cur) + len(sep) + len(piece) > limit:
                out.append(cur)
                cur = ""
            while len(piece) > limit:  # one "sentence" longer than the limit: cut at a space
                cut = piece.rfind(" ", 0, limit)
                cut = cut if cut > 0 else limit
                out.append(piece[:cut].strip())
                piece = piece[cut:].strip()
            cur = cur + sep + piece if cur else piece
    if cur:
        out.append(cur)
    return out


def ptts_cmd(ptts: Path, args, text: str, wav: Path) -> list[str]:
    cmd = [str(ptts), "--lang", "en", "--quant", "q8_0", "--voice", args.voice, "-o", str(wav)]
    model = MODELS.get(args.model, args.model)  # a name from MODELS, or a folder / hf:// URI
    if model:
        cmd += ["-m", model]
    if args.pace is not None:
        cmd += ["--condition", f"duration_delta={args.pace}"]
    for flag, value in (("--temperature", args.temperature), ("--seed", args.seed),
                        ("--threads", args.threads), ("--cfg-coef", args.cfg_coef)):
        if value is not None:
            cmd += [flag, str(value)]
    return cmd + ["--", text]


def reserve_output(stem: str | None) -> Path:
    """Create a new, empty default output file, so two runs never pick the same name."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    names = [f"{stem}.wav"] if stem else []
    names += [f"{stem or 'tts'}-{stamp}.wav"] + [f"{stem or 'tts'}-{stamp}-{n}.wav" for n in range(2, 1000)]
    for name in names:
        path = OUT_DIR / name
        try:
            with open(path, "xb"):
                return path
        except FileExistsError:
            continue
    raise SystemExit(f"error: no free output name for {names[1]} in {OUT_DIR.resolve()}; pass -o")


def ptts_error(run: subprocess.CompletedProcess, chunk: int) -> str:
    """Only ptts's exit code: its output can quote the text, so none of it is shown."""
    return (f"error: ptts failed on chunk {chunk} (exit code {run.returncode}). To see ptts's log, rerun with "
            "TTS_PTTS_LOG=1; that log includes the text being spoken.")


def play(path: Path) -> None:
    if sys.platform == "win32":
        os.startfile(path)  # type: ignore[attr-defined]
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)])


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(prog="tts.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("text", nargs="*", help="text to speak (omit to use -f or piped stdin)")
    p.add_argument("-f", "--file", help="UTF-8 text or Markdown file")
    p.add_argument("-o", "--output", help="output WAV (default: TTS_OUT or the current folder, <file stem or tts-timestamp>.wav)")
    p.add_argument("-v", "--voice", default=DEFAULT_VOICE, help=f"catalog voice name or ID, or a .safetensors file (default: {DEFAULT_VOICE}; env TTS_VOICE)")
    p.add_argument("-m", "--model", default=DEFAULT_MODEL, help=f"31m, 40m, a local model folder or hf:// URI (default: {DEFAULT_MODEL}; env TTS_MODEL)")
    p.add_argument("--pace", type=float, help="duration_delta: positive is slower, negative faster (about -0.5 to 0.2)")
    p.add_argument("--temperature", type=float, help="sampling temperature (ptts default 0.3)")
    p.add_argument("--seed", type=int, help="sampling seed; same seed and text give the same audio")
    p.add_argument("--threads", type=int, help="CPU threads (ptts default: one per logical core)")
    p.add_argument("--cfg-coef", type=float, help="classifier-free guidance coefficient")
    p.add_argument("--pad", type=float, default=0.0, help="seconds of silence at the start and end (default 0)")
    p.add_argument("--clean", action="store_true", help="clean Markdown and ebook artifacts (default only for .md/.markdown files)")
    p.add_argument("--raw", action="store_true", help="never clean, even for .md files")
    p.add_argument("--play", action="store_true", help="open the WAV in the default player when done")
    p.add_argument("--list-voices", action="store_true", help="print the English voices and exit")
    p.add_argument("--check", action="store_true", help="print the ptts, model, voice and output folder that would be used, and exit")
    args = p.parse_args()

    ptts = find_ptts()
    version = None
    if ptts and ptts.is_file():
        try:
            probe = subprocess.run([str(ptts), "--version"], capture_output=True, text=True, encoding="utf-8", timeout=60)
            if probe.returncode == 0:
                version = probe.stdout.strip()
        except OSError:
            pass
    if args.check:
        state = version or ("does not run" if ptts and ptts.is_file() else "NOT FOUND")
        print(f"ptts:   {ptts or ''} ({state})")
        print(f"model:  {args.model} ({MODELS.get(args.model, args.model) or 'ptts default, Phonon 31m'})")
        print(f"voice:  {args.voice}")
        print(f"output: {OUT_DIR.resolve()}")
        raise SystemExit(0 if version else 1)
    if not ptts or not ptts.is_file():
        raise SystemExit("error: ptts not found. Install it (see the skill's SKILL.md), put it on PATH, or set PTTS to its full path.")
    if not version:
        raise SystemExit(f"error: {ptts} does not run here. Check this computer meets ptts's requirements (see the skill's SKILL.md).")
    if args.list_voices:
        listing = subprocess.run([str(ptts), "--list-voices"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if listing.returncode != 0:
            raise SystemExit(f"error: ptts --list-voices failed (exit code {listing.returncode}):\n{listing.stderr.strip()[-1500:]}")
        print("\n".join(line for line in listing.stdout.splitlines() if line.split("\t")[1:2] == ["en"]))
        return

    raw, stem = read_text(args)
    clean = not args.raw and (args.clean or (args.file is not None and Path(args.file).suffix.lower() in {".md", ".markdown"}))
    text = clean_audiobook_text(raw) if clean else raw.replace("\r\n", "\n")
    if clean and any((leftovers := audit_text(text)).values()):
        print(f"warning: cleanup left artifacts that may be read aloud: {leftovers}", file=sys.stderr)
    parts = chunks(text)
    if not parts:
        raise SystemExit("error: the text is empty")
    out = Path(args.output) if args.output else reserve_output(stem)
    try:
        seconds, wall = render(ptts, args, parts, out)
    except BaseException:
        if not args.output:
            out.unlink(missing_ok=True)  # the empty file reserve_output created
        raise
    print(f"{seconds / 60:.1f} min audio in {wall:.0f} s ({args.model}, {args.voice})", file=sys.stderr)
    print(out.resolve())
    if args.play:
        play(out)


def render(ptts: Path, args, parts: list[str], out: Path) -> tuple[float, float]:
    """Render each chunk with ptts and join them into `out`; return (audio seconds, wall seconds)."""
    started = time.time()
    # Unless TTS_PTTS_LOG=1, keep ptts quiet: its default info log includes the normalized text.
    show_log = os.environ.get("TTS_PTTS_LOG") == "1"
    env = os.environ if show_log else {**os.environ, "RUST_LOG": "warn"}
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="tts-", dir=WORK_DIR) as tmp:
        wavs = []
        for i, part in enumerate(parts, 1):
            if len(parts) > 1:
                print(f"chunk {i}/{len(parts)} ({len(part):,} chars)", file=sys.stderr, flush=True)
            wav = Path(tmp) / f"{i:04d}.wav"
            quiet = {} if show_log else {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
            run = subprocess.run(ptts_cmd(ptts, args, part, wav), env=env, **quiet)
            if run.returncode != 0 or not wav.is_file():
                raise SystemExit(ptts_error(run, i))
            wavs.append(wav)

        out.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(wavs[0]), "rb") as first:
            params = first.getparams()
        silence = lambda s: b"\0" * (int(params.framerate * s) * params.sampwidth * params.nchannels)  # noqa: E731
        data = 2 * len(silence(args.pad)) + (len(wavs) - 1) * len(silence(CHUNK_GAP_S))
        for wav in wavs:
            with wave.open(str(wav), "rb") as src:
                if src.getparams()[:3] != params[:3]:
                    raise SystemExit("error: chunks came back in different WAV formats")
                data += src.getnframes() * params.sampwidth * params.nchannels
        if data > WAV_MAX_DATA:
            raise SystemExit(f"error: the audio is {data / 2**30:.1f} GiB, over the 4 GiB WAV limit. "
                             "Split the text into smaller files and render each one.")
        with wave.open(str(out), "wb") as dst:
            dst.setparams(params)
            dst.writeframes(silence(args.pad))
            for i, wav in enumerate(wavs):
                with wave.open(str(wav), "rb") as src:
                    dst.writeframes((silence(CHUNK_GAP_S) if i else b"") + src.readframes(src.getnframes()))
            dst.writeframes(silence(args.pad))
            seconds = dst.getnframes() / params.framerate
    return seconds, time.time() - started


if __name__ == "__main__":
    main()
