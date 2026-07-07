"""
clip_cutter.py — Cut real video clips from source videos at exact timestamps.

ARCHITECTURE (correct):
  -ss {start}  -i {video_file}    ← video as PRIMARY input  [0:v][0:a]
  -i {overlay_png}                ← PNG overlay as SECOND input [1:v]
  filter_complex:
    [0:v] scale+pad → [bg]
    [bg][1:v] overlay → [out]
  -map [out]   ← output the composited video
  -map 0:a?    ← pass through original audio

This is the ONLY correct way to show real video + overlay in FFmpeg.
Using lavfi color=black as input produces a black screen — do NOT use that here.
"""

from __future__ import annotations

import logging
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

WIDTH    = int(os.getenv("REEL_WIDTH",  "1080"))
HEIGHT   = int(os.getenv("REEL_HEIGHT", "1920"))
FPS      = int(os.getenv("REEL_FPS",   "30"))
PRE_ROLL    = float(os.getenv("CLIP_PRE_ROLL",   "0.3"))
POST_ROLL   = float(os.getenv("CLIP_POST_ROLL",  "0.5"))
MAX_CLIP    = float(os.getenv("CLIP_MAX_DURATION","12.0"))

_PIL_FONTS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]


def _ffmpeg(*args, cwd=None):
    cmd = ["ffmpeg", "-y", "-loglevel", "error"] + list(args)
    logger.debug("FFmpeg: %s", " ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if r.returncode != 0:
        raise RuntimeError(f"FFmpeg:\n{r.stderr[-1000:]}")
    return r


def _resolve_video_path(video_path: str) -> Optional[str]:
    """Resolve video path — tries multiple locations."""
    if not video_path:
        return None
    p = Path(video_path)
    if p.exists():
        return str(p)
    # Try common roots
    for root in [Path.home()/"reels", Path.home()/"reels"/"backend",
                 Path.cwd(), Path.cwd()/"backend"]:
        for candidate in [root / p.name, root / video_path]:
            if candidate.exists():
                logger.info("Resolved %s → %s", video_path, candidate)
                return str(candidate)
    logger.error("Video not found: %s", video_path)
    return None


def _probe(path: str, select: str, entries: str) -> str:
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", select,
             "-show_entries", entries, "-of", "csv=p=0", path],
            capture_output=True, text=True)
        return r.stdout.strip()
    except Exception:
        return ""


def _has_audio(path: str) -> bool:
    return "audio" in _probe(path, "a", "stream=codec_type")


def _has_video(path: str) -> bool:
    return bool(_probe(path, "v", "stream=width"))


def _get_duration(path: str) -> float:
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", path], capture_output=True, text=True)
        return float(r.stdout.strip() or 0)
    except Exception:
        return 0.0


def _pil_font(size: int):
    try:
        from PIL import ImageFont
        for fp in _PIL_FONTS:
            if Path(fp).exists():
                return ImageFont.truetype(fp, size)
        return ImageFont.load_default()
    except Exception:
        from PIL import ImageFont
        return ImageFont.load_default()


