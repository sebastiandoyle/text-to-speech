# text-to-speech

CLI tool that converts markdown documents to speech using OpenAI's TTS API with parallel processing.

Paste text in, get an MP3 out. Strips markdown formatting, citations, code blocks, and URLs before synthesis so the audio sounds natural.

## Features

- **Parallel processing** — splits text into chunks and fires 8 concurrent API calls
- **Markdown cleaning** — strips headings, bold/italic, code blocks, links, tables, list markers
- **Smart chunking** — splits at sentence boundaries (respects the 4096 char API limit)
- **Auto-concatenation** — merges chunks into a single MP3 via ffmpeg
- **Auto-opens** the result on macOS

## Setup

```bash
pip install openai
export OPENAI_API_KEY="your-key-here"
```

Requires `ffmpeg` for concatenating multi-chunk audio:

```bash
brew install ffmpeg
```

## Usage

```bash
python3 text-to-speech.py
```

Paste your text, then press **Enter twice** (or Ctrl+D) to generate. Output lands on your Desktop as `tts-YYYYMMDD-HHMMSS.mp3`.

## Configuration

Edit the constants at the top of the script:

| Variable | Default | Options |
|----------|---------|---------|
| `VOICE` | `onyx` | alloy, echo, fable, onyx, nova, shimmer |
| `MODEL` | `tts-1` | tts-1 (fast), tts-1-hd (higher quality) |
| `WORKERS` | `8` | Number of parallel API calls |
| `OUTPUT_DIR` | `~/Desktop` | Where the MP3 lands |

## License

MIT
