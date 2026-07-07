import os
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from app.db import SessionLocal
from app.models import Reel
import logging

logger = logging.getLogger(__name__)

def cleanup():
    """
    Clean up expired reels and their files.
    """
    db = SessionLocal()
    try:
        # Get retention period from environment
        retention_days = int(os.getenv("RETENTION_DAYS", "30"))
        cutoff_date = datetime.now() - timedelta(days=retention_days)
        
        # Find old reels
        old_reels = db.query(Reel).filter(Reel.created_at < cutoff_date).all()
        
        for reel in old_reels:
            try:
                # Construct absolute file path
                video_path = os.path.join("/home/emmanuel/reels", reel.video_path)
                
                # Delete file if exists
                if os.path.exists(video_path):
                    os.remove(video_path)
                    logger.info(f"Deleted old reel file: {video_path}")
                
                # Delete from database
                db.delete(reel)
                db.commit()
                logger.info(f"Deleted old reel entry: {reel.id}")
                
            except Exception as e:
                logger.error(f"Error processing reel {reel.id}: {str(e)}")
                db.rollback()
                
    except Exception as e:
        logger.error(f"Cleanup failed: {str(e)}")
    finally:
        db.close()

if __name__ == "__main__":
    cleanup()