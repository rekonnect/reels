from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime
from app.db import SessionLocal
from app.models import Reel
from app.models.investigation import InvestigationFinding
from app.publishing.telegram import TelegramPublisher

router = APIRouter()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.get("/reels/pending")
def get_pending_reels(db: Session = Depends(get_db)):
    """
    Get a list of reels that need admin approval.
    """
    return db.query(Reel).filter(Reel.approved == False).all()

@router.post("/reels/{reel_id}/approve")
def approve_reel(reel_id: int, db: Session = Depends(get_db)):
    """
    Approve a reel for publishing.
    """
    reel = db.query(Reel).filter(Reel.id == reel_id).first()
    if not reel:
        raise HTTPException(status_code=404, detail="Reel not found")

    reel.approved = True
    db.commit()
    db.refresh(reel)

    # --- Mock publishing (replace with real APIs later) ---
    publish_to_tiktok(reel.video_path, caption="Contradiction reel")
    publish_to_instagram(reel.video_path, caption="Contradiction reel")
    publish_to_telegram(reel.video_path, caption="Contradiction reel")
    # -------------------------------------------------------

    return {"message": "Reel approved", "reel": reel}

@router.post("/reels/{reel_id}/reject")
def reject_reel(reel_id: int, db: Session = Depends(get_db)):
    """
    Reject a reel and remove it from the system.
    """
    reel = db.query(Reel).filter(Reel.id == reel_id).first()
    if not reel:
        raise HTTPException(status_code=404, detail="Reel not found")

    db.delete(reel)
    db.commit()
    return {"message": "Reel rejected and removed"}

# =============================================================================
# FINDING EDITORIAL APPROVAL WORKFLOW
# =============================================================================

@router.get("/findings/pending")
def get_pending_findings(db: Session = Depends(get_db)):
    """
    Get a list of findings that need editorial approval.
    """
    return db.query(InvestigationFinding).filter(
        InvestigationFinding.status == "pending"
    ).all()

@router.post("/findings/{finding_id}/approve")
def approve_finding(finding_id: int, reviewer_notes: str = "", db: Session = Depends(get_db)):
    """
    Approve a finding for reel generation and publication.
    """
    finding = db.query(InvestigationFinding).filter(InvestigationFinding.id == finding_id).first()
    if not finding:
        raise HTTPException(status_code=404, detail="Finding not found")

    finding.status = "approved"
    finding.reviewer_notes = reviewer_notes
    finding.reviewed_by = "editor"  # In production, use authenticated user
    finding.reviewed_at = datetime.utcnow()

    db.commit()
    db.refresh(finding)

    return {"message": "Finding approved", "finding": finding}

@router.post("/findings/{finding_id}/reject")
def reject_finding(finding_id: int, reviewer_notes: str = "", db: Session = Depends(get_db)):
    """
    Reject a finding and mark it for regeneration.
    """
    finding = db.query(InvestigationFinding).filter(InvestigationFinding.id == finding_id).first()
    if not finding:
        raise HTTPException(status_code=404, detail="Finding not found")

    finding.status = "rejected"
    finding.reviewer_notes = reviewer_notes
    finding.reviewed_by = "editor"  # In production, use authenticated user
    finding.reviewed_at = datetime.utcnow()

    db.commit()
    db.refresh(finding)

    return {"message": "Finding rejected", "finding": finding}

@router.post("/findings/{finding_id}/regenerate")
def regenerate_finding(finding_id: int, db: Session = Depends(get_db)):
    """
    Delete a finding and trigger regeneration from its investigation.
    """
    finding = db.query(InvestigationFinding).filter(InvestigationFinding.id == finding_id).first()
    if not finding:
        raise HTTPException(status_code=404, detail="Finding not found")

    investigation_id = finding.investigation_id

    # Delete the finding
    db.delete(finding)
    db.commit()

    # Trigger regeneration using the orchestrator
    try:
        from backend.app.orchestration.investigation_orchestrator import InvestigationOrchestrator

        orchestrator = InvestigationOrchestrator(investigation_id, db)
        success = orchestrator.regenerate_findings()

        if success:
            return {
                "message": "Finding deleted and regeneration triggered successfully",
                "investigation_id": investigation_id,
                "new_findings_generated": True
            }
        else:
            return {
                "message": "Finding deleted but regeneration failed",
                "investigation_id": investigation_id,
                "new_findings_generated": False
            }

    except Exception as e:
        db.rollback()
        return {
            "message": f"Finding deleted but regeneration error: {str(e)}",
            "investigation_id": investigation_id,
            "new_findings_generated": False,
            "error": str(e)
        }

@router.get("/findings/approved")
def get_approved_findings(db: Session = Depends(get_db)):
    """
    Get a list of approved findings that are ready for reel generation.
    """
    return db.query(InvestigationFinding).filter(
        InvestigationFinding.status == "approved"
    ).all()
