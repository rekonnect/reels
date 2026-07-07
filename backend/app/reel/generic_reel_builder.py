"""
generic_reel_builder.py — Build a contradiction reel for ANY public figure.

USAGE (from code):
    from backend.app.reel.generic_reel_builder import ReelRequest, build_contradiction_reel

    path = build_contradiction_reel(ReelRequest(
        person_name = "Nyesom Wike",
        promise_text = "I will never leave PDP as long as God keeps me alive",
        reality_text = "I have accepted the ministerial appointment from President Tinubu",
        evidence_text = "Rivers State PDP crisis Wike APC minister",
        date_promise  = "2022",
        date_reality  = "2023",
        date_evidence = "2023-2024",
    ))

USAGE (CLI):
    python3 make_reel.py  ← interactive prompts
    python3 make_reel.py --entity "Wike" --promise "..." --reality "..."
"""

from __future__ import annotations

import logging
import os
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# Paths
_ROOT         = Path(__file__).resolve().parent.parent.parent.parent
DOWNLOAD_DIR  = Path(os.getenv("MEDIA_DOWNLOAD_DIR", str(_ROOT / "backend/media/downloads")))
REEL_DIR      = Path(os.getenv("MEDIA_DIR",          str(_ROOT / "backend/media/reels")))
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
REEL_DIR.mkdir(parents=True, exist_ok=True)

# Colours
RED   = (255, 68,  68)
BLUE  = (68,  170, 255)
AMBER = (255, 170, 0)
GREY  = (160, 160, 160)

# Reporter-speech markers — if found, clip is NOT the person themselves
REPORTER_MARKERS = [
    "he said", "she said", "they said", "according to",
    "not my word", "he told", "the president said",
    "he promised", "she promised", "he claimed",
    "the minister said", "the governor said",
]


# ── Request dataclass ─────────────────────────────────────────────────────────

@dataclass
class ReelRequest:
    """
    Everything needed to build a contradiction reel for any person.
    Admin fills this in — system handles everything else.
    """
    person_name:    str              # "Nyesom Wike"

    # What they said (promise/claim)
    promise_text:   str              # exact quote or close paraphrase
    date_promise:   str = ""         # "2022" or "March 15, 2022"

    # What happened (contradiction)
    reality_text:   str = ""         # quote or description of contradictory action
    date_reality:   str = ""         # "2023"

    # Real-world evidence (impact)
    evidence_text:  str = ""         # description of evidence to search for
    date_evidence:  str = ""         # "2023-2024"

    # Labels (auto-set based on content, admin can override)
    label_promise:  str = "THE PROMISE"
    label_reality:  str = "THE REALITY"
    label_evidence: str = "THE IMPACT"

    # Closing statement (auto-generated if empty)
    closing:        str = ""

    # Optional: pre-found video paths (skip search if provided)
    promise_url:    str = ""         # YouTube URL or search term
    reality_url:    str = ""
    evidence_url:   str = ""

    def auto_closing(self) -> str:
        """Generate a closing statement if none provided."""
        if self.closing:
            return self.closing
        name  = self.person_name.split()[-1]  # last name
        then  = self.date_promise or "Before"
        now   = self.date_reality or "After"
        return (
            f"{then}:\n\"{self.promise_text[:60]}...\"\n\n"
            f"{now}:\n{self.reality_text[:60]}...\n\n"
            f"Same person.\nSame Nigeria.\n\nRemember this."
        )


# ── Video finder ──────────────────────────────────────────────────────────────

def _extract_upload_date(video_path: str) -> str:
    """
    Extract real upload date from yt-dlp info.json metadata.
    Returns formatted date string like "Feb 2023" or empty string.
    """
    import json
    from datetime import datetime

    video_p = Path(video_path)
    # yt-dlp saves info.json as: videoname.info.json
    candidates = [
        video_p.parent / (video_p.stem + ".info.json"),
        Path(str(video_path) + ".info.json"),
    ]
    for info_path in candidates:
        if info_path.exists():
            try:
                meta = json.loads(info_path.read_text())
                upload_date = meta.get("upload_date", "")  # YYYYMMDD
                if upload_date and len(upload_date) == 8:
                    dt = datetime.strptime(upload_date, "%Y%m%d")
                    return dt.strftime("%b %Y")  # e.g. "Feb 2023"
                # Try upload_date_str field
                date_str = meta.get("upload_date_str") or meta.get("timestamp")
                if date_str:
                    return str(date_str)[:7]  # YYYY-MM
            except Exception as e:
                logger.debug("Metadata parse error: %s", e)
    return ""


