#!/data/data/com.termux/files/usr/bin/bash
pkg update -y
pkg install -y python ffmpeg
pip install --upgrade pip setuptools wheel
pip install -r requirements.txt
python app.py