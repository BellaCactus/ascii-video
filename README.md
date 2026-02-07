<div align="center">

# ♡ ascii video

mp4 → **ascii** → mp4.  
**offline** conversion using **python + ffmpeg**.

![python](https://img.shields.io/badge/python-3.10%2B-ff78c8?style=for-the-badge)
![ffmpeg](https://img.shields.io/badge/ffmpeg-required-0b0b0b?style=for-the-badge)
![license](https://img.shields.io/badge/license-MIT-ffb3e6?style=for-the-badge)

</div>

---

## what it does

- takes a normal video (mp4, etc)
- converts each frame to ascii
- renders the ascii back into real pixels
- encodes it as a new mp4 (optionally keeps audio)

output file defaults to: `yourvideo_ascii.mp4` next to the input.

---

## requirements

- **python 3.10+**
- **ffmpeg + ffprobe** available on PATH

python deps:
- `numpy`
- `Pillow`

---

## install

### windows (easy)

1) install ffmpeg

```powershell
winget install Gyan.FFmpeg
```

2) make a venv + install deps

```powershell
py -m venv .venv
.\.venv\Scripts\activate
py -m pip install -r requirements.txt
```

### mac/linux

install ffmpeg with your package manager, then:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

---

## usage

### simplest (auto output name)

```powershell
py .\ascii_video.py "C:\\path\\to\\video.mp4"
```

### pick output file

```powershell
py .\ascii_video.py "C:\\path\\to\\video.mp4" "C:\\path\\to\\video_ascii.mp4"
```

### keep audio

```powershell
py .\ascii_video.py "C:\\path\\to\\video.mp4" --keep_audio
```

### quality / speed knobs

- `--cols` (default `160`): ascii width in characters
  - higher = more detail, slower
- `--font_px` (default `12`): text size (also affects output resolution)
- `--crf` (default `20`): x264 quality
  - lower = better quality, bigger file

example:

```powershell
py .\ascii_video.py "C:\\path\\to\\video.mp4" --cols 120 --font_px 12 --crf 22 --keep_audio
```

---

## notes

- input file is never modified.
- output is overwritten if it already exists.
- if ffmpeg isn’t found, confirm `ffmpeg -version` works in your terminal.

---

## files

- `ascii_video.py` main script
- `requirements.txt` python deps

