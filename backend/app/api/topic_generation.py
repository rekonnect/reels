import json, logging, re, requests
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
try:
    from app.db import SessionLocal
    from app.models import Investigation, InvestigationTopic, InvestigationKeyword
    from app.config import settings
except ImportError:
    from backend.app.db import SessionLocal
    from backend.app.models import Investigation, InvestigationTopic, InvestigationKeyword
    from backend.app.config import settings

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

def _call_ollama(prompt, model="llama3:latest"):
    resp = requests.post(
        f"{settings.OLLAMA_URL}/api/generate",
        json={"model": model, "prompt": prompt, "stream": False},
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json().get("response", "").strip()

def _parse_list(text):
    match = re.search(r"\[.*?\]", text, re.DOTALL)
    if match:
        try:
            return [str(i).strip() for i in json.loads(match.group()) if str(i).strip()]
        except Exception:
            pass
    lines = []
    for line in text.split("\n"):
        line = line.strip().lstrip("-*0123456789. \"'").rstrip(",\"' ")
        if line and len(line) > 2:
            lines.append(line)
    return lines

FALLBACK_TOPICS = [
    "Governance and accountability", "Security and insecurity",
    "Political alignment", "Economic policy", "Public statements",
    "Leadership and authority", "Social issues", "Faith and politics"
]

FALLBACK_KW = [
    "{subject} interview", "{subject} speech Nigeria",
    "{subject} statement", "{subject} accountability",
    "{subject} government", "{subject} {topic}"
]

@router.post("/{investigation_id}/generate_topics")
def generate_topics(investigation_id: int, db: Session = Depends(get_db)):
    inv = _get_or_404(db, investigation_id)
    subject = inv.subject
    prompt = (
        f"You are an investigative journalism assistant.\n"
        f"Generate 8 to 12 investigation topics for: \"{subject}\"\n"
        f"Return ONLY a JSON array of short topic names. No explanation.\n"
        f"Example: [\"Security\", \"Governance\", \"Faith\", \"Accountability\"]\n"
        f"Topics for {subject}:"
    )
    used_fallback = False
    try:
        topics_raw = _parse_list(_call_ollama(prompt))
        if len(topics_raw) < 3:
            raise ValueError("too few")
    except Exception as e:
        logger.warning("Ollama failed, using fallback: %s", e)
        topics_raw = FALLBACK_TOPICS
        used_fallback = True

    db.query(InvestigationTopic).filter(
        InvestigationTopic.investigation_id == investigation_id
    ).delete()

    saved = []
    for name in topics_raw[:12]:
        name = name.strip()
        if not name:
            continue
        # Use raw SQL because Cline's DB has 'topic' NOT NULL but our ORM doesn't know it
        from sqlalchemy import text as _text
        db.execute(_text(
            "INSERT INTO investigation_topics "
            "(investigation_id, topic, name, auto_generated, created_at) "
            "VALUES (:inv_id, :topic, :name, 1, :created_at)"
        ), {"inv_id": investigation_id, "topic": name, "name": name,
            "created_at": datetime.utcnow().isoformat()})
        saved.append(name)

    if inv.status == "draft":
        inv.status = "active"
        inv.updated_at = datetime.utcnow()

    db.commit()
    return {
        "investigation_id": investigation_id,
        "subject": subject,
        "topics_generated": len(saved),
        "topics": saved,
        "used_fallback": used_fallback,
        "next_step": f"/investigations/{investigation_id}/expand_keywords",
    }

@router.post("/{investigation_id}/expand_keywords")
def expand_keywords(investigation_id: int, db: Session = Depends(get_db)):
    inv = _get_or_404(db, investigation_id)
    topics = db.query(InvestigationTopic).filter(
        InvestigationTopic.investigation_id == investigation_id
    ).all()
    if not topics:
        raise HTTPException(400, "No topics found. Run generate_topics first.")

    subject = inv.subject
    db.query(InvestigationKeyword).filter(
        InvestigationKeyword.investigation_id == investigation_id
    ).delete()

    all_kw = []
    fallback_count = 0

    for topic in topics:
        prompt = (
            f"Generate 6 YouTube search queries to find videos of \"{subject}\" "
            f"speaking about \"{topic.name}\".\n"
            f"Include the person name in each query.\n"
            f"Return ONLY a JSON array.\n"
            f"Example: [\"{subject} {topic.name}\", \"{subject} speech Nigeria\"]"
        )
        try:
            kws = _parse_list(_call_ollama(prompt))
            if len(kws) < 2:
                raise ValueError("too few")
        except Exception:
            kws = [t.format(subject=subject, topic=topic.name) for t in FALLBACK_KW]
            fallback_count += 1

        for kw in kws[:8]:
            kw = kw.strip()
            if not kw:
                continue
            db.add(InvestigationKeyword(
                investigation_id=investigation_id,
                topic_id=None,
                keyword=kw,
                auto_generated=True,
                created_at=datetime.utcnow(),
            ))
            all_kw.append(kw)

    db.commit()

    seen, unique = set(), []
    for kw in all_kw:
        if kw not in seen:
            seen.add(kw)
            unique.append(kw)

    return {
        "investigation_id": investigation_id,
        "subject": subject,
        "topics_expanded": len(topics),
        "keywords_generated": len(unique),
        "fallback_topics": fallback_count,
        "keywords": unique,
        "next_step": f"/investigations/{investigation_id}/start_search",
    }
