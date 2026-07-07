#!/usr/bin/env python3
"""
publish_now.py  —  Publish the latest (or specific) reel to Telegram.

Usage:
    python3 publish_now.py                          # publish latest reel
    python3 publish_now.py --reel-id 1              # publish specific reel by DB id
    python3 publish_now.py --video path/to/reel.mp4 # publish specific file
    python3 publish_now.py --list                   # list all reels
"""

import sys, os, glob, argparse, requests
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

G="\033[92m"; R="\033[91m"; Y="\033[93m"; B="\033[1m"; E="\033[0m"

TOKEN   = os.getenv("TELEGRAM_TOKEN","") or os.getenv("TELEGRAM_BOT_TOKEN","")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID","")


def publish_video(video_path: str, chat_id: str, caption: str) -> bool:
    vp = Path(video_path)
    if not vp.exists():
        print(f"{R}❌ File not found: {video_path}{E}"); return False
    print(f"  Sending: {vp.name} ({vp.stat().st_size//1024} KB) → {chat_id}")
    with open(video_path, "rb") as f:
        resp = requests.post(
            f"https://api.telegram.org/bot{TOKEN}/sendVideo",
            data={"chat_id": chat_id, "caption": caption[:1024],
                  "supports_streaming": "true"},
            files={"video": (vp.name, f, "video/mp4")},
            timeout=120,
        ).json()
    if resp.get("ok"):
        print(f"{G}✅ Published! message_id={resp['result']['message_id']}{E}")
        return True
    print(f"{R}❌ Failed: {resp.get('description','')}{E}")
    return False


def get_reel_info(reel_id: int):
    """Look up a reel from the database."""
    try:
        from backend.app.db import SessionLocal
        from backend.app.models import Reel, Statement
        db = SessionLocal()
        reel = db.query(Reel).filter(Reel.id == reel_id).first()
        if not reel:
            db.close(); return None, None, None
        stmt_a = db.query(Statement).filter(Statement.id == reel.original_id).first()
        stmt_b = db.query(Statement).filter(Statement.id == reel.contradiction_id).first()
        db.close()
        return reel.video_path, stmt_a, stmt_b
    except Exception as e:
        print(f"{Y}DB lookup failed: {e}{E}")
        return None, None, None


def list_reels():
    """List all reels from DB and filesystem."""
    print(f"\n{B}Available Reels:{E}")
    try:
        from backend.app.db import SessionLocal
        from backend.app.models import Reel
        db = SessionLocal()
        reels = db.query(Reel).order_by(Reel.created_at.desc()).limit(20).all()
        db.close()
        for r in reels:
            exists = "✅" if Path(r.video_path).exists() else "❌ missing"
            approved = "approved" if r.approved else "pending"
            print(f"  ID={r.id} | {approved} | {exists} | {r.video_path}")
    except Exception:
        # Fallback to filesystem
        reels = sorted(glob.glob("backend/media/reels/reel_*.mp4"))
        for i, r in enumerate(reels):
            size = Path(r).stat().st_size // 1024
            print(f"  [{i}] {r} ({size} KB)")


def build_caption(entity: str, stmt_a=None, stmt_b=None) -> str:
    """Build a caption. Uses actual statement text if available."""
    if stmt_a and stmt_b:
        year_a = str(stmt_a.timestamp.year) if stmt_a.timestamp else "earlier"
        year_b = str(stmt_b.timestamp.year) if stmt_b.timestamp else "later"
        return (
            f"🎭 THEN vs NOW — {entity}\n\n"
            f"📅 THEN ({year_a}):\n\"{stmt_a.text[:200]}\"\n\n"
            f"📅 NOW ({year_b}):\n\"{stmt_b.text[:200]}\"\n\n"
            f"🤔 Same person. You decide.\n\n"
            f"#HypocrisyFactory #{entity.replace(' ','')}"
        )
    return (
        f"🎭 Political contradiction detected\n\n"
        f"🤔 Same person. Different positions.\n\n"
        f"#HypocrisyFactory"
    )


def main():
    parser = argparse.ArgumentParser(description="Publish reel to Telegram")
    parser.add_argument("--video",   default=None, help="Path to video file")
    parser.add_argument("--reel-id", default=None, type=int, help="Reel DB id")
    parser.add_argument("--caption", default="", help="Custom caption text")
    parser.add_argument("--chat-id", default=CHAT_ID, help="Override Telegram chat ID")
    parser.add_argument("--list",    action="store_true", help="List all reels")
    args = parser.parse_args()

    print(f"\n{B}{'='*55}")
    print("  HYPOCRISY FACTORY — TELEGRAM PUBLISHER")
    print(f"{'='*55}{E}\n")

    if args.list:
        list_reels(); return

    if not TOKEN:
        print(f"{R}❌ TELEGRAM_TOKEN not set in .env{E}"); sys.exit(1)

    chat_id = args.chat_id
    if not chat_id:
        print(f"{R}❌ TELEGRAM_CHAT_ID not set in .env{E}")
        print(f"  Add: TELEGRAM_CHAT_ID=8395114768")
        sys.exit(1)

    # Find video and build caption
    video_path = args.video
    stmt_a = stmt_b = None
    entity = "the politician"

    if args.reel_id:
        video_path, stmt_a, stmt_b = get_reel_info(args.reel_id)
        if stmt_a:
            entity = stmt_a.entity
        if not video_path:
            print(f"{R}Reel {args.reel_id} not found{E}"); sys.exit(1)

    if not video_path:
        reels = sorted(glob.glob("backend/media/reels/reel_*.mp4"))
        if not reels:
            print(f"{R}No reels found in backend/media/reels/{E}")
            print("  Run: python3 seed_test_contradiction.py")
            sys.exit(1)
        video_path = reels[-1]
        print(f"Using latest reel: {video_path}")

    caption = args.caption or build_caption(entity, stmt_a, stmt_b)

    print(f"Chat ID: {chat_id}")
    print()
    success = publish_video(video_path, chat_id, caption)
    if not success:
        sys.exit(1)


if __name__ == "__main__":
    main()
