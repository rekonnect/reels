import logging
from datetime import datetime
from difflib import SequenceMatcher
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

try:
    from app.db import SessionLocal
    from app.models import Investigation
except ImportError:
    from backend.app.db import SessionLocal
    from backend.app.models import Investigation

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/investigations", tags=["investigations"])

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def _get_or_404(db, inv_id):
    inv = db.query(Investigation).filter(Investigation.id == inv_id).first()
    if not inv:
        raise HTTPException(status_code=404, detail=f"Investigation {inv_id} not found")
    return inv

def _load_statements(investigation_id, db):
    result = db.execute(text(
        "SELECT id, entity, text, source_url, video_timestamp, video_path "
        "FROM statements WHERE investigation_id = :inv_id ORDER BY id"
    ), {"inv_id": investigation_id})
    return [{"id": r[0], "entity": r[1], "text": r[2], "source_url": r[3],
             "video_timestamp": r[4], "video_path": r[5]} for r in result.fetchall()]

class _StmtProxy:
    """Proxy so pipeline._generate_pairs() can work on our dicts."""
    def __init__(self, d):
        self.id         = d["id"]
        self.text       = d["text"]
        self.video_path = d.get("video_path") or d.get("source_url") or "unknown"
        self._topic     = None

def _generate_candidate_pairs(statements):
    """Use pipeline topic clustering instead of naive O(n²) all-vs-all."""
    try:
        from app.pipeline import _generate_pairs
    except ImportError:
        from backend.app.pipeline import _generate_pairs
    proxies = [_StmtProxy(d) for d in statements]
    id_to_dict = {d["id"]: d for d in statements}
    proxy_pairs = _generate_pairs(proxies, require_same_topic=True)
    return [(id_to_dict[a.id], id_to_dict[b.id]) for a, b in proxy_pairs]

def _sim(a, b):
    return SequenceMatcher(None, a.lower().strip(), b.lower().strip()).ratio()

def _rule(text_a, text_b):
    try:
        from app.detection.rule_based import detect_contradictions
    except ImportError:
        from backend.app.detection.rule_based import detect_contradictions
    return detect_contradictions(text_a=text_a, text_b=text_b)

def _llm(text_a, text_b, entity, confidence):
    try:
        from app.detection.llm_reasoner import verify_contradiction
    except ImportError:
        from backend.app.detection.llm_reasoner import verify_contradiction
    try:
        return verify_contradiction(text_a, text_b, nli_confidence=confidence, person=entity)
    except Exception as e:
        return True, f"LLM skipped: {e}"

def _classify(rule_result, text_a, text_b):
    exp = (rule_result.get("explanation") or "").lower()
    if "never" in exp or "reversal" in exp: return "PolicyReversal"
    if "promise" in text_a.lower() or "promise" in text_b.lower(): return "BrokenPromise"
    if "negation" in exp: return "Contradiction"
    if "keyword" in exp: return "PositionChange"
    return "Contradiction"

def _save_finding(db, investigation_id, stmt_a, stmt_b, rule, llm_reason, finding_type):
    cols_res = db.execute(text("PRAGMA table_info(investigation_findings)"))
    ecols = {row[1] for row in cols_res}
    fields = {"investigation_id": investigation_id, "status": "pending"}
    if "finding_type"   in ecols: fields["finding_type"]   = finding_type
    if "confidence"     in ecols: fields["confidence"]     = rule.get("confidence", 70)
    if "explanation"    in ecols: fields["explanation"]    = rule.get("explanation", "")
    if "llm_reasoning"  in ecols: fields["llm_reasoning"]  = llm_reason
    if "statement_a_id" in ecols: fields["statement_a_id"] = stmt_a["id"]
    if "statement_b_id" in ecols: fields["statement_b_id"] = stmt_b["id"]
    if "updated_at"     in ecols: fields["updated_at"]     = datetime.utcnow().isoformat()
    if "summary"        in ecols: fields["summary"]        = rule.get("explanation", "Auto-detected")
    c = ", ".join(fields.keys())
    p = ", ".join(f":{k}" for k in fields.keys())
    try:
        res = db.execute(text(f"INSERT INTO investigation_findings ({c}) VALUES ({p}) RETURNING id"), fields)
        row = res.fetchone()
        db.commit()
        return row[0] if row else 0
    except Exception as e:
        db.rollback()
        logger.error("Failed to save finding: %s", e)
        return 0

