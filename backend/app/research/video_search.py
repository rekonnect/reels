"""video_search.py — YouTube search engine for the dashboard."""
import json, logging, subprocess
from dataclasses import dataclass
logger = logging.getLogger(__name__)

TRUSTED = ["channels television","arise news","tvc news","bbc news","cnn","al jazeera","nta"]
REJECT  = ["skit","comedy","parody","prank","costume","animation","nollywood","movie",
           "analysis","panel","reaction","debate","discussion","breakingnews"]

@dataclass
class VideoResult:
    video_id:str; title:str; url:str; uploader:str; duration:int
    thumbnail:str; trust_score:float; is_short:bool; description:str=""
    @property
    def duration_str(self):
        if self.duration<60: return f"{self.duration}s"
        m,s = divmod(self.duration,60); h,m = divmod(m,60)
        return f"{h}h {m}m" if h else f"{m}m {s}s"
    def to_dict(self):
        return {"video_id":self.video_id,"title":self.title,"url":self.url,
                "uploader":self.uploader,"duration":self.duration,
                "duration_str":self.duration_str,"thumbnail":self.thumbnail,
                "trust_score":self.trust_score,"is_short":self.is_short,
                "description":self.description[:200]}

def _trust(uploader, title):
    u,t = uploader.lower(), title.lower()
    if any(k in t for k in REJECT): return 0.0
    if any(ch in u for ch in TRUSTED): return 0.90
    if any(w in t for w in ["interview","speaks","says","statement"]): return 0.65
    return 0.45

def search_videos(query, max_results=10, include_shorts=True):
    logger.info("Searching: %s", query)
    try:
        r = subprocess.run(
            ["yt-dlp","--flat-playlist","--dump-json","--no-playlist","--quiet",
             f"ytsearch{max_results}:{query}"],
            capture_output=True, text=True, timeout=30)
        results = []
        for line in r.stdout.strip().split("\n"):
            if not line.strip(): continue
            try: data = json.loads(line)
            except: continue
            vid  = data.get("id","")
            dur  = int(data.get("duration") or 0)
            url  = data.get("webpage_url") or f"https://www.youtube.com/watch?v={vid}"
            thumb= data.get("thumbnail","") or f"https://img.youtube.com/vi/{vid}/mqdefault.jpg"
            upl  = data.get("uploader","") or data.get("channel","")
            ttl  = data.get("title","")
            short= dur<=60 or "/shorts/" in url
            if short and not include_shorts: continue
            results.append(VideoResult(
                video_id=vid, title=ttl, url=url, uploader=upl,
                duration=dur, thumbnail=thumb, trust_score=_trust(upl,ttl),
                is_short=short, description=data.get("description","") or ""))
        results.sort(key=lambda r:(r.trust_score, r.duration), reverse=True)
        logger.info("Found %d results", len(results))
        return results
    except Exception as e:
        logger.error("Search error: %s", e); return []