def _download(url: str, output: str) -> bool:
    """
    Download a YouTube video with metadata.
    Returns True on success.
    Handles rate limiting and search query format issues.
    """
    if Path(output).exists():
        size = Path(output).stat().st_size
        if size > 500_000:  # >500KB = real video (not a placeholder)
            logger.info("Already downloaded: %s (%.1f MB)",
                        Path(output).name, size / 1024 / 1024)
            return True

    # Clean up the URL — remove quotes that break yt-dlp search
    import re
    clean_url = re.sub(r'"', '', url)  # remove all double-quotes

    logger.info("Downloading: %s", clean_url[:100])
    try:
        r = subprocess.run(
            [
                "yt-dlp",
                "--format", "bestvideo[height<=720]+bestaudio/best[height<=720]/best",
                "--merge-output-format", "mp4",
                "--match-filter", "duration < 3600",
                "--write-info-json",    # saves upload_date metadata
                "--no-playlist",
                "--quiet",
                "--retries", "3",
                "--fragment-retries", "3",
                "-o", output,
                clean_url,
            ],
            capture_output=True, text=True, timeout=300,
        )

        if r.returncode == 0 and Path(output).exists():
            size_mb = Path(output).stat().st_size / 1024 / 1024
            logger.info("✅ Downloaded: %.1f MB → %s", size_mb, Path(output).name)
            return True

        # Log the actual error
        stderr = r.stderr.strip()
        if stderr:
            logger.error("Download failed (%s): %s",
                         Path(output).name, stderr[-300:])
        else:
            logger.error("Download failed silently for: %s", clean_url[:80])

    except subprocess.TimeoutExpired:
        logger.error("Download timeout for: %s", clean_url[:80])
    except FileNotFoundError:
        logger.error("yt-dlp not installed. Run: pip install yt-dlp")
    except Exception as e:
        logger.error("Download error: %s", e)

    return False


def _has_streams(path: str) -> tuple[bool, bool]:
    """Returns (has_audio, has_video)."""
    try:
        ra = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "a",
             "-show_entries", "stream=codec_type", "-of", "csv=p=0", path],
            capture_output=True, text=True)
        rv = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v",
             "-show_entries", "stream=width", "-of", "csv=p=0", path],
            capture_output=True, text=True)
        return "audio" in ra.stdout, bool(rv.stdout.strip())
    except Exception:
        return False, False


