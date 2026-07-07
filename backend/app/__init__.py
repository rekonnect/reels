# This file makes the app package importable
# Minimal implementation as requested

# Import models to ensure SQLAlchemy metadata is registered before routers compile
from .models import Statement, Contradiction, Reel, PublishJob
try:
    from .claim_extraction.models import Position
except ImportError:
    # Position model may not be available in all environments
    pass
