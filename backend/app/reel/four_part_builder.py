"""
four_part_builder.py — 4-part Mehdi/Khaby style reel builder.

APPROACH: Generate each card as a PNG image using Pillow (100% reliable text),
then convert to video with FFmpeg. No FFmpeg drawtext parsing issues.

STRUCTURE:
  Part 1: THE PROMISE  — what they said        (red,   7s)
  Part 2: THE REALITY  — what actually happened (blue,  7s)
  Part 3: THE EVIDENCE — real-world impact      (amber, 7s)
  Part 4: THE QUESTION — silent neutral card    (grey,  5s)
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# ── Config ────────────────────────────────────────────────────────────────────
WIDTH             = int(os.getenv("REEL_WIDTH",            "1080"))
HEIGHT            = int(os.getenv("REEL_HEIGHT",           "1920"))
FPS               = int(os.getenv("REEL_FPS",              "30"))
CLIP_DURATION     = int(os.getenv("REEL_CLIP_DURATION",    "7"))
EVIDENCE_DURATION = int(os.getenv("EVIDENCE_DURATION",     "7"))
QUESTION_DURATION = int(os.getenv("QUESTION_CARD_DURATION","5"))

MEDIA_DIR = Path(os.getenv("MEDIA_DIR", "./backend/media/reels"))
MEDIA_DIR.mkdir(parents=True, exist_ok=True)

# Colours (R, G, B, A)
BG          = (0,   0,   0,   255)
WHITE       = (255, 255, 255, 255)
RED         = (255, 68,  68,  255)   # THE PROMISE
BLUE        = (68,  170, 255, 255)   # THE REALITY
AMBER       = (255, 170, 0,   255)   # THE IMPACT
GREY        = (160, 160, 160, 255)   # neutral

# Font paths for Pillow
_PIL_FONTS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/ubuntu/Ubuntu-B.ttf",
]


def _get_pil_font(size: int):
    """Load a Pillow ImageFont at the given size."""
    try:
        from PIL import ImageFont
        for path in _PIL_FONTS:
            if Path(path).exists():
                return ImageFont.truetype(path, size)
        return ImageFont.load_default()
    except ImportError:
        raise RuntimeError("Pillow not installed. Run: pip install Pillow")


def _ffmpeg(*args, cwd=None):
    cmd = ["ffmpeg", "-y", "-loglevel", "error"] + list(args)
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if r.returncode != 0:
        raise RuntimeError(f"FFmpeg error:\n{r.stderr[-1000:]}")
    return r


def _has_audio(path: str) -> bool:
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "a",
             "-show_entries", "stream=codec_type", "-of", "csv=p=0", path],
            capture_output=True, text=True,
        )
        return "audio" in r.stdout
    except Exception:
        return False


def _wrap_text(text: str, font, max_width: int) -> list[str]:
    """Wrap text to fit within max_width pixels."""
    try:
        from PIL import ImageDraw, Image
        # Use a dummy draw to measure text
        img = Image.new("RGBA", (1, 1))
        draw = ImageDraw.Draw(img)

        lines = []
        # Respect explicit newlines
        paragraphs = text.replace("\\n", "\n").split("\n")
        for para in paragraphs:
            if not para.strip():
                lines.append("")
                continue
            words = para.split()
            cur = ""
            for word in words:
                test = f"{cur} {word}".strip()
                bbox = draw.textbbox((0, 0), test, font=font)
                w = bbox[2] - bbox[0]
                if w <= max_width:
                    cur = test
                else:
                    if cur:
                        lines.append(cur)
                    cur = word
            if cur:
                lines.append(cur)
        return lines
    except Exception:
        # Fallback: simple character-based wrap
        result = []
        for line in text.replace("\\n", "\n").split("\n"):
            if not line.strip():
                result.append("")
            else:
                result.append(line)
        return result


# ── PNG TEXT CARD GENERATOR ───────────────────────────────────────────────────

def _make_card_png(
    text: str,
    output_png: str,
    label: str = "",
    label_color: tuple = WHITE,
    font_size: int = 70,
    text_color: tuple = WHITE,
) -> None:
    """
    Draw a full 1080×1920 black card with text using Pillow.
    Saves to output_png.
    """
    from PIL import Image, ImageDraw, ImageFont

    img  = Image.new("RGBA", (WIDTH, HEIGHT), BG)
    draw = ImageDraw.Draw(img)

    # ── Label badge (top left) ────────────────────────────────────────────────
    if label:
        label_font = _get_pil_font(44)
        lb = draw.textbbox((0, 0), label, font=label_font)
        lw, lh = lb[2] - lb[0], lb[3] - lb[1]
        # Badge background
        pad = 14
        draw.rounded_rectangle(
            [40 - pad, 70 - pad, 40 + lw + pad, 70 + lh + pad],
            radius=8, fill=(0, 0, 0, 180),
        )
        draw.text((40, 70), label, font=label_font, fill=label_color)

    # ── Main text (centered) ──────────────────────────────────────────────────
    main_font  = _get_pil_font(font_size)
    max_w      = WIDTH - 120   # 60px margin each side
    lines      = _wrap_text(text, main_font, max_w)

    # Remove leading/trailing blank lines
    while lines and not lines[0]:   lines.pop(0)
    while lines and not lines[-1]:  lines.pop()

    if not lines:
        lines = [text[:50]]

    # Measure line height
    sample_bbox = draw.textbbox((0, 0), "Ag", font=main_font)
    line_h = (sample_bbox[3] - sample_bbox[1]) + 24   # + line gap

    total_h = len(lines) * line_h
    start_y = (HEIGHT - total_h) // 2

    for i, line in enumerate(lines):
        if not line.strip():
            continue
        bbox = draw.textbbox((0, 0), line, font=main_font)
        lw   = bbox[2] - bbox[0]
        x    = (WIDTH - lw) // 2
        y    = start_y + i * line_h
        # Subtle text shadow for readability
        draw.text((x + 2, y + 2), line, font=main_font, fill=(0, 0, 0, 180))
        draw.text((x, y),         line, font=main_font, fill=text_color)

    img.save(output_png, "PNG")


def _png_to_video(png_path: str, duration: int, output: str) -> None:
    """Convert a static PNG image to a video of given duration."""
    _ffmpeg(
        "-loop", "1",
        "-i", png_path,
        "-c:v", "libx264",
        "-t", str(duration),
        "-pix_fmt", "yuv420p",
        "-vf", f"scale={WIDTH}:{HEIGHT}",
        "-r", str(FPS),
        output,
    )


def _text_card(
    text: str,
    duration: int,
    output: str,
    label: str = "",
    label_color: tuple = WHITE,
    font_size: int = 70,
    text_color: tuple = WHITE,
) -> None:
    """Generate a text card video (PNG → video)."""
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
        png = f.name
    try:
        _make_card_png(text, png, label=label, label_color=label_color,
                       font_size=font_size, text_color=text_color)
        _png_to_video(png, duration, output)
    finally:
        Path(png).unlink(missing_ok=True)


# ── VIDEO CLIP WITH OVERLAY ───────────────────────────────────────────────────

def _make_subtitle_overlay_png(
    subtitle: str,
    label: str,
    label_color: tuple,
    date_str: str,
    output_png: str,
) -> None:
    """
    Create a transparent PNG overlay for video clips.
    Contains: label badge (top-left), date badge (top-right), subtitle bar (bottom).
    """
    from PIL import Image, ImageDraw

    img  = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    label_font    = _get_pil_font(44)
    sub_font      = _get_pil_font(40)
    date_font     = _get_pil_font(34)

    # ── Label badge (top left) ────────────────────────────────────────────────
    lb = draw.textbbox((0, 0), label, font=label_font)
    lw, lh = lb[2] - lb[0], lb[3] - lb[1]
    pad = 14
    draw.rounded_rectangle([40-pad, 70-pad, 40+lw+pad, 70+lh+pad],
                            radius=8, fill=(0, 0, 0, 180))
    draw.text((40, 70), label, font=label_font, fill=label_color)

    # ── Date badge (top right) ────────────────────────────────────────────────
    if date_str:
        db = draw.textbbox((0, 0), date_str, font=date_font)
        dw, dh = db[2] - db[0], db[3] - db[1]
        x = WIDTH - dw - 40 - pad
        draw.rounded_rectangle([x-pad, 76-pad, x+dw+pad, 76+dh+pad],
                                radius=8, fill=(0, 0, 0, 180))
        draw.text((x, 76), date_str, font=date_font, fill=label_color)

    # ── Subtitle bar (bottom) ─────────────────────────────────────────────────
    max_w     = WIDTH - 80
    sub_lines = _wrap_text(subtitle, sub_font, max_w)
    sub_lh    = 54   # line height for subtitles
    bar_h     = len(sub_lines) * sub_lh + 50
    bar_y     = HEIGHT - bar_h

    draw.rectangle([0, bar_y, WIDTH, HEIGHT], fill=(0, 0, 0, 180))

    for i, line in enumerate(sub_lines):
        if not line.strip():
            continue
        sb   = draw.textbbox((0, 0), line, font=sub_font)
        sw   = sb[2] - sb[0]
        sx   = (WIDTH - sw) // 2
        sy   = bar_y + 20 + i * sub_lh
        draw.text((sx+2, sy+2), line, font=sub_font, fill=(0, 0, 0, 200))
        draw.text((sx,   sy),   line, font=sub_font, fill=WHITE)

    img.save(output_png, "PNG")


def _video_clip(
    video_path: str,
    start_time: float,
    duration: int,
    output: str,
    subtitle: str,
    label: str,
    label_color: tuple,
    date_str: str = "",
) -> bool:
    """
    Cut clip from video, scale to reel size, overlay subtitle/label PNG.
    Returns True on success, False on failure.
    """
    if not video_path or not Path(video_path).exists():
        logger.warning("Video not found: %s", video_path)
        return False
    if not _has_audio(video_path):
        logger.warning("No audio: %s", video_path)
        return False

    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
        overlay_png = f.name

    try:
        _make_subtitle_overlay_png(subtitle, label, label_color, date_str, overlay_png)

        # Scale video + overlay the PNG using overlay filter
        _ffmpeg(
            "-ss",  str(start_time),
            "-i",   video_path,
            "-i",   overlay_png,
            "-t",   str(duration),
            "-filter_complex",
            f"[0:v]scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease,"
            f"pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2:color=black[bg];"
            f"[bg][1:v]overlay=0:0[out]",
            "-map", "[out]",
            "-map", "0:a",
            "-c:v", "libx264",
            "-c:a", "aac", "-ar", "44100",
            "-pix_fmt", "yuv420p",
            output,
        )
        return True
    except RuntimeError as e:
        logger.warning("Clip failed: %s", e)
        return False
    finally:
        Path(overlay_png).unlink(missing_ok=True)


# ── CONCAT ────────────────────────────────────────────────────────────────────

def _normalize_clip(clip_path: str, output_path: str) -> None:
    """
    Re-encode clip to guaranteed standard format.
    This ensures all clips have identical codec/sample-rate/resolution
    so concat works perfectly with no stream mismatches.
    Standard: H264 video + AAC audio 44100Hz, 1080x1920 @ 30fps
    """
    _ffmpeg(
        "-i", clip_path,
        # Video: force exact resolution and framerate
        "-vf",  f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease,"
                f"pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2:color=black,"
                f"fps={FPS}",
        "-c:v", "libx264", "-preset", "fast",
        "-pix_fmt", "yuv420p",
        # Audio: force mono AAC 44100 (handles clips with/without audio)
        "-c:a", "aac", "-ar", "44100", "-ac", "1",
        "-af",  "apad",              # pad with silence if audio is short
        "-shortest",                  # trim to shortest stream
        output_path,
    )


def _concat(clips: list[str], output: str) -> None:
    """
    Concatenate clips with guaranteed audio/video sync.
    Re-encodes each clip to standard format first, then uses
    concat demuxer with stream copy for perfect joins.
    """
    out_dir = Path(output).parent

    # Step 1: Normalize all clips to identical format
    normalized = []
    for i, clip in enumerate(clips):
        norm_path = str(out_dir / f"norm_{i:02d}.mp4")
        try:
            _normalize_clip(clip, norm_path)
            normalized.append(norm_path)
        except RuntimeError as e:
            logger.warning("Normalization failed for clip %d, using original: %s", i, e)
            normalized.append(clip)

    # Step 2: Concat the normalized clips
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".txt", delete=False, dir=out_dir
    ) as f:
        for c in normalized:
            f.write(f"file '{Path(c).name}'\n")
        lst = f.name

    try:
        _ffmpeg(
            "-f", "concat", "-safe", "0",
            "-i", lst,
            "-c", "copy",           # stream copy — no re-encode at concat stage
            output,
            cwd=str(out_dir),
        )
    finally:
        Path(lst).unlink(missing_ok=True)
        # Clean up normalized clips
        for p in normalized:
            if "norm_" in p:
                Path(p).unlink(missing_ok=True)


# ── PUBLIC API ────────────────────────────────────────────────────────────────

def build_four_part_reel(
    promise:  dict,
    reality:  dict,
    evidence: dict,
    person_name: str,
    closing_question: str = "",
    output_dir: str = str(MEDIA_DIR),
) -> str:
    """
    Build a 4-part reel. Each part dict:
        text        (str)   — quote or description text
        video_path  (str)   — local .mp4 (or None → text card)
        timestamp   (float) — start time in source video
        date        (str)   — date label e.g. "February 2023"
        label       (str)   — part label e.g. "THE PROMISE"

    Returns path to generated .mp4.
    """
    if not shutil.which("ffmpeg"):
        raise RuntimeError("FFmpeg not found. Install: sudo apt install ffmpeg")

    # Check Pillow
    try:
        from PIL import Image
    except ImportError:
        raise RuntimeError("Pillow not installed. Run: pip install Pillow")

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    outfile = str(out_dir / f"reel4_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4")

    if not closing_question:
        closing_question = "Same person.\nTwo different moments.\n\nYou decide."

    with tempfile.TemporaryDirectory() as tmp:
        parts = []

        from backend.app.reel.clip_cutter import cut_clip

        def _make_part(part_dict, out_path, label_default, color, duration, font_size=70):
            """Try real clip first, fall back to text card with explanation."""
            vp     = part_dict.get("video_path")
            ts     = part_dict.get("timestamp")
            ts_end = part_dict.get("timestamp_end")
            text   = part_dict.get("text", "")
            label  = part_dict.get("label", label_default)
            date   = part_dict.get("date", "")

            # Try real video clip
            if vp and ts is not None:
                end_time = ts_end if ts_end else ts + CLIP_DURATION
                logger.info(
                    "Attempting real clip: %s [%.1fs → %.1fs]",
                    Path(vp).name if vp else "None", ts, end_time
                )
                ok = cut_clip(
                    video_path=vp, start_seconds=ts, end_seconds=end_time,
                    output_path=out_path, subtitle=text,
                    label=label, label_color=color, date_str=date,
                    max_duration=float(duration) + 5.0,  # allow 5s extra
                )
                if ok:
                    size_kb = Path(out_path).stat().st_size // 1024
                    logger.info("✅ Real clip for '%s': %d KB", label, size_kb)
                    return
                else:
                    logger.warning(
                        "⚠️  Real clip FAILED for '%s' — falling back to text card. "
                        "video=%s ts=%.1f", label, vp, ts
                    )
            else:
                logger.info(
                    "No video data for '%s' (vp=%s, ts=%s) — using text card",
                    label, vp, ts
                )

            # Fallback: text card
            _text_card(text, duration, out_path, label=label,
                       label_color=color, font_size=font_size)

        # Part 1 — Promise
        p1 = f"{tmp}/01_promise.mp4"
        _make_part(promise, p1, "THE PROMISE", RED, CLIP_DURATION)
        parts.append(p1)

        # Part 2 — Reality
        p2 = f"{tmp}/02_reality.mp4"
        _make_part(reality, p2, "THE REALITY", BLUE, CLIP_DURATION)
        parts.append(p2)

        # Part 3 — Evidence
        p3 = f"{tmp}/03_evidence.mp4"
        _make_part(evidence, p3, "THE IMPACT", AMBER, EVIDENCE_DURATION, font_size=60)
        parts.append(p3)

        # Part 4 — Question
        p4 = f"{tmp}/04_question.mp4"
        _text_card(
            closing_question, QUESTION_DURATION, p4,
            text_color=GREY,
            font_size=58,
        )
        parts.append(p4)

        # Concat
        concat = f"{tmp}/concat.mp4"
        _concat(parts, concat)
        shutil.move(concat, outfile)

    size_kb = Path(outfile).stat().st_size // 1024
    logger.info("Reel done: %s (%d KB)", outfile, size_kb)
    return outfile


# ── BACKWARD COMPAT ───────────────────────────────────────────────────────────

def build_reel(
    stmt_a_text: str,
    stmt_b_text: str,
    person_name: str,
    output_dir: str = str(MEDIA_DIR),
    stmt_a_video: Optional[str] = None,
    stmt_a_ts: Optional[float] = None,
    stmt_b_video: Optional[str] = None,
    stmt_b_ts: Optional[float] = None,
    stmt_a_year: str = "",
    stmt_b_year: str = "",
    question: str = "",
    **kwargs,
) -> str:
    """Backward-compatible wrapper used by the old pipeline."""
    return build_four_part_reel(
        promise={
            "text": stmt_a_text, "video_path": stmt_a_video,
            "timestamp": stmt_a_ts or 0, "date": stmt_a_year,
            "label": "THEN",
        },
        reality={
            "text": stmt_b_text, "video_path": stmt_b_video,
            "timestamp": stmt_b_ts or 0, "date": stmt_b_year,
            "label": "NOW",
        },
        evidence={
            "text": "", "video_path": None, "timestamp": 0,
            "date": "", "label": "CONTEXT",
        },
        person_name=person_name,
        closing_question=question or "Same person.\nYou decide.",
        output_dir=output_dir,
    )


def generate_reel_from_contradiction(contradiction, output_dir: str = str(MEDIA_DIR)) -> str:
    """Generate reel from Contradiction ORM object."""
    a = contradiction.original
    b = contradiction.contradict
    return build_reel(
        stmt_a_text=a.text, stmt_b_text=b.text,
        person_name=getattr(a, "entity", "the politician"),
        output_dir=output_dir,
        stmt_a_video=getattr(a, "video_path", None),
        stmt_a_ts=getattr(a, "video_timestamp", None),
        stmt_b_video=getattr(b, "video_path", None),
        stmt_b_ts=getattr(b, "video_timestamp", None),
        stmt_a_year=str(a.timestamp.year) if getattr(a, "timestamp", None) else "",
        stmt_b_year=str(b.timestamp.year) if getattr(b, "timestamp", None) else "",
    )


# ── SELF-TEST ─────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    G = "\033[92m"; R = "\033[91m"; E = "\033[0m"

    # Check Pillow
    try:
        from PIL import Image
        print(f"{G}✅ Pillow available{E}")
    except ImportError:
        print(f"{R}❌ Pillow missing — run: pip install Pillow{E}")
        sys.exit(1)

    print("\nBuilding 4-part reel (text-only test)...\n")
    try:
        path = build_four_part_reel(
            promise={
                "text":  "If I don't give you constant electricity for 4 years\ndon't vote for me in 2027",
                "date":  "February 2023",
                "label": "THE PROMISE",
            },
            reality={
                "text":  "You have no electricity at the airport\nI must depart in 10 minutes",
                "date":  "April 2, 2026 · Jos Airport",
                "label": "THE REALITY",
            },
            evidence={
                "text":  "12 grid collapses since the promise\n\nNurses use phone lights\nin Nigerian hospitals\n\nNational output: 0.00 MW",
                "date":  "2025 – 2026",
                "label": "THE IMPACT",
            },
            person_name="Bola Tinubu",
            closing_question=(
                "He promised 4 years of electricity.\n\n"
                "He fled Jos in 10 minutes\n"
                "— no light.\n\n"
                "You decide."
            ),
        )
        size = Path(path).stat().st_size // 1024
        print(f"{G}✅ Reel: {path} ({size} KB){E}")
        print(f"\nPublish now:\npython3 publish_now.py --video {path}")
    except Exception as e:
        print(f"{R}❌ {e}{E}")
        import traceback; traceback.print_exc()