def _transcribe_and_find(
    video_path: str,
    expected_text: str,
    person_name: str,
    require_first_person: bool = True,
    whisper_model: str = "small",
) -> Optional[tuple[float, float, str, float]]:
    """
    Transcribe video and find segment matching expected_text.
    If require_first_person=True, rejects segments where a reporter
    is talking ABOUT the person (not the person themselves speaking).

    Returns (start, end, matched_text, score) or None.
    """
    try:
        import whisper
        from difflib import SequenceMatcher

        model  = whisper.load_model(whisper_model)
        # Initial prompt reduces gibberish on Nigerian English interviews
        prompt = (
            "Nigerian political interview. "
            f"Speaker is {person_name}. "
            "Topics: government, Nigeria, politics, corruption, election, APC, PDP."
        )
        result = model.transcribe(
            video_path,
            language="en",
            verbose=False,
            initial_prompt=prompt,
            temperature=0.0,
            condition_on_previous_text=True,
            no_speech_threshold=0.6,
        )
        segs    = result.get("segments", [])
        if not segs:
            return None

        exp_lower   = expected_text.lower()
        exp_words   = set(exp_lower.split())
        first_person = {"i", "i'll", "i've", "i'm", "me", "my", "we", "our", "we'll"}

        best = (0.0, None, None, None)  # score, start, end, text

        for window in range(1, 5):   # windows of 1-4 segments
            for i in range(len(segs) - window + 1):
                group = segs[i:i+window]
                text  = " ".join(s.get("text","") for s in group).lower().strip()
                words = set(text.split())

                # Keyword overlap
                overlap  = len(exp_words & words) / max(len(exp_words), 1)
                # Sequence similarity
                seq      = SequenceMatcher(None, exp_lower, text).ratio()
                # First-person bonus
                fp_bonus = 0.20 if (first_person & words) else 0.0

                score = seq * 0.4 + overlap * 0.5 + fp_bonus

                # Reject reporter speech (they're talking ABOUT the person)
                if require_first_person:
                    is_reporter = any(m in text for m in REPORTER_MARKERS)
                    if is_reporter:
                        score *= 0.3   # heavily penalise

                if score > best[0]:
                    best = (
                        score,
                        float(group[0]["start"]),
                        float(group[-1]["end"]),
                        text,
                    )

        score, start, end, text = best
        if score > 0.15 and start is not None:
            logger.info(
                "Found (score=%.2f): [%.1fs→%.1fs] %s...",
                score, start, end, (text or "")[:70]
            )
            return start, end, text, score

        logger.warning("No match found for: %s", expected_text[:60])
        return None

    except Exception as e:
        logger.error("Transcription error: %s", e)
        return None


# ── Clip preparer ─────────────────────────────────────────────────────────────

@dataclass
class PreparedClip:
    text:            str              # admin-provided description (for search)
    actual_text:     str              # ACTUAL words spoken in the clip (from Whisper)
    label:           str
    label_color:     tuple
    date:            str
    video_path:      Optional[str] = None
    timestamp:       float = 0.0
    timestamp_end:   float = 0.0
    validated:       bool  = False
    score:           float = 0.0
    fallback_text:   str   = ""


def _is_reporter_speech(text: str, person_name: str) -> bool:
    """
    Detect if a third-party reporter is talking ABOUT the person
    instead of the person themselves speaking.
    
    Returns True if this appears to be reporter speech (should reject).
    Returns False if this appears to be the person speaking directly.
    """
    lower = text.lower()
    last_name = person_name.split()[-1].lower()
    first_name = person_name.split()[0].lower() if person_name.split() else ""

    # Strong reporter indicators: refers to subject in third person
    third_person_markers = [
        f"{last_name} said", f"{last_name} says", f"{last_name} told",
        f"{first_name} said", f"{first_name} says",
        "he said", "she said", "they said", "according to",
        "the minister said", "the president said", "the governor said",
        "mr " + last_name, "dr " + last_name, "chief " + last_name,
        "he claims", "she claims", "he alleged", "she alleged",
        "in his words", "in her words", "quoting",
    ]

    # First-person indicators: person IS speaking
    first_person = {"i ", "i've", "i'll", "i'm", "my ", "we ", "our ", "me "}

    has_third_person = any(m in lower for m in third_person_markers)
    has_first_person = any(lower.find(fp) >= 0 for fp in first_person)

    # If strongly third-person AND weakly first-person = reporter
    if has_third_person and not has_first_person:
        return True

    # If person's name appears as subject (not speaker)
    if (last_name in lower and 
        any(m in lower for m in [f"{last_name} is", f"{last_name} has", 
                                   f"{last_name} was", f"{last_name} did"])):
        if not has_first_person:
            return True

    return False


