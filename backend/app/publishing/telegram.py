"""
telegram.py - Real Telegram publisher using Bot API.
"""
import logging, os, requests
from pathlib import Path

logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv("TELEGRAM_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or ""
CHAT_ID   = os.getenv("TELEGRAM_CHAT_ID") or ""
API       = "https://api.telegram.org/bot{token}/{method}"

try:
    from .base import BasePublisher
    _BASE = BasePublisher
except ImportError:
    _BASE = object

class TelegramPublisher(_BASE):
    def __init__(self, token=BOT_TOKEN, chat_id=CHAT_ID):
        self.token   = token
        self.chat_id = chat_id

    def _url(self, method):
        return API.format(token=self.token, method=method)

    def test_connection(self):
        try:
            r = requests.get(self._url("getMe"), timeout=10)
            d = r.json()
            if d.get("ok"):
                logger.info("Bot: @%s", d["result"].get("username"))
                return True
        except Exception as e:
            logger.error("Connection failed: %s", e)
        return False

    def publish(self, video_path, caption=""):
        if not self.token:
            logger.error("TELEGRAM_TOKEN not set in .env")
            return {"status": "error", "reason": "no token"}
        if not self.chat_id:
            logger.error("TELEGRAM_CHAT_ID not set in .env")
            return {"status": "error", "reason": "no chat_id"}

        vp = Path(video_path)
        if not vp.exists():
            logger.error("File not found: %s", video_path)
            return {"status": "error", "reason": "file not found"}

        if not caption:
            caption = "🎬 Contradiction detected by Hypocrisy Factory"

        logger.info("Publishing %s to Telegram chat %s", vp.name, self.chat_id)
        try:
            with open(video_path, "rb") as f:
                resp = requests.post(
                    self._url("sendVideo"),
                    data={"chat_id": self.chat_id, "caption": caption[:1024],
                          "supports_streaming": "true"},
                    files={"video": (vp.name, f, "video/mp4")},
                    timeout=120,
                )
            d = resp.json()
            if d.get("ok"):
                msg_id = d["result"].get("message_id")
                logger.info("✅ Published! message_id=%s", msg_id)
                return {"status": "success", "platform": "telegram",
                        "message_id": msg_id, "video_path": video_path}
            else:
                logger.error("sendVideo failed: %s", d)
                return {"status": "error", "reason": str(d)}
        except Exception as e:
            logger.error("Publish error: %s", e)
            return {"status": "error", "reason": str(e)}


if __name__ == "__main__":
    import sys, glob
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    G="\033[92m"; R="\033[91m"; Y="\033[93m"; E="\033[0m"

    pub = TelegramPublisher()
    print(f"\nToken:   {'SET ✅' if pub.token else 'NOT SET ❌'}")
    print(f"Chat ID: {pub.chat_id or 'NOT SET ❌'}")

    if not pub.token:
        print(f"\n{Y}Set in .env: TELEGRAM_TOKEN=<token from @BotFather>{E}")
        sys.exit(0)

    print("Testing connection...")
    if pub.test_connection():
        print(f"{G}✅ Bot connected{E}")
    else:
        print(f"{R}❌ Failed — check token{E}"); sys.exit(1)

    if not pub.chat_id:
        print(f"\n{Y}Set TELEGRAM_CHAT_ID in .env then try again{E}")
        print("Get it by messaging @getidsbot on Telegram")
        sys.exit(0)

    reels = sorted(glob.glob("backend/media/reels/reel_*.mp4"))
    if reels:
        latest = reels[-1]
        print(f"\nPublishing: {latest}")
        r = pub.publish(latest, caption="🧪 Test from Hypocrisy Factory — THEN vs NOW")
        print(f"Result: {r}")
    else:
        print(f"{Y}No reels found{E}")
