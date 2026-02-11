#!/usr/bin/env python3
"""
Text-to-Speech Generator
Paste a large body of text, press Ctrl+D, get an audio file.
Uses parallel OpenAI TTS API calls for speed.
"""

import os
import sys
import tempfile
import time
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from openai import OpenAI

API_KEY = os.environ.get("OPENAI_API_KEY")
if not API_KEY:
    print("Error: Set OPENAI_API_KEY environment variable.")
    sys.exit(1)
client = OpenAI(api_key=API_KEY)

# OpenAI TTS max is 4096 chars per request
MAX_CHUNK = 4000
VOICE = "onyx"       # Options: alloy, echo, fable, onyx, nova, shimmer
MODEL = "tts-1"      # tts-1 (fast) or tts-1-hd (higher quality)
WORKERS = 8          # parallel API calls
OUTPUT_DIR = Path.home() / "Desktop"


def clean_text(text: str) -> str:
    """Strip markdown, citations, code, symbols — leave clean spoken prose."""
    # Remove citation refs like citeturn23view0, citeturn17search10turn17search6
    text = re.sub(r'citeturn\d+\w*(?:turn\d+\w*)*', '', text)
    # Remove markdown headings (### Title -> Title)
    text = re.sub(r'^#{1,6}\s*', '', text, flags=re.MULTILINE)
    # Remove markdown bold/italic
    text = re.sub(r'\*{1,3}([^*]+)\*{1,3}', r'\1', text)
    # Remove inline code backticks
    text = re.sub(r'`([^`]*)`', r'\1', text)
    # Remove code blocks
    text = re.sub(r'```[\s\S]*?```', '', text)
    # Remove markdown links [text](url) -> text
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
    # Remove bare URLs
    text = re.sub(r'https?://\S+', '', text)
    # Remove markdown list markers (- item -> item)
    text = re.sub(r'^\s*[-*+]\s+', '', text, flags=re.MULTILINE)
    # Remove numbered list markers (1. item -> item)
    text = re.sub(r'^\s*\d+\.\s+', '', text, flags=re.MULTILINE)
    # Replace arrows and special symbols with words
    text = text.replace('↔', 'maps to')
    text = text.replace('→', 'to')
    text = text.replace('←', 'from')
    text = text.replace('…', '...')
    text = text.replace('—', ' - ')
    text = text.replace('–', ' - ')
    # Remove pipe table formatting
    text = re.sub(r'^\s*\|.*\|\s*$', '', text, flags=re.MULTILINE)
    # Remove horizontal rules
    text = re.sub(r'^[\s]*[-*_]{3,}\s*$', '', text, flags=re.MULTILINE)
    # Remove remaining special chars that aren't punctuation
    text = re.sub(r'[┃│┆╎]', '', text)
    # Collapse multiple newlines
    text = re.sub(r'\n{3,}', '\n\n', text)
    # Collapse multiple spaces
    text = re.sub(r' {2,}', ' ', text)
    return text.strip()


def split_text(text: str, max_len: int = MAX_CHUNK) -> list[str]:
    """Split text into chunks at sentence boundaries."""
    sentences = re.split(r'(?<=[.!?])\s+', text.strip())
    chunks = []
    current = ""
    for sentence in sentences:
        if len(current) + len(sentence) + 1 > max_len:
            if current:
                chunks.append(current.strip())
            # Handle sentences longer than max_len
            if len(sentence) > max_len:
                words = sentence.split()
                current = ""
                for word in words:
                    if len(current) + len(word) + 1 > max_len:
                        chunks.append(current.strip())
                        current = word
                    else:
                        current = f"{current} {word}" if current else word
            else:
                current = sentence
        else:
            current = f"{current} {sentence}" if current else sentence
    if current.strip():
        chunks.append(current.strip())
    return chunks


def tts_chunk(index: int, text: str, tmpdir: str) -> tuple[int, str]:
    """Generate speech for one chunk. Returns (index, filepath)."""
    response = client.audio.speech.create(
        model=MODEL,
        voice=VOICE,
        input=text,
        response_format="mp3",
    )
    path = os.path.join(tmpdir, f"chunk_{index:04d}.mp3")
    response.stream_to_file(path)
    return (index, path)


def concat_mp3(files: list[str], output: str):
    """Concatenate MP3 files using ffmpeg."""
    list_file = os.path.join(os.path.dirname(files[0]), "filelist.txt")
    with open(list_file, "w") as f:
        for fp in files:
            f.write(f"file '{fp}'\n")
    os.system(f'ffmpeg -y -f concat -safe 0 -i "{list_file}" -c copy "{output}" 2>/dev/null')


def main():
    print("=" * 50)
    print("  TEXT TO SPEECH  (OpenAI TTS)")
    print("=" * 50)
    print(f"  Voice: {VOICE}  |  Model: {MODEL}")
    print(f"  Parallel workers: {WORKERS}")
    print("=" * 50)
    print()
    print("Paste your text below, then press ENTER twice to generate:")
    print("-" * 50)

    lines = []
    blank_count = 0
    while True:
        try:
            line = input()
        except EOFError:
            break
        if line == "":
            blank_count += 1
            if blank_count >= 2:
                break
            lines.append(line)
        else:
            blank_count = 0
            lines.append(line)

    text = "\n".join(lines).strip()
    if not text:
        print("No text provided. Exiting.")
        return

    raw_chars = len(text)
    text = clean_text(text)
    chars = len(text)
    print(f"\n  Cleaned: {raw_chars:,} -> {chars:,} characters ({raw_chars - chars:,} removed)")
    chunks = split_text(text)
    n = len(chunks)
    print(f"\n{chars:,} characters -> {n} chunks")

    timestamp = time.strftime("%Y%m%d-%H%M%S")
    output_path = str(OUTPUT_DIR / f"tts-{timestamp}.mp3")

    with tempfile.TemporaryDirectory() as tmpdir:
        print(f"Generating audio with {min(WORKERS, n)} parallel calls...")
        t0 = time.time()

        results = {}
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            futures = {
                pool.submit(tts_chunk, i, chunk, tmpdir): i
                for i, chunk in enumerate(chunks)
            }
            for future in as_completed(futures):
                idx, path = future.result()
                results[idx] = path
                done = len(results)
                bar = "#" * int(done / n * 30)
                print(f"\r  [{bar:<30}] {done}/{n}", end="", flush=True)

        elapsed = time.time() - t0
        print(f"\n  API calls done in {elapsed:.1f}s")

        # Order files by index
        ordered = [results[i] for i in sorted(results.keys())]

        if len(ordered) == 1:
            import shutil
            shutil.copy2(ordered[0], output_path)
        else:
            print("  Concatenating chunks...")
            concat_mp3(ordered, output_path)

    size_mb = os.path.getsize(output_path) / (1024 * 1024)
    print(f"\nDone! {size_mb:.1f} MB")
    print(f"  {output_path}")
    print()

    # Auto-open on macOS
    os.system(f'open "{output_path}"')


if __name__ == "__main__":
    main()
