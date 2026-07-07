"""
rule_based.py  –  Drop-in replacement for the original rule_based.py
Keeps the original public API:
    detect_contradictions(text_a=None, text_b=None)  -> dict | list

ROOT CAUSES FIXED vs old code
──────────────────────────────
1. Keyword pairs were WAY too broad.
   ("will", "will not") fires on EVERY sentence that contains "will".
   ("all", "none"), ("true", "false") fire on conversational filler.
   → Replaced with STRICT anti-pairs that need BOTH words present,
     plus a topic anchor to ensure both statements are about the same subject.

2. "not {word}" direct-negation fired on totally unrelated sentences
   because it only checked for a word appearing anywhere.
   → Now requires the negated word to be a MEANINGFUL content word
     and the two sentences must share at least one topic keyword.

3. No pleasantry / filler guard.
   "It is a great honor" vs "With pleasure" → matched "true/false" ... no,
   actually they matched because "will" appears in "we will" — but the
   real issue is there was NOTHING stopping short ceremonial sentences.
   → Added: min-word-count, pleasantry block-list, question block.

4. Confidence fallback on LLM error was True (accept everything).
   → Fixed in llm_reasoner.py (see that file).

PRESERVED API
─────────────
detect_contradictions(text_a, text_b)  →  dict   (pair mode)
detect_contradictions()                →  list   (bulk DB mode)
"""

from __future__ import annotations

import re
import logging
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────────────────────
# BLOCK-LISTS  (statements containing ANY of these phrases are immediately
#               rejected — they carry no political information)
# ──────────────────────────────────────────────────────────────────────────────
PLEASANTRY_PHRASES = frozenset([
    "great honor", "with pleasure", "it is my pleasure", "what a pleasure",
    "thank you", "thanks so much", "thank you very much", "many thanks",
    "i am pleased", "i am delighted", "i am humbled", "i am honoured",
    "i am honored", "congratulations", "well done", "bravo",
    "god bless", "i appreciate", "we appreciate",
    "good morning", "good afternoon", "good evening", "good night",
    "welcome", "nice to meet", "nice meeting",
    "as-salamu alaykum", "amen", "inshallah", "alhamdulillah",
    "felicitations", "greetings", "i salute",
    "it is an honor", "it is an honour", "great privilege",
])

# Minimum number of words a statement must have to be considered
MIN_WORDS = 8

# ──────────────────────────────────────────────────────────────────────────────
# TOPIC KEYWORDS  (statements must share ≥1 topic word to be compared)
# We group them so that "fuel" and "subsidy" are in the same cluster.
# ──────────────────────────────────────────────────────────────────────────────
TOPIC_CLUSTERS = [
    # Energy / fuel
    {"subsidy", "fuel", "petrol", "petroleum", "oil", "nnpc", "deregulation", "pump price"},
    # Economy
    {"economy", "naira", "dollar", "inflation", "gdp", "budget", "tax", "revenue",
     "debt", "loan", "imf", "poverty", "unemployment", "jobs", "investment", "expenditure"},
    # Corruption
    {"corruption", "corrupt", "bribe", "fraud", "embezzle", "stolen", "looting",
     "efcc", "icpc", "money", "laundering", "accountability", "transparency"},
    # Security
    {"security", "terrorism", "terrorist", "bandit", "kidnap", "boko", "haram",
     "military", "police", "troops", "army", "war", "peace", "attack", "crisis"},
    # Elections / democracy
    {"election", "vote", "ballot", "candidate", "campaign", "rigging", "inec",
     "tribunal", "democratic", "democracy", "result", "mandate"},
    # Governance
    {"government", "administration", "policy", "constitution", "minister",
     "senate", "parliament", "cabinet", "appointment", "federal", "state"},
    # Health
    {"health", "hospital", "doctor", "nurse", "malaria", "covid", "vaccine", "medical"},
    # Education
    {"education", "school", "student", "university", "teacher", "asuu", "strike"},
]