@router.post("/{investigation_id}/run_detection")
def run_detection(
    investigation_id: int,
    skip_llm: bool = False,
    min_confidence: int = 70,
    db: Session = Depends(get_db),
):
    """Run contradiction detection using topic clustering + cross-video pairing."""
    inv = _get_or_404(db, investigation_id)
    statements = _load_statements(investigation_id, db)
    if len(statements) < 2:
        raise HTTPException(400, f"Need at least 2 statements. Found {len(statements)}.")

    candidate_pairs = _generate_candidate_pairs(statements)
    logger.info("Candidate pairs after filtering: %d from %d statements",
                len(candidate_pairs), len(statements))

    db.execute(text("DELETE FROM investigation_findings WHERE investigation_id = :id"),
               {"id": investigation_id})
    db.commit()

    findings_saved = []
    pairs_checked = skipped_sim = skipped_rule = 0

    for stmt_a, stmt_b in candidate_pairs:
        pairs_checked += 1
        if _sim(stmt_a["text"], stmt_b["text"]) > 0.70:
            skipped_sim += 1
            continue
        rule = _rule(stmt_a["text"], stmt_b["text"])
        if not rule["contradiction"] or rule["confidence"] < min_confidence:
            skipped_rule += 1
            continue
        llm_reason = "LLM skipped"
        if not skip_llm:
            llm_ok, llm_reason = _llm(stmt_a["text"], stmt_b["text"],
                                       inv.subject, rule["confidence"])
            if not llm_ok:
                continue
        ftype = _classify(rule, stmt_a["text"], stmt_b["text"])
        fid = _save_finding(db, investigation_id, stmt_a, stmt_b, rule, llm_reason, ftype)
        findings_saved.append({
            "finding_id": fid, "finding_type": ftype,
            "confidence": rule["confidence"],
            "statement_a": stmt_a["text"][:100],
            "statement_b": stmt_b["text"][:100],
            "explanation": rule["explanation"],
        })

    db.execute(text("UPDATE investigations SET findings_count=:n, updated_at=:now WHERE id=:id"),
               {"n": len(findings_saved), "now": datetime.utcnow().isoformat(), "id": investigation_id})
    db.commit()

    return {
        "investigation_id":  investigation_id,
        "subject":           inv.subject,
        "statements_loaded": len(statements),
        "candidate_pairs":   len(candidate_pairs),
        "pairs_checked":     pairs_checked,
        "skipped_similar":   skipped_sim,
        "skipped_no_rule":   skipped_rule,
        "findings_found":    len(findings_saved),
        "findings":          findings_saved,
        "next_step":         f"/investigations/{investigation_id}/findings",
    }

@router.get("/{investigation_id}/findings")
def list_findings(investigation_id: int, status: Optional[str] = None, db: Session = Depends(get_db)):
    """List all findings for this investigation."""
    _get_or_404(db, investigation_id)
    where = "WHERE investigation_id = :inv_id"
    params = {"inv_id": investigation_id}
    if status:
        where += " AND status = :status"
        params["status"] = status
    result = db.execute(text(
        f"SELECT id, finding_type, confidence, status, explanation, "
        f"statement_a_id, statement_b_id, reviewed_by, reviewed_at "
        f"FROM investigation_findings {where} ORDER BY confidence DESC"
    ), params)
    findings = [{"id": r[0], "finding_type": r[1], "confidence": r[2], "status": r[3],
                 "explanation": r[4], "statement_a_id": r[5], "statement_b_id": r[6],
                 "reviewed_by": r[7], "reviewed_at": r[8]} for r in result.fetchall()]
    return {"investigation_id": investigation_id, "total": len(findings), "findings": findings}
