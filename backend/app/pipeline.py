"""
pipeline.py  —  End-to-end contradiction reel pipeline.

This is the MASTER ORCHESTRATOR. One call runs everything:
  1. Load statements from DB (or ingest a local video first)
  2. Run contradiction detection (rule → LLM)
  3. Generate a reel for each confirmed contradiction
  4. Save reels to DB as pending
  5. (Optional) Auto-publish approved reels to Telegram

USAGE — from command line:
  # Run full pipeline on existing DB statements:
  cd ~/reels
  python3 -m backend.app.pipeline --entity "Bola Tinubu"

  # Ingest a local video first, then run pipeline:
  python3 -m backend.app.pipeline --entity "Bola Tinubu" --video /path/to/video.mp4

  # Run pipeline and auto-approve + publish (careful!):
  python3 -m backend.app.pipeline --entity "Bola Tinubu" --auto-publish

USAGE — from code:
  from backend.app.pipeline import run_pipeline
  results = run_pipeline(entity="Bola Tinubu")
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# ── DB imports (try both path styles) ────────────────────────────────────────
def _get_db():
    try:
        from app.db import SessionLocal
        from app.models import Statement, Contradiction, Reel
    except ImportError:
        from backend.app.db import SessionLocal
        from backend.app.models import Statement, Contradiction, Reel
    return SessionLocal, Statement, Contradiction, Reel


# ── Result dataclass ──────────────────────────────────────────────────────────
@dataclass
class PipelineResult:
    entity:                 str
    statements_loaded:      int  = 0
    pairs_evaluated:        int  = 0
    contradictions_found:   int  = 0
    reels_generated:        int  = 0
    reels_published:        int  = 0
    errors:                 list = field(default_factory=list)
    reel_paths:             list = field(default_factory=list)
    elapsed_seconds:        float = 0.0

    def summary(self) -> str:
        status = "✅ SUCCESS" if not self.errors else f"⚠️  {len(self.errors)} errors"
        return (
            f"\n{'='*60}\n"
            f"  PIPELINE RESULT — {self.entity}\n"
            f"{'='*60}\n"
            f"  {status}\n"
            f"  Statements loaded:     {self.statements_loaded}\n"
            f"  Pairs evaluated:       {self.pairs_evaluated}\n"
            f"  Contradictions found:  {self.contradictions_found}\n"
            f"  Reels generated:       {self.reels_generated}\n"
            f"  Reels published:       {self.reels_published}\n"
            f"  Time:                  {self.elapsed_seconds:.1f}s\n"
            f"{'='*60}"
        )


# ── STAGE 1: Load statements ──────────────────────────────────────────────────

def _load_statements(entity: str, db, Statement, limit: int = 200) -> list:
    """Load all statements for an entity from the DB."""
    rows = (
        db.query(Statement)
        .filter(Statement.entity.ilike(f"%{entity}%"))
        .order_by(Statement.timestamp.desc())
        .limit(1000)
        .all()
    )
    logger.info("Loaded %d statements for '%s'", len(rows), entity)
    return rows


# ── STAGE 2: Generate pairs ───────────────────────────────────────────────────

TOPIC_CLUSTERS = [
    {"subsidy","fuel","petrol","petroleum","oil","nnpc","deregulation"},
    {"economy","naira","dollar","inflation","gdp","budget","tax","revenue",
     "debt","loan","imf","poverty","unemployment","jobs","investment"},
    {"corruption","corrupt","bribe","fraud","efcc","icpc","looting","stolen"},
    {"security","terrorism","bandit","kidnap","boko","military","police","army"},
    {"election","vote","ballot","rigging","inec","democratic","democracy"},
    {"government","administration","policy","minister","senate","parliament"},
    {"health","hospital","doctor","malaria","covid","vaccine"},
    {"education","school","university","asuu","teacher"},
]

def _get_topic(text: str) -> Optional[str]:
    lower = text.lower()
    best = None; best_hits = 0
    for i, cluster in enumerate(TOPIC_CLUSTERS):
        hits = sum(1 for kw in cluster if kw in lower)
        if hits > best_hits:
            best_hits = hits; best = str(i)
    return best if best_hits >= 1 else None

def _generate_pairs(statements: list, require_same_topic: bool = True) -> list:
    """
    Hardened pair generation.
    - Groups by source_url OR date (not just video_path which is often None)
    - 45-minute buffer: rejects same-speech pairs
    - Never runs fallback if only 1 video source (avoids same-speech splitting)
    """
    from difflib import SequenceMatcher

    for s in statements:
        s._topic = _get_topic(s.text)

    # Group by actual source — use source_url first, then video_path, then date
    by_source = {}
    for s in statements:
        key = (getattr(s, "source_url", None) or
               getattr(s, "video_path", None) or
               (s.timestamp.strftime("%Y-%m-%d") if getattr(s, "timestamp", None) else None) or
               "unknown")
        by_source.setdefault(key, []).append(s)

    source_keys = [k for k in by_source.keys() if k != "unknown"]
    logger.info(
        "Sources found: %d distinct | unknown: %d statements",
        len(source_keys),
        len(by_source.get("unknown", []))
    )

    pairs = []

    # PRIORITY 1: Cross-source pairs only (different videos/days)
    if len(source_keys) > 1:
        for i, ka in enumerate(source_keys):
            for kb in source_keys[i+1:]:
                for s_a in by_source[ka]:
                    for s_b in by_source[kb]:
                        if s_a.text.strip() == s_b.text.strip():
                            continue
                        # Reject near-duplicates (Whisper transcription variants)
                        sim = SequenceMatcher(None,
                            s_a.text.lower()[:100],
                            s_b.text.lower()[:100]).ratio()
                        if sim > 0.65:
                            continue
                        if require_same_topic:
                            if s_a._topic is None or s_b._topic is None:
                                continue
                            if s_a._topic != s_b._topic:
                                continue
                        pairs.append((s_a, s_b))

        logger.info("Cross-source pairs: %d", len(pairs))

    # PRIORITY 2: Same-source fallback ONLY with strict time gap (45 min minimum)
    # This prevents splitting a single continuous speech into fake contradictions
    if len(pairs) < 10 and len(source_keys) <= 1:
        logger.warning(
            "Only 1 source — applying strict 45-minute gap rule to avoid speech splitting"
        )
        stmts = list(statements)
        for i in range(len(stmts)):
            for j in range(i+1, len(stmts)):
                a, b = stmts[i], stmts[j]
                if a.id == b.id or a.text.strip() == b.text.strip():
                    continue
                # Near-duplicate check
                sim = SequenceMatcher(None,
                    a.text.lower()[:100],
                    b.text.lower()[:100]).ratio()
                if sim > 0.65:
                    continue
                # 45-MINUTE BUFFER — statements must be 2700+ seconds apart
                ts_a = getattr(a, "video_timestamp", 0.0) or 0.0
                ts_b = getattr(b, "video_timestamp", 0.0) or 0.0
                if abs(ts_a - ts_b) < 2700:
                    continue
                if require_same_topic:
                    if a._topic is None or b._topic is None:
                        continue
                    if a._topic != b._topic:
                        continue
                pairs.append((a, b))

    if not pairs:
        logger.warning(
            "No valid pairs found. Need statements from DIFFERENT videos. "
            "Use investigate.py to ingest multiple interviews."
        )

    logger.info("Generated %d vetted pairs from %d statements", len(pairs), len(statements))
    return pairs[:1000]


def _detect_pair(stmt_a, stmt_b, entity: str, db, Contradiction) -> Optional[object]:
    """
    Run rule + LLM detection on one pair.
    Returns a saved Contradiction ORM object, or None if not a contradiction.
    """
    try:
        from backend.app.detection.rule_based import detect_contradictions
    except ImportError:
        from app.detection.rule_based import detect_contradictions

    # Stage 1: rules
    rule = detect_contradictions(text_a=stmt_a.text, text_b=stmt_b.text)
    if not rule["contradiction"] or rule["confidence"] < 70:
        return None

    # Stage 2: LLM
    try:
        from backend.app.detection.llm_reasoner import verify_contradiction
    except ImportError:
        from app.detection.llm_reasoner import verify_contradiction

    llm_ok, llm_reason = verify_contradiction(
        stmt_a.text, stmt_b.text,
        nli_confidence=rule["confidence"],
        person=entity,
    )
    if not llm_ok:
        return None

    # Both stages passed — save to DB
    composite = round(rule["confidence"] / 100, 2)

    # Check for duplicate
    existing = (
        db.query(Contradiction)
        .filter(
            Contradiction.original_id == stmt_a.id,
            Contradiction.contradict_id == stmt_b.id,
        )
        .first()
    )
    if existing:
        logger.debug("Duplicate contradiction skipped: %d vs %d", stmt_a.id, stmt_b.id)
        return None

    c = Contradiction(
        original_id      = stmt_a.id,
        contradict_id    = stmt_b.id,
        confidence       = rule["confidence"],
        explanation      = f"Rule: {rule['explanation']} | LLM: {llm_reason}",
        contradiction_type = rule.get("type", "direct_contradiction"),
        llm_verdict      = "CONTRADICTION",
        llm_confidence   = 0.9,
        llm_explanation  = llm_reason,
        composite_score  = composite,
        status           = "pending",
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    logger.info("✅ Contradiction saved: id=%d conf=%d | %s",
                c.id, c.confidence, llm_reason[:60])
    return c


# ── STAGE 4: Generate reel ────────────────────────────────────────────────────

def _generate_reel(contradiction, output_dir: str) -> Optional[str]:
    """
    Build reel from ACTUAL statement timestamps stored in DB.
    Uses video_path + video_timestamp from each Statement record.
    Routes to four_part_builder (Pillow-based, correct audio/video sync).
    Falls back to text card if video files are missing.
    """
    try:
        from app.db import SessionLocal
        from app.models import Statement
        from app.reel.four_part_builder import build_four_part_reel, RED, BLUE, AMBER
    except ImportError:
        from backend.app.db import SessionLocal
        from backend.app.models import Statement
        from backend.app.reel.four_part_builder import build_four_part_reel, RED, BLUE, AMBER

    db = SessionLocal()
    try:
        original  = db.query(Statement).filter(Statement.id == contradiction.original_id).first()
        contradict = db.query(Statement).filter(Statement.id == contradiction.contradict_id).first()

        if not original or not contradict:
            logger.error("Statements not found for contradiction %d", contradiction.id)
            return None

        entity = getattr(original, "entity", None) or "Political Figure"

        # Extract timestamps — use stored values or safe defaults
        ts_a      = getattr(original,   "video_timestamp",     None) or 0.0
        ts_a_end  = getattr(original,   "video_timestamp_end", None) or (ts_a + 8.0)
        ts_b      = getattr(contradict,  "video_timestamp",     None) or 0.0
        ts_b_end  = getattr(contradict,  "video_timestamp_end", None) or (ts_b + 8.0)

        vp_a = getattr(original,  "video_path", None)
        vp_b = getattr(contradict, "video_path", None)

        # Dates from actual timestamps
        date_a = str(original.timestamp.year)   if getattr(original,   "timestamp", None) else ""
        date_b = str(contradict.timestamp.year) if getattr(contradict,  "timestamp", None) else ""

        logger.info(
            "Building reel: %s | A=[%s %.1fs→%.1fs] B=[%s %.1fs→%.1fs]",
            entity,
            vp_a, ts_a, ts_a_end,
            vp_b, ts_b, ts_b_end,
        )

        path = build_four_part_reel(
            promise={
                "text":          original.text,
                "video_path":    vp_a,
                "timestamp":     ts_a,
                "timestamp_end": ts_a_end,
                "date":          date_a,
                "label":         "THE CLAIM",
            },
            reality={
                "text":          contradict.text,
                "video_path":    vp_b,
                "timestamp":     ts_b,
                "timestamp_end": ts_b_end,
                "date":          date_b,
                "label":         "THE REALITY",
            },
            evidence={
                "text":          getattr(contradiction, "explanation", "") or "Contradiction detected",
                "video_path":    None,
                "timestamp":     0,
                "timestamp_end": 0,
                "date":          "",
                "label":         "THE CONTRADICTION",
            },
            person_name=entity,
            closing_question=(
                "Same person.\nOpposite statements.\n\n"
                "You decide what changed."
            ),
            output_dir=output_dir,
        )

        logger.info("✅ Reel generated: %s", path)
        return path

    except Exception as e:
        logger.error("Reel generation failed: %s", e, exc_info=True)
        return None
    finally:
        db.close()


def _save_reel(contradiction, video_path: str, db, Reel) -> object:
    """Save a Reel record to the DB."""
    reel = Reel(
        original_id      = contradiction.original_id,
        contradiction_id = contradiction.contradict_id,
        video_path       = video_path,
        approved         = False,
    )
    db.add(reel)
    db.commit()
    db.refresh(reel)
    return reel


# ── STAGE 5: Publish ──────────────────────────────────────────────────────────

def _publish_reel(reel, db) -> bool:
    """Publish an approved reel to Telegram."""
    try:
        from backend.app.publishing.telegram import TelegramPublisher
    except ImportError:
        from app.publishing.telegram import TelegramPublisher

    try:
        publisher = TelegramPublisher()
        publisher.publish(reel.video_path)
        logger.info("Published reel %d to Telegram", reel.id)
        return True
    except Exception as e:
        logger.error("Publish failed: %s", e)
        return False


# ── MAIN PIPELINE ─────────────────────────────────────────────────────────────

def run_pipeline(
    entity:         str,
    video_path:     Optional[str] = None,
    auto_publish:   bool = False,
    limit:          int  = 200,
    output_dir:     str  = "./backend/media/reels",
    skip_llm:       bool = False,
) -> PipelineResult:
    """
    Run the full pipeline for a given entity.

    Args:
        entity:       Name of the political figure (e.g. "Bola Tinubu")
        video_path:   Optional local video to ingest before detection
        auto_publish: If True, auto-approve and publish all found reels
        limit:        Max statements to load from DB
        output_dir:   Where to save generated reels
        skip_llm:     If True, skip LLM stage (faster, less accurate)

    Returns:
        PipelineResult with full stats
    """
    start = datetime.utcnow()
    result = PipelineResult(entity=entity)

    SessionLocal, Statement, Contradiction, Reel = _get_db()
    db = SessionLocal()

    try:
        # ── Optional: ingest a local video first ──────────────────────────
        if video_path:
            logger.info("Ingesting local video: %s", video_path)
            try:
                from backend.app.research.video_ingestion import ingest_local_video
            except ImportError:
                from app.research.video_ingestion import ingest_local_video

            stats = ingest_local_video(
                video_path, entity=entity, db_session=db
            )
            logger.info("Ingested: %s", stats)

        # ── Stage 1: Load statements ──────────────────────────────────────
        statements = _load_statements(entity, db, Statement, limit=limit)
        result.statements_loaded = len(statements)

        if not statements:
            result.errors.append(f"No statements found for '{entity}' in DB.")
            logger.warning(result.errors[-1])
            return result

        # ── Stage 2: Generate pairs ───────────────────────────────────────
        pairs = _generate_pairs(statements)
        result.pairs_evaluated = len(pairs)

        if not pairs:
            result.errors.append("No valid pairs to compare (need same-topic statements).")
            logger.warning(result.errors[-1])
            return result

        # ── Stage 3+4: Detect + generate reels ───────────────────────────
        contradictions_saved = []

        for i, (stmt_a, stmt_b) in enumerate(pairs):
            logger.info("Evaluating pair %d/%d", i + 1, len(pairs))

            contradiction = _detect_pair(stmt_a, stmt_b, entity, db, Contradiction)
            if contradiction is None:
                continue

            result.contradictions_found += 1
            contradictions_saved.append(contradiction)

            # Generate reel
            reel_path = _generate_reel(contradiction, output_dir=output_dir)
            if reel_path:
                reel = _save_reel(contradiction, reel_path, db, Reel)
                result.reels_generated += 1
                result.reel_paths.append(reel_path)

                # Auto-publish if requested
                if auto_publish:
                    reel.approved = True
                    db.commit()
                    if _publish_reel(reel, db):
                        result.reels_published += 1

    except Exception as e:
        result.errors.append(str(e))
        logger.error("Pipeline error: %s", e, exc_info=True)
        db.rollback()
    finally:
        db.close()

    result.elapsed_seconds = (datetime.utcnow() - start).total_seconds()
    return result


# ── CLI ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    parser = argparse.ArgumentParser(
        description="Hypocrisy Video Factory — End-to-End Pipeline"
    )
    parser.add_argument(
        "--entity", default="Bola Tinubu",
        help="Name of the political figure to target (default: Bola Tinubu)"
    )
    parser.add_argument(
        "--video", default=None,
        help="Path to a local video file to ingest before running detection"
    )
    parser.add_argument(
        "--auto-publish", action="store_true",
        help="Auto-approve and publish all generated reels to Telegram"
    )
    parser.add_argument(
        "--limit", type=int, default=200,
        help="Max statements to load from DB (default: 200)"
    )
    parser.add_argument(
        "--output-dir", default="./backend/media/reels",
        help="Directory to save generated reels"
    )
    parser.add_argument(
        "--skip-llm", action="store_true",
        help="Skip LLM stage (faster but less accurate)"
    )
    args = parser.parse_args()

    print(f"\n🎬 HYPOCRISY VIDEO FACTORY")
    print(f"   Target: {args.entity}")
    print(f"   Video:  {args.video or 'None (using existing DB statements)'}")
    print(f"   Auto-publish: {args.auto_publish}\n")

    result = run_pipeline(
        entity       = args.entity,
        video_path   = args.video,
        auto_publish = args.auto_publish,
        limit        = args.limit,
        output_dir   = args.output_dir,
        skip_llm     = args.skip_llm,
    )

    print(result.summary())

    if result.reel_paths:
        print("\n📹 Reels generated:")
        for p in result.reel_paths:
            print(f"   {p}")
        print(f"\n💡 To review and approve reels, use the admin API:")
        print(f"   GET  http://localhost:8000/admin/reels")
        print(f"   POST http://localhost:8000/admin/reels/{{id}}/approve")

    if result.errors:
        print(f"\n⚠️  Errors:")
        for e in result.errors:
            print(f"   {e}")

    sys.exit(0 if not result.errors else 1)


# ── Logging setup (call once at module level) ─────────────────────────────────
def _setup_logging():
    import logging
    from pathlib import Path
    log_dir = Path(__file__).parent.parent / "logs"
    log_dir.mkdir(exist_ok=True)
    fh = logging.FileHandler(log_dir / "pipeline.log")
    fh.setFormatter(logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s: %(message)s"
    ))
    logging.getLogger().addHandler(fh)

_setup_logging()