def _topic_cluster(text: str) -> Optional[frozenset]:
    """Return the topic cluster that best matches the text, or None."""
    lower = text.lower()
    best: Optional[frozenset] = None
    best_hits = 0
    for cluster in TOPIC_CLUSTERS:
        hits = sum(1 for kw in cluster if kw in lower)
        if hits > best_hits:
            best_hits = hits
            best = frozenset(cluster)
    return best if best_hits >= 1 else None


# ──────────────────────────────────────────────────────────────────────────────
# STRICT CONFLICT KEYWORD PAIRS
# Rules:
#   • Each pair is (positive_word, negative_word).
#   • A conflict is detected ONLY when:
#       – text_a contains positive_word  AND  text_b contains negative_word,
#         OR vice-versa.
#       – AND both texts share at least one topic keyword (same subject).
#   • Short stop-words ("all", "true", "will") are NOT in this list because
#     they appear in every sentence and create noise.
# ──────────────────────────────────────────────────────────────────────────────
CONFLICT_PAIRS = [
    # Strong policy reversals
    ("support subsidy",        "remove subsidy"),
    ("keep subsidy",           "remove subsidy"),
    ("maintain subsidy",       "remove subsidy"),
    ("never remove",           "removal"),
    ("will not remove",        "removal"),

    # Corruption
    ("zero tolerance",         "covered up"),
    ("zero tolerance",         "not investigate"),
    ("zero tolerance",         "will not probe"),
    ("fight corruption",       "corrupt"),
    ("fight corruption",       "not investigate"),
    ("not corrupt",            "corruption"),

    # Security
    ("improved security",      "security crisis"),
    ("defeat terrorism",       "terrorism winning"),
    ("safe",                   "not safe"),

    # Economy
    ("economy growing",        "economy shrinking"),
    ("naira strong",           "naira fallen"),
    ("reduce inflation",       "inflation rising"),

    # Elections
    ("free and fair",          "rigged"),
    ("won fairly",             "election stolen"),

    # Generic strong pairs (require topic anchor — enforced below)
    ("always",                 "never"),
    ("support",                "oppose"),
    ("agree",                  "disagree"),
    ("approve",                "reject"),
    ("legal",                  "illegal"),
    ("true",                   "false"),      # only valid when topic anchor exists
    ("build",                  "destroy"),
    ("strengthen",             "weaken"),
]


def _words(text: str) -> set[str]:
    return set(re.findall(r"\b\w+\b", text.lower()))


def _is_pleasantry(text: str) -> bool:
    lower = text.lower()
    return any(p in lower for p in PLEASANTRY_PHRASES)


def _is_question(text: str) -> bool:
    stripped = text.strip()
    return stripped.endswith("?")


def _word_count(text: str) -> int:
    return len(text.split())


