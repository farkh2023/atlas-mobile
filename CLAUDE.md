# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Atlas Mobile is a Python Flask application that generates documentary-style videos from text files. It uses OpenAI APIs to create storyboards, images, and narration, then stitches them into an MP4 using FFmpeg.

## Running the App

```bash
# Install dependencies
pip install -r atlas-mobile/requirements.txt

# Run the Flask server (listens on 127.0.0.1:8000)
cd atlas-mobile && python app.py
```

The `start.sh` script is specific to **Termux** (Android terminal) and installs system packages via `pkg` before running. On a standard Linux/macOS/Windows system, install FFmpeg via your system package manager and use the commands above.

## Environment Configuration

Copy or edit `atlas-mobile/.env` with these keys:

| Variable | Purpose |
|---|---|
| `OPENAI_API_KEY` | OpenAI API key |
| `OPENAI_TEXT_MODEL` | LLM for storyboard generation (e.g. `gpt-4o-mini`) |
| `OPENAI_IMAGE_MODEL` | Image generation model (e.g. `gpt-image-1`) |
| `OPENAI_TTS_MODEL` | TTS model (e.g. `gpt-4o-mini-tts`) |
| `OPENAI_VOICE` | TTS voice name (e.g. `alloy`) |
| `SCENES_COUNT` | Number of scenes per video (default `6`) |
| `VIDEO_SIZE` | Output resolution (e.g. `1536x1024`) |

## Architecture

Everything lives in `atlas-mobile/app.py` (~300 lines). The request flow for `POST /generate`:

1. Validate uploaded `.txt` file (≥ 50 chars)
2. Create a unique job directory: `atlas-mobile/work/<12-char-id>/` with `images/`, `audio/`, `clips/` subdirs
3. Call OpenAI (`/v1/responses`) to produce a JSON storyboard of N scenes, each with `narration` and `image_prompt`
4. For each scene in parallel (sequential loop): generate image via OpenAI image API → generate speech via TTS → combine into clip MP4 via FFmpeg
5. Concatenate all clips into a final MP4 and stream it back as a file download

**Key functions in `app.py`:**
- `storyboard()` — LLM call to break script into scenes; prompt is written in French
- `generate_image()` — calls OpenAI image API, saves PNG
- `generate_speech()` — calls OpenAI TTS, saves MP3
- `make_clip()` — FFmpeg: loops image over audio duration to create a clip
- `concat_clips()` — FFmpeg: concatenates clips using a concat demuxer list file
- `parse_json()` — strips markdown fences before `json.loads()`

**Work directories** in `work/` are never cleaned up automatically; delete them manually when disk space is a concern.

## Known Limitations

- The Flask development server is single-threaded; it cannot handle concurrent video generation requests.
- The storyboard prompt is in French regardless of the `language` form field.
- The `/v1/responses` OpenAI endpoint used in `storyboard()` is non-standard — verify it matches the current OpenAI API spec if you update model versions.
- The "Mode vidéo" `<select>` element is duplicated in the HTML form (lines ~240–250).
- No cleanup of `work/` job directories.
