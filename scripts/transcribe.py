#!/usr/bin/env python3
"""Transcribe a video from a URL (Instagram reel, YouTube, TikTok, ...) or a
local media file, using Deepgram.

For a URL it first extracts the audio track with yt-dlp + ffmpeg, then sends
the audio to Deepgram. For a local file it sends the file straight to Deepgram.

Usage:
  uv run transcribe.py --url "https://www.instagram.com/reel/XXXX/"
  uv run transcribe.py --file /path/to/clip.mp4 --out t.json
  uv run transcribe.py --url "..." --cookies-from-browser chrome   # IG login wall
  uv run transcribe.py --url "..." --cookies /path/cookies.txt

The Deepgram key is read from the DEEPGRAM_API_KEY env var, falling back to the
skill-local .env file (one directory up from this script).

Output JSON:
  {"source": "...", "transcript": "flat text", "paragraphs": "smart-formatted
   text with sentence/paragraph breaks", "language": "es", "model": "nova-2"}

The "paragraphs" field is the one to use for guiones — Deepgram already breaks
it into sentences, which is most of the "one sentence per line" work.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

DEEPGRAM_URL = "https://api.deepgram.com/v1/listen"


def load_api_key():
    key = os.environ.get("DEEPGRAM_API_KEY")
    if key:
        return key.strip()
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            line = line.strip()
            if line.startswith("DEEPGRAM_API_KEY") and "=" in line:
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    sys.exit(
        "ERROR: DEEPGRAM_API_KEY not found. Set the env var or add it to the "
        "skill's .env file."
    )


def download_audio(url, cookies, cookies_from_browser):
    tmpdir = tempfile.mkdtemp(prefix="reel2guion_")
    out_tmpl = os.path.join(tmpdir, "audio.%(ext)s")
    cmd = [
        "yt-dlp", "-x", "--audio-format", "mp3", "--audio-quality", "0",
        "-o", out_tmpl, "--no-playlist", "--no-warnings",
    ]
    if cookies:
        cmd += ["--cookies", cookies]
    if cookies_from_browser:
        cmd += ["--cookies-from-browser", cookies_from_browser]
    cmd.append(url)
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        sys.exit(
            f"ERROR: yt-dlp could not download {url}\n{res.stderr.strip()}\n"
            "If this is an Instagram login wall, retry with "
            "--cookies-from-browser chrome (or pass a --cookies file)."
        )
    files = sorted(Path(tmpdir).glob("audio.*"))
    if not files:
        sys.exit(f"ERROR: no audio file was produced for {url}")
    return str(files[0])


def transcribe(audio_path, key, language, model):
    params = (
        f"?model={model}&language={language}"
        "&smart_format=true&punctuate=true&paragraphs=true"
    )
    data = Path(audio_path).read_bytes()
    req = urllib.request.Request(DEEPGRAM_URL + params, data=data, method="POST")
    req.add_header("Authorization", f"Token {key}")
    req.add_header("Content-Type", "audio/mpeg")
    try:
        with urllib.request.urlopen(req, timeout=600) as resp:
            payload = json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        body = e.read().decode()[:500]
        sys.exit(f"ERROR: Deepgram returned HTTP {e.code}: {body}")
    except urllib.error.URLError as e:
        sys.exit(f"ERROR: could not reach Deepgram: {e}")
    try:
        alt = payload["results"]["channels"][0]["alternatives"][0]
    except (KeyError, IndexError):
        sys.exit(f"ERROR: unexpected Deepgram response: {json.dumps(payload)[:500]}")
    transcript = alt.get("transcript", "")
    paragraphs = ""
    if isinstance(alt.get("paragraphs"), dict):
        paragraphs = alt["paragraphs"].get("transcript", "")
    return transcript, paragraphs


def main():
    ap = argparse.ArgumentParser()
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--url")
    src.add_argument("--file")
    ap.add_argument("--language", default="es")
    ap.add_argument("--model", default="nova-2")
    ap.add_argument("--cookies")
    ap.add_argument("--cookies-from-browser")
    ap.add_argument("--out")
    ap.add_argument("--keep-audio", action="store_true")
    args = ap.parse_args()

    key = load_api_key()

    if args.url:
        audio_path = download_audio(args.url, args.cookies, args.cookies_from_browser)
        source = args.url
        downloaded = True
    else:
        if not Path(args.file).exists():
            sys.exit(f"ERROR: file not found: {args.file}")
        audio_path = args.file
        source = args.file
        downloaded = False

    try:
        transcript, paragraphs = transcribe(audio_path, key, args.language, args.model)
    finally:
        if downloaded and not args.keep_audio:
            try:
                os.remove(audio_path)
            except OSError:
                pass

    result = {
        "source": source,
        "language": args.language,
        "model": args.model,
        "transcript": transcript,
        "paragraphs": paragraphs or transcript,
    }
    out = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(out)
        print(f"Transcribed {source} -> {args.out} ({len(transcript)} chars)")
    else:
        print(out)


if __name__ == "__main__":
    main()