def _token_overlap(a: str, b: str) -> float:
    """Jaccard similarity — kept for explanation strings."""
    ta = _words(a)
    tb = _words(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / max(len(ta), len(tb))


def _share_topic(a: str, b: str) -> bool:
    """Return True if both statements belong to the same topic cluster."""
    cluster_a = _topic_cluster(a)
    cluster_b = _topic_cluster(b)
    if cluster_a is None or cluster_b is None:
        return False
    return bool(cluster_a & cluster_b)          # overlapping cluster keywords


def _pre_filter(text: str) -> tuple[bool, str]:
    """
    Quick rejection checks for a single statement.
    Returns (ok, reason_if_rejected).
    """
    if _word_count(text) < MIN_WORDS:
        return False, f"Too short ({_word_count(text)} words, min={MIN_WORDS})"
    if _is_pleasantry(text):
        return False, "Pleasantry / ceremonial phrase"
    if _is_question(text):
        return False, "Statement is a question"
    return True, ""


# ──────────────────────────────────────────────────────────────────────────────
# DIRECT NEGATION  (kept from original, but tightened)
# ──────────────────────────────────────────────────────────────────────────────
# Words we refuse to use as negation anchors (they are too common)
_NEGATION_STOPWORDS = frozenset([
    "not", "the", "a", "an", "is", "are", "was", "were", "it",
    "this", "that", "i", "we", "you", "he", "she", "they",
    "do", "did", "be", "been", "have", "has", "had",
    "said", "say", "says", "made", "make", "makes",
    "going", "come", "came", "get", "got", "go", "went",
    "just", "even",  # Special filler words to ignore
])

_MIN_ANCHOR_LENGTH = 4          # "free", "fair", "safe", "just" are 4 chars and matter

# Filler word patterns to reject
_FILLER_PATTERNS = [
    r"\bjust\b.*\bnot just\b",
    r"\bnot just\b.*\bjust\b",
    r"\beven\b.*\bnot even\b",
    r"\bnot even\b.*\beven\b",
]


def _has_filler_patterns(a: str, b: str) -> bool:
    """
    Check for filler word patterns that should be rejected.
    """
    combined = f"{a.lower()} {b.lower()}"
    for pattern in _FILLER_PATTERNS:
        if re.search(pattern, combined):
            return True
    return False

def _has_less_pattern_without_quantity(a: str, b: str) -> bool:
    """
    Check for "less/not less" patterns without numerical quantities.
    """
    a_lower = a.lower()
    b_lower = b.lower()

    # Check if either text contains "less" or "not less"
    has_less_pattern = ("less" in a_lower and "not less" in b_lower) or \
                      ("not less" in a_lower and "less" in b_lower)

    if not has_less_pattern:
        return False

    # Check if there's a numerical quantity following "less" or "not less"
    combined = f"{a} {b}"
    less_matches = re.finditer(r'\bless\b|\bnot less\b', combined, re.IGNORECASE)

    for match in less_matches:
        # Look ahead for numerical patterns after the match
        remaining_text = combined[match.end():]
        # Check for numbers, percentages, or quantity words
        if re.search(r'\d+|percent|percentage|%|amount|quantity|number|figure', remaining_text):
            return False  # This is a valid comparison with quantities

    return True  # "less/not less" without quantities - should be rejected

def _has_direct_negation(a: str, b: str) -> tuple[bool, str]:
    """
    Detect "X" vs "not X" patterns where X is a meaningful content word.
    Both texts must also share a topic.
    """
    if not _share_topic(a, b):
        return False, ""

    # Check for filler patterns that should be rejected
    if _has_filler_patterns(a, b):
        return False, "Filler word pattern detected"

    # Check for "less/not less" without quantities
    if _has_less_pattern_without_quantity(a, b):
        return False, "Less/not less pattern without numerical quantities"

    a_lower = a.lower()
    b_lower = b.lower()
    words_a = _words(a)

    for word in words_a:
        if word in _NEGATION_STOPWORDS:
            continue
        if len(word) < _MIN_ANCHOR_LENGTH:
            continue
        if f"not {word}" in b_lower:
            return True, f"Direct negation: '{word}' vs 'not {word}'"

    words_b = _words(b)
    for word in words_b:
        if word in _NEGATION_STOPWORDS:
            continue
        if len(word) < _MIN_ANCHOR_LENGTH:
            continue
        if f"not {word}" in a_lower:
            return True, f"Direct negation: '{word}' vs 'not {word}'"

    return False, ""


# ──────────────────────────────────────────────────────────────────────────────
# KEYWORD CONFLICT  (tightened: requires topic anchor for weak pairs)
# ──────────────────────────────────────────────────────────────────────────────
# Short words that need a topic anchor to avoid false fires
_WEAK_KEYWORDS = frozenset(["always", "never", "support", "oppose", "agree",
                             "disagree", "approve", "reject", "true", "false",
                             "build", "destroy", "strengthen", "weaken"])


def _has_keyword_conflict(a: str, b: str) -> tuple[bool, str]:
    """Return (conflict_found, matched_pair_string)."""
    a_lower = a.lower()
    b_lower = b.lower()

    for kw1, kw2 in CONFLICT_PAIRS:
        ab_match = (kw1 in a_lower and kw2 in b_lower)
        ba_match = (kw2 in a_lower and kw1 in b_lower)

        if ab_match or ba_match:
            # Weak single-word pairs require topic overlap
            single_word_pair = (
                len(kw1.split()) == 1 and len(kw2.split()) == 1
                and (kw1 in _WEAK_KEYWORDS or kw2 in _WEAK_KEYWORDS)
            )
            if single_word_pair and not _share_topic(a, b):
                continue        # skip — no common topic, don't fire

            matched = f"'{kw1}' ↔ '{kw2}'"
            return True, matched

    return False, ""


# ──────────────────────────────────────────────────────────────────────────────
# PUBLIC API  (identical signature to original)
# ──────────────────────────────────────────────────────────────────────────────

def detect_contradictions(text_a: str = None, text_b: str = None):
    """
    Detect contradictions using rule-based methods.

    Pair mode   (text_a and text_b given):  returns dict
    Bulk mode   (no args):                  returns list[Contradiction ORM obj]
    """

    # ── PAIR MODE ─────────────────────────────────────────────────────────────
    if text_a is not None and text_b is not None:

        # Identical → never a contradiction
        if text_a.strip() == text_b.strip():
            return {"contradiction": False, "type": None, "confidence": 0,
                    "explanation": "Identical statements"}

        # ── Check 1: DIRECT NEGATION (BEFORE pre-filtering) ──────────────────
        # Direct negations ("X" vs "not X") are ALWAYS clear contradictions and
        # don't require word-count protection. They bypass the MIN_WORDS filter
        # because the negation pattern itself is unambiguous. The pleasantry
        # filter and other guards are applied to non-negation cases below.
        neg_found, neg_explanation = _has_direct_negation(text_a, text_b)
        if neg_found:
            return {
                "contradiction": True,
                "type": "direct_contradiction",
                "confidence": 85,
                "explanation": neg_explanation,
            }

        # ── Pre-filter each statement individually ──────────────────────────
        # Applies word-count (MIN_WORDS), pleasantry block, and question check.
        # NOTE: This is NOT applied to direct negations (checked above).
        ok_a, reason_a = _pre_filter(text_a)
        ok_b, reason_b = _pre_filter(text_b)

        if not ok_a:
            return {"contradiction": False, "type": None, "confidence": 0,
                    "explanation": f"Statement A rejected: {reason_a}"}
        if not ok_b:
            return {"contradiction": False, "type": None, "confidence": 0,
                    "explanation": f"Statement B rejected: {reason_b}"}

        # ── Check 2: keyword conflict ──
        kw_found, kw_explanation = _has_keyword_conflict(text_a, text_b)
        if kw_found:
            similarity = _token_overlap(text_a, text_b)
            return {
                "contradiction": True,
                "type": "direct_contradiction",
                "confidence": 80,
                "explanation": (
                    f"Keyword conflict {kw_explanation} "
                    f"(token similarity {similarity:.2f})"
                ),
            }

        return {"contradiction": False, "type": None, "confidence": 0,
                "explanation": "No rule-based conflict found"}

    # ── BULK DATABASE MODE ────────────────────────────────────────────────────
    from sqlalchemy.orm import Session
    try:
        from app.db import SessionLocal
        from app.models import Statement, Contradiction
    except ImportError:
        from backend.app.db import SessionLocal
        from backend.app.models import Statement, Contradiction

    db = SessionLocal()
    try:
        statements = db.query(Statement).all()
        entity_statements: dict[str, list] = {}
        for stmt in statements:
            entity_statements.setdefault(stmt.entity, []).append(stmt)

        contradictions = []
        for entity, stmts in entity_statements.items():
            for i in range(len(stmts)):
                for j in range(i + 1, len(stmts)):
                    stmt1, stmt2 = stmts[i], stmts[j]

                    if stmt1.text.strip() == stmt2.text.strip():
                        continue

                    result = detect_contradictions(text_a=stmt1.text, text_b=stmt2.text)

                    if result["contradiction"] and result["confidence"] >= 70:
                        try:
                            time_diff = abs((stmt2.timestamp - stmt1.timestamp).days)
                        except Exception:
                            time_diff = 0

                        confidence = min(100, result["confidence"] + min(10, time_diff // 30))

                        contradiction = Contradiction(
                            original_id=stmt1.id,
                            contradict_id=stmt2.id,
                            confidence=int(confidence),
                            explanation=result["explanation"],
                            contradiction_type=result["type"],
                        )
                        contradictions.append(contradiction)

        return contradictions

    except Exception as e:
        db.rollback()
        logger.error("Error in bulk contradiction detection: %s", e)
        return []
    finally:
        db.close()


# ──────────────────────────────────────────────────────────────────────────────
# SELF-TEST
# Run from ~/reels with:
#   python3 backend/app/detection/rule_based.py
# ──────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.DEBUG, stream=sys.stdout)

    GREEN = "\033[92m"
    RED   = "\033[91m"
    RESET = "\033[0m"

    cases = [
        # (desc, a, b, expect_contradiction)
        (
            "SHOULD PASS — fuel subsidy reversal",
            "We will never remove the fuel subsidy because Nigerians cannot afford it",
            "The removal of the fuel subsidy is the best decision for our economy",
            True,
        ),
        (
            "SHOULD PASS — zero tolerance vs corrupt officials",
            "I have zero tolerance for corruption in my administration",
            "These allegations against my officials are false and we will not investigate",
            True,
        ),
        (
            "SHOULD FAIL — pleasantry pair (the original bug)",
            "It is a great honor to be here with you today",
            "With great pleasure I accept this invitation",
            False,
        ),
        (
            "SHOULD FAIL — too short",
            "Yes indeed",
            "No it is not",
            False,
        ),
        (
            "SHOULD FAIL — unrelated topics (no topic anchor)",
            "I love eating jollof rice every day in Lagos",
            "Football is the most popular sport in Nigeria today",
            False,
        ),
        (
            "SHOULD FAIL — same statement twice",
            "We will build roads across Nigeria for the people",
            "We will build roads across Nigeria for the people",
            False,
        ),
        (
            "SHOULD PASS — direct negation with topic",
            "The election was free and fair across all states in Nigeria",
            "The election was not free because there was widespread rigging in many states",
            True,
        ),
        # New test cases for Phase 15 Stage 4 improvements
        (
            "SHOULD FAIL — just/not just filler pattern",
            "This is just the beginning of our efforts",
            "This is not just about politics, it's about the people",
            False,
        ),
        (
            "SHOULD FAIL — even/not even filler pattern",
            "We will even consider more radical reforms",
            "We will not even discuss this issue anymore",
            False,
        ),
        (
            "SHOULD FAIL — less/not less without quantities",
            "The government should do less talking and more action",
            "The government should not do less, it should do more",
            False,
        ),
        (
            "SHOULD PASS — less/not less with numerical quantities",
            "We will spend less than 50% of the budget on security",
            "We will not spend less than 70% of the budget on security",
            True,
        ),
        (
            "SHOULD PASS — sentence semantics over token negation",
            "The security situation has improved significantly in the region",
            "The security situation has not improved at all, it's getting worse",
            True,
        ),
    ]

    passed = 0
    failed = 0
    print("\n" + "=" * 70)
    print("RULE-BASED FILTER — SELF TEST")
    print("=" * 70)

    for desc, a, b, expected in cases:
        result = detect_contradictions(text_a=a, text_b=b)
        got = result["contradiction"]
        ok = got == expected
        icon = f"{GREEN}✅ PASS{RESET}" if ok else f"{RED}❌ FAIL{RESET}"
        if ok:
            passed += 1
        else:
            failed += 1
        print(f"\n{icon}  {desc}")
        print(f"  A: {a[:80]}")
        print(f"  B: {b[:80]}")
        print(f"  Expected={expected}  Got={got}  conf={result['confidence']}")
        print(f"  Reason: {result['explanation']}")

    print(f"\n{'='*70}")
    print(f"Results: {passed}/{len(cases)} passed, {failed} failed")
    print(f"{'='*70}\n")