def _prepare_one_clip(
    role:         str,            # "promise" | "reality" | "evidence"
    text:         str,            # what the person said
    label:        str,
    label_color:  tuple,
    date:         str,
    url:          str,            # YouTube URL or search query
    person_name:  str,
    require_fp:   bool = True,    # require first-person speech
    whisper_model: str = "small",
) -> PreparedClip:
    """Download video for one clip, find timestamp, return PreparedClip."""

    clip = PreparedClip(
        text=text, actual_text=text,   # actual_text updated after transcription
        label=label, label_color=label_color,
        date=date, fallback_text=text,
    )

    if not url and not text:
        return clip

    # Build targeted search query — NO quotes, plain keywords only
    if not url:
        # Extract key words from the quote (first 6 words, no punctuation)
        import re
        clean = re.sub(r'[^\w\s]', ' ', text)
        key_words = ' '.join(clean.split()[:6])
        url = f"ytsearch1:{person_name} {key_words}"
    elif not url.startswith("http") and not url.startswith("ytsearch"):
        url = f"ytsearch1:{person_name} {url}"

    # Download — use different filenames per role to avoid reuse
    safe_name = person_name.lower().replace(" ", "_")
    out_path  = str(DOWNLOAD_DIR / f"clip_{safe_name}_{role}.mp4")

    # If same file would be downloaded for multiple roles, suffix with hash
    existing_for_other_roles = [
        str(DOWNLOAD_DIR / f"clip_{safe_name}_promise.mp4"),
        str(DOWNLOAD_DIR / f"clip_{safe_name}_reality.mp4"),
        str(DOWNLOAD_DIR / f"clip_{safe_name}_evidence.mp4"),
    ]
    # Check if URL would produce the same video as another role
    # (detected by file size similarity after download)

    if not _download(url, out_path):
        logger.warning("Could not download clip for %s — trying verified sources", role)
        # Try verified news channels specifically
        try:
            from backend.app.research.verified_sources import download_verified_clip
        except ImportError:
            from app.research.verified_sources import download_verified_clip

        success, trust, reason = download_verified_clip(
            person_name=person_name,
            quote_text=text,
            output_path=out_path,
            year_hint=date,
        )
        if not success:
            logger.warning("All download attempts failed for %s", role)
            return clip
        logger.info("Verified source download: %s (trust=%.2f)", reason, trust)

    has_audio, has_video = _has_streams(out_path)
    if not has_video:
        logger.warning("No video stream in %s clip", role)
        return clip

    clip.video_path = out_path

    # Extract real upload date from YouTube metadata
    # yt-dlp saves VIDEONAME.info.json alongside the video
    real_date = _extract_upload_date(out_path)
    if real_date:
        logger.info("Real upload date from metadata: %s", real_date)
        clip.date = real_date   # always use real date, overrides admin input

    # Find timestamp
    result = _transcribe_and_find(
        out_path, text, person_name,
        require_first_person=require_fp,
        whisper_model=whisper_model,
    )

    if result:
        start, end, matched_text, score = result
        duration = end - start

        # Ensure clip captures complete thought (min 4s, max 15s)
        if duration < 4.0:
            end = start + 7.0
        elif duration > 15.0:
            end = start + 12.0

        clip.timestamp      = max(0.0, start - 0.5)   # 0.5s pre-roll
        clip.timestamp_end  = end + 0.5                # 0.5s post-roll
        clip.validated      = True
        clip.score          = score
        # KEY FIX: use actual spoken words as subtitle, NOT admin-typed text
        # This ensures what you SEE matches what you HEAR
        # Validate: is the TARGET PERSON speaking, or a reporter ABOUT them?
        is_third_party = _is_reporter_speech(matched_text or "", person_name)
        if is_third_party and score < 0.70:
            logger.warning(
                "⚠️  Clip rejected: third-party reporter speaking about %s (not %s themselves). "
                "Text: %s", person_name, person_name, (matched_text or "")[:80]
            )
            # Mark as not validated — will use text card instead
            clip.validated = False
        clip.actual_text    = matched_text.strip().capitalize() if matched_text else text
        logger.info(
            "✅ %s clip validated: [%.1fs → %.1fs] score=%.2f",
            role.upper(), clip.timestamp, clip.timestamp_end, score
        )
    else:
        # Use first 8 seconds as fallback
        clip.timestamp     = 0.0
        clip.timestamp_end = 8.0
        clip.validated     = False
        logger.warning("⚠️  %s: using fallback timestamps (0-8s)", role)

    return clip


# ── Main builder ──────────────────────────────────────────────────────────────

