import argparse
import os
import subprocess
import sys
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ASCII_CHARS = "@%#*+=-:. "  # darkest -> lightest


@dataclass
class VideoInfo:
    width: int
    height: int
    fps: float
    frames: int | None


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def ffprobe_info(ffprobe: str, inp: str) -> VideoInfo:
    p = run([
        ffprobe, "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate,nb_frames",
        "-of", "default=nk=1:nw=1",
        inp
    ])
    if p.returncode != 0:
        raise RuntimeError(f"ffprobe failed:\n{p.stderr}")

    lines = [x.strip() for x in p.stdout.splitlines() if x.strip()]
    if len(lines) < 3:
        raise RuntimeError(f"ffprobe output unexpected:\n{p.stdout}\n{p.stderr}")

    w = int(lines[0])
    h = int(lines[1])

    rate = lines[2]  # "30000/1001" or "30/1"
    if "/" in rate:
        a, b = rate.split("/", 1)
        fps = float(a) / float(b)
    else:
        fps = float(rate)

    frames = None
    if len(lines) >= 4:
        try:
            frames = int(lines[3])
        except Exception:
            frames = None

    return VideoInfo(width=w, height=h, fps=fps, frames=frames)


def build_lut(chars: str) -> np.ndarray:
    n = len(chars)
    lut = np.empty(256, dtype=np.uint8)
    for g in range(256):
        lut[g] = int((g / 255.0) * (n - 1))
    return lut


def pick_font(font_path: str | None, font_px: int) -> ImageFont.ImageFont:
    if font_path:
        return ImageFont.truetype(font_path, font_px)

    for name in ["consola.ttf", "Consolas.ttf", "CascadiaMono.ttf", "cour.ttf"]:
        try:
            return ImageFont.truetype(name, font_px)
        except Exception:
            pass

    return ImageFont.load_default()


def default_output_path(input_path: str) -> str:
    folder = os.path.dirname(input_path)
    base = os.path.splitext(os.path.basename(input_path))[0]
    return os.path.join(folder, f"{base}_ascii.mp4")


def main():
    ap = argparse.ArgumentParser(description="convert video to ascii mp4")
    ap.add_argument("input", help="input video (mp4 etc)")
    ap.add_argument("output", nargs="?", default=None,
                    help="output mp4 (optional). if omitted, writes next to input as *_ascii.mp4")
    ap.add_argument("--cols", type=int, default=160, help="ascii width in characters")
    ap.add_argument("--font_px", type=int, default=12, help="font size in pixels")
    ap.add_argument("--font", default=None, help="path to a .ttf monospace font")
    ap.add_argument("--fps", type=float, default=0.0, help="override fps (0 = keep source)")
    ap.add_argument("--bg", default="#000000", help="background color")
    ap.add_argument("--fg", default="#f7f7f7", help="text color")
    ap.add_argument("--keep_audio", action="store_true", help="attempt to keep original audio")
    ap.add_argument("--crf", type=int, default=20, help="x264 crf (lower = better quality)")
    args = ap.parse_args()

    ffmpeg = "ffmpeg"
    ffprobe = "ffprobe"

    inp = args.input
    outp = args.output or default_output_path(inp)

    if not os.path.isfile(inp):
        raise FileNotFoundError(f"input not found: {inp}")

    out_dir = os.path.dirname(outp) or "."
    if not os.path.isdir(out_dir):
        raise FileNotFoundError(f"output folder not found: {out_dir}")

    info = ffprobe_info(ffprobe, inp)
    fps = args.fps if args.fps and args.fps > 0 else info.fps

    # ascii grid size
    rows = max(1, int((info.height / info.width) * args.cols * 0.55))

    # decode frames: scaled + grayscale for speed, raw gray bytes to stdout
    decode_cmd = [
        ffmpeg, "-v", "error",
        "-i", inp,
        "-vf", f"scale={args.cols}:{rows},format=gray",
        "-r", str(fps),
        "-f", "rawvideo",
        "-pix_fmt", "gray",
        "pipe:1"
    ]

    # font + output pixel resolution
    font = pick_font(args.font, args.font_px)
    dummy = Image.new("RGB", (10, 10))
    ddraw = ImageDraw.Draw(dummy)
    bbox = ddraw.textbbox((0, 0), "M", font=font)
    cell_w = max(1, bbox[2] - bbox[0])
    cell_h = max(1, bbox[3] - bbox[1])

    out_w = args.cols * cell_w
    out_h = rows * cell_h

    # encode frames: raw rgb to stdin, mp4 via x264
    encode_cmd = [
        ffmpeg, "-y",
        "-v", "error",
        "-f", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{out_w}x{out_h}",
        "-r", str(fps),
        "-i", "pipe:0",
        "-c:v", "libx264",
        "-crf", str(args.crf),
        "-pix_fmt", "yuv420p",
        outp
    ]

    lut = build_lut(ASCII_CHARS)

    dec = subprocess.Popen(decode_cmd, stdout=subprocess.PIPE)
    enc = subprocess.Popen(encode_cmd, stdin=subprocess.PIPE)

    frame_bytes = args.cols * rows  # gray8 bytes per frame
    total = info.frames if info.frames and info.frames > 0 else None
    i = 0

    try:
        while True:
            raw = dec.stdout.read(frame_bytes)
            if not raw or len(raw) < frame_bytes:
                break

            gray = np.frombuffer(raw, dtype=np.uint8).reshape((rows, args.cols))
            idx = lut[gray]

            # build ascii lines
            lines = ["".join(ASCII_CHARS[j] for j in idx[r]) for r in range(rows)]
            ascii_frame = "\n".join(lines)

            # render to image
            img = Image.new("RGB", (out_w, out_h), color=args.bg)
            draw = ImageDraw.Draw(img)
            draw.multiline_text((0, 0), ascii_frame, fill=args.fg, font=font, spacing=0)

            enc.stdin.write(img.tobytes())

            i += 1
            if i % 30 == 0:
                if total:
                    pct = (i / total) * 100.0
                    print(f"\rframes: {i}/{total} ({pct:.1f}%)", end="", flush=True)
                else:
                    print(f"\rframes: {i}", end="", flush=True)

    finally:
        try:
            if enc.stdin:
                enc.stdin.flush()
                enc.stdin.close()
        except Exception:
            pass

        dec.wait()
        enc.wait()
        print()

    if dec.returncode != 0:
        raise RuntimeError("ffmpeg decode failed")
    if enc.returncode != 0:
        raise RuntimeError("ffmpeg encode failed")

    if args.keep_audio:
        tmp_out = outp + ".tmp.mp4"
        os.replace(outp, tmp_out)
        mux_cmd = [
            ffmpeg, "-y", "-v", "error",
            "-i", tmp_out,
            "-i", inp,
            "-map", "0:v:0",
            "-map", "1:a:0?",
            "-c:v", "copy",
            "-c:a", "aac",
            "-shortest",
            outp
        ]
        p = run(mux_cmd)
        os.remove(tmp_out)
        if p.returncode != 0:
            raise RuntimeError(f"audio mux failed:\n{p.stderr}")

    print(f"done -> {outp}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\nerror: {e}", file=sys.stderr)
        sys.exit(1)
