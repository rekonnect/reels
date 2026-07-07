
"""
backend/app/models/__init__.py

Converts the models directory into a package.

BACKWARD COMPATIBILITY:
  All existing code that does:
      from app.models import Statement, Contradiction, Reel, PublishJob
  continues to work unchanged.

  New investigation models are available via:
      from app.models import Investigation, InvestigationFinding, ...
  OR:
      from app.models.investigation import Investigation, ...

HOW THIS WORKS:
  The original models.py has been moved to models/base.py.
  This __init__.py re-exports everything from both files.
  One import namespace. No breakage.
"""

# ── Original models (Statement, Contradiction, Reel, PublishJob) ──────────────
from .base import (
    Statement,
    Contradiction,
    Reel,
    PublishJob,
)

# ── New investigation models ──────────────────────────────────────────────────
from .investigation import (
    Investigation,
    InvestigationTopic,
    InvestigationKeyword,
    RelatedEntity,
    InvestigationPlatform,
    InvestigationSource,
    InvestigationFinding,
    FindingEvidence,
    TimelineEvent,
    EvidencePackage,
    EditorialReview,
)

__all__ = [
    # Original
    "Statement",
    "Contradiction",
    "Reel",
    "PublishJob",
    # Investigation
    "Investigation",
    "InvestigationTopic",
    "InvestigationKeyword",
    "RelatedEntity",
    "InvestigationPlatform",
    "InvestigationSource",
    "InvestigationFinding",
    "FindingEvidence",
    "TimelineEvent",
    "EvidencePackage",
    "EditorialReview",
]
