import base64
import json
import os
import re
import shutil
import subprocess
import uuid
from pathlib import Path

import requests
from dotenv import load_dotenv
from flask import Flask, request, send_file

load_dotenv()

app = Flask(__name__)

BASE_DIR = Path(__file__).parent.resolve()
WORK_DIR = BASE_DIR / "work"
WORK_DIR.mkdir(exist_ok=True)

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_TEXT_MODEL = os.getenv("OPENAI_TEXT_MODEL", "gpt-4o-mini")
OPENAI_IMAGE_MODEL = os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-1")
OPENAI_TTS_MODEL = os.getenv("OPENAI_TTS_MODEL", "gpt-4o-mini-tts")
OPENAI_VOICE = os.getenv("OPENAI_VOICE", "alloy")
SCENES_COUNT = int(os.getenv("SCENES_COUNT", "6"))
VIDEO_SIZE = os.getenv("VIDEO_SIZE", "1536x1024")

def api_headers():
    return {
        "Authorization": f"Bearer {OPENAI_API_KEY}",
        "Content-Type": "application/json",
    }

def ffmpeg_exists():
    return shutil.which("ffmpeg") is not None

def parse_json(text: str):
    text = text.strip()
    text = re.sub(r"^```json\s*", "", text, flags=re.I)
    text = re.sub(r"^```\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    return json.loads(text[start:end + 1])
def storyboard(script_text: str, title: str, language: str):
    prompt = f"""
Découpe ce texte en scènes vidéo courtes.

Format JSON :
{{
 "scenes":[
  {{
   "narration":"texte court (1-2 phrases)",
   "image_prompt":"cinematic visual prompt in english"
  }}
 ]
}}

Règles :
- max 12 scènes
- narration courte et impactante
- style documentaire cinématographique
- cohérence visuelle
- prompts en anglais

Texte :
{script_text[:4000]}
"""

    r = requests.post(
        "https://api.openai.com/v1/responses",
        headers=api_headers(),
        json={"model": OPENAI_TEXT_MODEL, "input": prompt},
        timeout=180,
    )

    data = r.json()
    output = data.get("output_text", "")
    return parse_json(output)["scenes"]
def generate_image(prompt: str, out_path: Path):
    r = requests.post(
        "https://api.openai.com/v1/images/generations",
        headers=api_headers(),
        json={
            "model": OPENAI_IMAGE_MODEL,
            "prompt": prompt,
            "size": VIDEO_SIZE,
            "quality": "medium",
            "output_format": "png",
        },
        timeout=300,
    )
    r.raise_for_status()
    b64 = r.json()["data"][0]["b64_json"]
    out_path.write_bytes(base64.b64decode(b64))

def generate_speech(text: str, out_path: Path):
    r = requests.post(
        "https://api.openai.com/v1/audio/speech",
        headers=api_headers(),
        json={
            "model": OPENAI_TTS_MODEL,
            "voice": OPENAI_VOICE,
            "input": text[:4000],
            "response_format": "mp3",
        },
        timeout=300,
    )
    r.raise_for_status()
    out_path.write_bytes(r.content)

def make_clip(image_path: Path, audio_path: Path, out_path: Path):
    cmd = [
        "ffmpeg", "-y",
        "-loop", "1",
        "-i", str(image_path),
        "-i", str(audio_path),
        "-c:v", "libx264",
        "-tune", "stillimage",
        "-c:a", "aac",
        "-b:a", "192k",
        "-pix_fmt", "yuv420p",
        "-shortest",
        "-vf", "scale=1280:720,format=yuv420p",
        str(out_path),
    ]
    subprocess.run(cmd, check=True)

def concat_clips(clips, out_path: Path, job_dir: Path):
    concat_file = job_dir / "concat.txt"
    concat_file.write_text("\n".join(f"file '{c.as_posix()}'" for c in clips), encoding="utf-8")
    cmd = [
        "ffmpeg", "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(concat_file),
        "-c", "copy",
        str(out_path),
    ]
    subprocess.run(cmd, check=True)
@app.route("/")
def home():
    return """
    <!doctype html>
    <html lang="fr">
    <head>
      <meta charset="UTF-8">
      <meta name="viewport" content="width=device-width, initial-scale=1.0">
      <title>Atlas Mobile</title>
      <link rel="icon" href="data:,">
      <style>
        * { box-sizing: border-box; }

        body {
          margin: 0;
          min-height: 100vh;
          font-family: Arial, sans-serif;
          background: linear-gradient(180deg, #07152b 0%, #0b1f3d 100%);
          color: white;
          display: flex;
          align-items: center;
          justify-content: center;
          padding: 16px;
        }

        .card {
          width: 100%;
          max-width: 420px;
          background: rgba(255,255,255,0.06);
          border: 1px solid rgba(255,255,255,0.12);
          border-radius: 20px;
          padding: 20px;
          box-shadow: 0 10px 30px rgba(0,0,0,0.25);
          backdrop-filter: blur(8px);
        }

        h2 {
          margin: 0 0 8px;
          font-size: 28px;
        }

        p {
          margin: 0 0 18px;
          color: #cbd5e1;
          font-size: 14px;
        }

        label {
          display: block;
          margin: 12px 0 6px;
          font-size: 14px;
          color: #dbeafe;
        }

        input[type="text"], input[type="file"] {
          width: 100%;
          padding: 14px;
          border-radius: 14px;
          border: 1px solid #334155;
          background: #0f172a;
          color: white;
          font-size: 16px;
        }

        button {
          width: 100%;
          margin-top: 18px;
          padding: 15px;
          border: none;
          border-radius: 14px;
          background: #2563eb;
          color: white;
          font-size: 16px;
          font-weight: bold;
        }

        button:hover {
          background: #1d4ed8;
        }
      </style>
    </head>
    <body>
      <div class="card">
        <h2>Atlas Mobile</h2>
        <p>Transforme ton fichier texte en vidéo MP4.</p>

        <form action="/generate" method="post" enctype="multipart/form-data">
          <label>Titre du projet</label>
          <input type="text" name="title" value="Les Ombres de l'Atlas" />

          <label>Langue</label>
          <input type="text" name="language" value="français" />

          <label>Fichier texte</label>
          <input type="file" name="file" accept=".txt" />

          <label>Mode vidéo</label>
          <select name="mode" style="width:100%;padding:14px;border-radius:14px;border:1px solid #334155;background:#0f172a;color:white;font-size:16px;">
            <option value="auto">Automatique</option>
            <option value="tiktok">TikTok (30-60s)</option>
            <option value="doc">Documentaire (5 min)</option>
          </select>

          <button type="submit">Générer la vidéo</button>
        </form>
      </div>
    </body>
    </html>
    """

@app.route("/generate", methods=["POST"])
def generate():
    if not ffmpeg_exists():
        return "FFmpeg manquant", 500

    file = request.files.get("file")
    title = request.form.get("title", "Mon documentaire")
    language = request.form.get("language", "français")

    if not file or not file.filename.lower().endswith(".txt"):
        return "Fichier .txt requis", 400

    script_text = file.read().decode("utf-8", errors="ignore").strip()
    if len(script_text) < 50:
        return "Texte trop court", 400

    job_id = uuid.uuid4().hex[:12]
    job_dir = WORK_DIR / job_id
    images = job_dir / "images"
    audio = job_dir / "audio"
    clips = job_dir / "clips"
    images.mkdir(parents=True, exist_ok=True)
    audio.mkdir(parents=True, exist_ok=True)
    clips.mkdir(parents=True, exist_ok=True)

    scenes = storyboard(script_text, title, language)
    clip_paths = []

    for i, scene in enumerate(scenes, start=1):
        img = images / f"scene_{i:02d}.png"
        mp3 = audio / f"scene_{i:02d}.mp3"
        mp4 = clips / f"scene_{i:02d}.mp4"

        generate_image(scene["image_prompt"], img)
        generate_speech(scene["narration"], mp3)
        make_clip(img, mp3, mp4)
        clip_paths.append(mp4)

    final_video = job_dir / f"{job_id}.mp4"
    concat_clips(clip_paths, final_video, job_dir)

    return send_file(str(final_video), mimetype="video/mp4", as_attachment=True, download_name=f"{title}.mp4")

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000, debug=False)