def _make_overlay_png(
    subtitle: str,
    label: str,
    label_color: tuple,
    date_str: str,
    output_png: str,
) -> None:
    """Create transparent overlay PNG: label (top-left) + date (top-right) + subtitle bar (bottom)."""
    from PIL import Image, ImageDraw

    img  = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    label_font = _pil_font(46)
    sub_font   = _pil_font(40)
    date_font  = _pil_font(34)

    col = label_color if len(label_color) == 4 else (*label_color, 255)

    # Label badge top-left
    if label:
        lb = draw.textbbox((0, 0), label, font=label_font)
        lw, lh = lb[2]-lb[0], lb[3]-lb[1]
        pad = 16
        draw.rounded_rectangle([44-pad, 64-pad, 44+lw+pad, 64+lh+pad],
                                radius=10, fill=(0, 0, 0, 190))
        draw.text((44, 64), label, font=label_font, fill=col)

    # Date badge top-right
    if date_str:
        db = draw.textbbox((0, 0), date_str, font=date_font)
        dw, dh = db[2]-db[0], db[3]-db[1]
        dx = WIDTH - dw - 44 - 16
        draw.rounded_rectangle([dx-16, 72-16, dx+dw+16, 72+dh+16],
                                radius=8, fill=(0, 0, 0, 190))
        draw.text((dx, 72), date_str, font=date_font, fill=col)

    # Subtitle bar bottom
    def wrap(text, font, max_w):
        words, lines, cur = text.split(), [], ""
        for w in words:
            test = f"{cur} {w}".strip()
            bb = draw.textbbox((0, 0), test, font=font)
            if bb[2]-bb[0] <= max_w:
                cur = test
            else:
                if cur: lines.append(cur)
                cur = w
        if cur: lines.append(cur)
        return lines

    sub_lines = wrap(subtitle, sub_font, WIDTH - 80)
    sub_lh    = 52
    bar_h     = len(sub_lines) * sub_lh + 50
    bar_y     = HEIGHT - bar_h

    draw.rectangle([0, bar_y, WIDTH, HEIGHT], fill=(0, 0, 0, 185))

    for i, line in enumerate(sub_lines):
        if not line.strip(): continue
        bb = draw.textbbox((0, 0), line, font=sub_font)
        sx = (WIDTH - (bb[2]-bb[0])) // 2
        sy = bar_y + 22 + i * sub_lh
        draw.text((sx+2, sy+2), line, font=sub_font, fill=(0, 0, 0, 200))
        draw.text((sx,   sy),   line, font=sub_font, fill=(255, 255, 255, 255))

    img.save(output_png, "PNG")


def cut_clip(
    video_path: str,
    start_seconds: float,
    end_seconds: float,
    output_path: str,
    subtitle: str = "",
    label: str = "",
    label_color: tuple = (255, 255, 255),
    date_str: str = "",
    pre_roll: float = PRE_ROLL,
    post_roll: float = POST_ROLL,
    max_duration: float = MAX_CLIP,
) -> bool:
    """
    Cut a clip from video_path, overlay subtitle+label, save to output_path.

    FFmpeg structure (CORRECT):
      [0] = video file (primary — shows actual footage)
      [1] = PNG overlay (transparent label/subtitle layer)
      output = [0:v] scaled+padded → composited with [1:v]

    Returns True on success, False on any failure.
    """
    # 1. Resolve path
    resolved = _resolve_video_path(video_path)
    if not resolved:
        logger.error("❌ Video not found: %s", video_path)
        return False

    # 2. Check streams
    has_vid = _has_video(resolved)
    has_aud = _has_audio(resolved)
    if not has_vid:
        logger.error("❌ No video stream in: %s", Path(resolved).name)
        return False
    if not has_aud:
        logger.warning("⚠️  No audio in %s — will mute clip", Path(resolved).name)

    # 3. Check start time vs duration
    total = _get_duration(resolved)
    if total > 0 and start_seconds >= total:
        logger.error(
            "❌ start_seconds=%.1f exceeds video length=%.1f for %s",
            start_seconds, total, Path(resolved).name
        )
        return False

    # 4. Calculate timing
    actual_start = max(0.0, start_seconds - pre_roll)
    actual_end   = min(total or 99999, end_seconds + post_roll)
    duration     = min(actual_end - actual_start, max_duration)
    if duration <= 0:
        logger.error("❌ Invalid duration: %.1f", duration)
        return False

    logger.info(
        "Cutting: %s [%.1fs → +%.1fs] audio=%s video=%s",
        Path(resolved).name, actual_start, duration, has_aud, has_vid
    )

    # 5. Generate overlay PNG
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
        overlay_png = f.name

    try:
        try:
            from PIL import Image
            has_pillow = True
        except ImportError:
            has_pillow = False
            logger.warning("Pillow not installed (pip install Pillow) — no overlay")

        if (subtitle or label) and has_pillow:
            _make_overlay_png(subtitle, label, label_color, date_str, overlay_png)

            # FFmpeg: video as [0], PNG as [1], composite output
            _ffmpeg(
                "-ss",  str(actual_start),
                "-i",   resolved,           # [0] — REAL VIDEO
                "-i",   overlay_png,         # [1] — transparent PNG overlay
                "-t",   str(duration),
                "-filter_complex",
                (
                    f"[0:v]scale={WIDTH}:{HEIGHT}:"
                    f"force_original_aspect_ratio=decrease,"
                    f"pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2:"
                    f"color=black[bg];"
                    f"[bg][1:v]overlay=0:0[out]"
                ),
                "-map",     "[out]",
                "-map",     "0:a?" if has_aud else "-an",
                "-c:v",     "libx264",
                "-preset",  "fast",
                "-c:a",     "aac",
                "-ar",      "44100",
                "-pix_fmt", "yuv420p",
                "-r",       str(FPS),
                output_path,
            )

        else:
            # No overlay — just re-encode to standard reel format
            audio_args = ["-c:a", "aac", "-ar", "44100"] if has_aud else ["-an"]
            _ffmpeg(
                "-ss",  str(actual_start),
                "-i",   resolved,
                "-t",   str(duration),
                "-vf",  (
                    f"scale={WIDTH}:{HEIGHT}:"
                    f"force_original_aspect_ratio=decrease,"
                    f"pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2:color=black"
                ),
                "-c:v",     "libx264",
                "-preset",  "fast",
                *audio_args,
                "-pix_fmt", "yuv420p",
                "-r",       str(FPS),
                output_path,
            )

        size_kb = Path(output_path).stat().st_size // 1024
        logger.info("✅ Clip saved: %s (%d KB)", Path(output_path).name, size_kb)
        return True

    except RuntimeError as e:
        logger.error("❌ FFmpeg failed cutting %s:\n%s",
                     Path(resolved).name, str(e)[:400])
        return False
    except Exception as e:
        logger.error("❌ Unexpected error: %s", e)
        return False
    finally:
        Path(overlay_png).unlink(missing_ok=True)


