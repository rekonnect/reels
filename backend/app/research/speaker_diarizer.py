"""
speaker_diarizer.py - Identify WHO is speaking each sentence.
Prevents attributing anchor/reporter speech to the target person.
"""
import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)

FIRST_PERSON = {"i","i'm","i've","i'll","i'd","my","me","we","our","we've","we'll"}
REPORTER_SIGNALS = {"joining us now","welcome to","good morning","good evening",
                    "we have with us","our guest","let me ask you","what do you think",
                    "our correspondent","your reaction","tell us","back to you"}
THIRD_PERSON_SIGNALS = {"he said","she said","they said","according to","he is their",
                        "that he","that she","he told","she told","he claimed",
                        "the minister said","the president said","the governor said"}

@dataclass
class SpeakerSegment:
    speaker_id:  str
    text:        str
    start:       float
    end:         float
    confidence:  float = 0.0
    is_target:   bool  = False
    first_person:bool  = False

def _has_first_person(text):
    return bool(FIRST_PERSON & set(text.lower().split()))

def _is_reporter(text):
    lower = text.lower()
    return any(s in lower for s in REPORTER_SIGNALS)

def _is_about_target(text, target_name):
    lower = text.lower()
    if any(s in lower for s in THIRD_PERSON_SIGNALS):
        return True
    # Handle hyphenated names: "Fani-Kayode" -> ["Fani", "Kayode"]
    name_parts = []
    for part in target_name.replace('-', ' ').split():
        if len(part) > 2:
            name_parts.append(part.lower())
    for part in name_parts:
        if f"that {part}" in lower or f"{part} said" in lower or f"{part} told" in lower:
            return True
    return False

def get_target_segments(audio_path, whisper_segments, target_name, min_words=4, use_full=False):
    """Return only segments where the TARGET PERSON is speaking."""
    results = []
    for seg in whisper_segments:
        text  = seg.get("text", "").strip()
        start = float(seg.get("start", 0))
        end   = float(seg.get("end", start + 1))
        if not text or len(text.split()) < min_words:
            continue
        has_fp   = _has_first_person(text)
        is_rep   = _is_reporter(text)
        is_about = _is_about_target(text, target_name)
        if is_rep:
            sid, conf, tgt = "REPORTER", 0.80, False
        elif is_about:
            sid, conf, tgt = "OTHER_ABOUT_TARGET", 0.70, False
        elif has_fp and not is_about:
            sid, conf, tgt = "TARGET", 0.65, True
        else:
            sid, conf, tgt = "UNKNOWN", 0.30, False
        results.append(SpeakerSegment(
            speaker_id=sid, text=text, start=start, end=end,
            confidence=conf, is_target=tgt, first_person=has_fp))

    target = [s for s in results if s.is_target and s.confidence >= 0.30]
    logger.info("Speaker filter '%s': %d/%d sentences kept", target_name, len(target), len(results))
    return target