def build_contradiction_reel(
    req: ReelRequest,
    whisper_model: str = "small",
    output_dir: str = str(REEL_DIR),
) -> str:
    """
    Build a contradiction reel for any public figure.

    Args:
        req:           ReelRequest with all story details
        whisper_model: "tiny" (fast) | "small" (balanced) | "medium" (accurate)
        output_dir:    Where to save the reel

    Returns:
        Path to the generated .mp4 file.
    """
    logger.info("Building reel for: %s", req.person_name)

    # Prepare all 3 clips
    print(f"\n{'─'*55}")
    print(f"  Building reel: {req.person_name}")
    print(f"{'─'*55}")

    print(f"\n[1/3] Finding PROMISE clip...")
    promise = _prepare_one_clip(
        role        = "promise",
        text        = req.promise_text,
        label       = req.label_promise,
        label_color = RED,
        date        = req.date_promise,
        url         = req.promise_url,
        person_name = req.person_name,
        require_fp  = True,
        whisper_model = whisper_model,
    )

    print(f"\n[2/3] Finding REALITY clip...")
    reality = _prepare_one_clip(
        role        = "reality",
        text        = req.reality_text,
        label       = req.label_reality,
        label_color = BLUE,
        date        = req.date_reality,
        url         = req.reality_url,
        person_name = req.person_name,
        require_fp  = True,
        whisper_model = whisper_model,
    )

    print(f"\n[3/3] Finding EVIDENCE clip...")
    evidence = _prepare_one_clip(
        role        = "evidence",
        text        = req.evidence_text,
        label       = req.label_evidence,
        label_color = AMBER,
        date        = req.date_evidence,
        url         = req.evidence_url,
        person_name = req.person_name,
        require_fp  = False,   # evidence can be news reporter
        whisper_model = whisper_model,
    )

    # Build the reel
    print(f"\n[Building reel]")
    try:
        from backend.app.reel.four_part_builder import build_four_part_reel
    except ImportError:
        sys_path_fix()
        from backend.app.reel.four_part_builder import build_four_part_reel

    path = build_four_part_reel(
        promise={
            # subtitle = actual spoken words (matches what viewer hears)
            "text":          promise.actual_text if promise.validated else req.promise_text,
            "video_path":    promise.video_path if promise.validated else None,
            "timestamp":     promise.timestamp,
            "timestamp_end": promise.timestamp_end,
            "date":          promise.date or req.date_promise,
            "label":         req.label_promise,
        },
        reality={
            "text":          reality.actual_text if reality.validated else req.reality_text,
            "video_path":    reality.video_path if reality.validated else None,
            "timestamp":     reality.timestamp,
            "timestamp_end": reality.timestamp_end,
            "date":          reality.date or req.date_reality,
            "label":         req.label_reality,
        },
        evidence={
            "text":          evidence.actual_text if evidence.validated else req.evidence_text,
            "video_path":    evidence.video_path if evidence.validated else None,
            "timestamp":     evidence.timestamp,
            "timestamp_end": evidence.timestamp_end,
            "date":          evidence.date or req.date_evidence,
            "label":         req.label_evidence,
        },
        person_name   = req.person_name,
        # Closing card — explicit attribution so viewer knows WHO said what
        closing_question = req.closing or (
            f"{req.person_name.upper()}\n\n"
            f"THEN ({req.date_promise or 'Before'}):\n"
            f"\"{req.promise_text[:120]}\"\n\n"
            f"NOW ({req.date_reality or 'After'}):\n"
            f"\"{req.reality_text[:120]}\"\n\n"
            f"Same person.\nSame Nigeria."
        ),
        output_dir    = output_dir,
    )

    # Summary
    print(f"\n{'='*55}")
    print(f"  REEL COMPLETE — {req.person_name}")
    print(f"{'='*55}")
    clips = [
        (req.label_promise,  promise),
        (req.label_reality,  reality),
        (req.label_evidence, evidence),
    ]
    for label, clip in clips:
        status = "✅ REAL CLIP" if clip.validated else "⚠️  TEXT CARD"
        score  = f" (score={clip.score:.2f})" if clip.validated else ""
        print(f"  {label:15s}: {status}{score}")
    size_kb = Path(path).stat().st_size // 1024
    print(f"\n  Output: {path} ({size_kb} KB)")
    print(f"{'='*55}")

    return path


def sys_path_fix():
    import sys
    sys.path.insert(0, str(_ROOT))