def cut_clip_for_statement(statement, output_path: str, label: str = "",
                            label_color: tuple = (255,255,255), date_str: str = "",
                            pre_roll: float = PRE_ROLL, post_roll: float = POST_ROLL,
                            max_duration: float = MAX_CLIP) -> bool:
    vp     = getattr(statement, "video_path",         None)
    ts     = getattr(statement, "video_timestamp",     None)
    ts_end = getattr(statement, "video_timestamp_end", None)
    if not vp or ts is None:
        logger.error("Statement missing video_path or timestamp")
        return False
    end_time = ts_end if (ts_end and ts_end > ts) else ts + 7.0
    if not date_str and getattr(statement, "timestamp", None):
        date_str = str(statement.timestamp.year)
    return cut_clip(vp, ts, end_time, output_path, statement.text,
                    label, label_color, date_str, pre_roll, post_roll, max_duration)


# ── Self-test ─────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    G="\033[92m"; R="\033[91m"; E="\033[0m"

    test_videos = [
        Path.home()/"reels"/"test_tinubu.mp4",
        Path.home()/"reels"/"speech_tinubu_2022.mp4",
    ]
    vid = next((str(v) for v in test_videos if v.exists()), None)
    if not vid:
        print(f"{R}No test video found{E}"); sys.exit(1)

    out = "/tmp/test_clip_output.mp4"
    print(f"Cutting clip from: {vid}")
    ok = cut_clip(vid, 10.0, 17.0, out,
                  subtitle="This is the actual spoken text shown as subtitle",
                  label="THE PROMISE", label_color=(255, 68, 68),
                  date_str="2023")
    if ok:
        size = Path(out).stat().st_size // 1024
        print(f"{G}✅ Clip: {out} ({size} KB){E}")
        print(f"Preview: xdg-open {out}")
    else:
        print(f"{R}❌ Failed{E}")
