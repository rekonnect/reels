#!/usr/bin/env python3
import sys, os, argparse, logging
from pathlib import Path
ROOT = Path(__file__).parent.resolve()
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
os.chdir(str(ROOT))
try:
    from dotenv import load_dotenv; load_dotenv(ROOT / ".env")
except: pass
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s", datefmt="%H:%M:%S")
G="\033[92m"; R="\033[91m"; Y="\033[93m"; B="\033[1m"; E="\033[0m"

def _clean_url(val):
    if not val: return ""
    lower = val.lower().strip()
    junk = {"auto","auto search","auto-search","search","n/a","none","no","skip","blank","-","."}
    if lower in junk: return ""
    if not lower.startswith("http") and not lower.startswith("ytsearch"): return ""
    return val.strip()

def ask(prompt, default="", required=True):
    hint = f" [{default}]" if default else " (press Enter to skip)" if not required else ""
    full = f"{B}{prompt}{E}{hint}: "
    while True:
        val = input(full).strip()
        if not val and default: return default
        if not val and not required: return ""
        if val: return val
        print(f"  {Y}Required.{E}")

def interactive_mode():
    print(f"\n{B}{'='*60}\n  HYPOCRISY FACTORY — REEL BUILDER\n{'='*60}{E}")
    print(f"\n{Y}Tips:\n  - Enter exact quotes for best results\n  - Press Enter on URL fields to auto-search YouTube\n  - Do NOT type 'auto search' — just press Enter{E}\n")
    data = {}
    data["entity"] = ask("Who is this reel about?")
    print(f"\n{B}── PART 1: THE PROMISE ──────────────────────────────{E}")
    print(f"  {Y}Their exact words — what they CLAIMED or PROMISED{E}")
    data["promise"] = ask("Their exact quote")
    data["date_a"]  = ask("Year/date", required=False)
    data["promise_url"] = _clean_url(ask("YouTube URL (press Enter to auto-search)", required=False))
    print(f"\n{B}── PART 2: THE REALITY ──────────────────────────────{E}")
    print(f"  {Y}What they said or did that CONTRADICTS Part 1{E}")
    data["reality"] = ask("The contradiction (quote or description)")
    data["date_b"]  = ask("Year/date", required=False)
    data["reality_url"] = _clean_url(ask("YouTube URL (press Enter to auto-search)", required=False))
    print(f"\n{B}── PART 3: THE EVIDENCE ─────────────────────────────{E}")
    print(f"  {Y}Real-world proof or impact (press Enter to skip){E}")
    data["evidence"] = ask("Evidence or impact", required=False)
    data["date_c"]   = ask("Year/date", required=False) if data["evidence"] else ""
    data["evidence_url"] = _clean_url(ask("YouTube URL (press Enter to auto-search)", required=False)) if data["evidence"] else ""
    data["whisper"] = ask("Whisper model (tiny/small/medium)", default="small")
    print(f"\n{B}Summary:{E} {data['entity']} | {data['promise'][:50]} | {data['reality'][:50]}")
    confirm = ask("Build this reel?", default="yes")
    if confirm.lower() not in ("yes","y",""): print("Cancelled."); sys.exit(0)
    return data

def build(data):
    from backend.app.reel.generic_reel_builder import ReelRequest, build_contradiction_reel
    req = ReelRequest(
        person_name=data["entity"], promise_text=data["promise"],
        reality_text=data.get("reality",""), evidence_text=data.get("evidence",""),
        date_promise=data.get("date_a",""), date_reality=data.get("date_b",""),
        date_evidence=data.get("date_c",""), promise_url=data.get("promise_url",""),
        reality_url=data.get("reality_url",""), evidence_url=data.get("evidence_url",""),
    )
    return build_contradiction_reel(req, whisper_model=data.get("whisper","small"))

def main():
    parser = argparse.ArgumentParser(description="Build a contradiction reel for any public figure")
    parser.add_argument("--entity"); parser.add_argument("--promise")
    parser.add_argument("--reality"); parser.add_argument("--evidence")
    parser.add_argument("--promise-url"); parser.add_argument("--reality-url")
    parser.add_argument("--evidence-url")
    parser.add_argument("--date-a"); parser.add_argument("--date-b"); parser.add_argument("--date-c")
    parser.add_argument("--whisper", default="small", choices=["tiny","base","small","medium"])
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    try:
        if args.entity and args.promise:
            data = {"entity":args.entity,"promise":args.promise,"reality":args.reality or "",
                    "evidence":args.evidence or "","date_a":args.date_a or "","date_b":args.date_b or "",
                    "date_c":args.date_c or "","promise_url":_clean_url(args.promise_url or ""),
                    "reality_url":_clean_url(args.reality_url or ""),
                    "evidence_url":_clean_url(args.evidence_url or ""),"whisper":args.whisper}
        else:
            data = interactive_mode()
        path = build(data)
        size = Path(path).stat().st_size//1024
        print(f"\n{G}{B}REEL READY: {path} ({size} KB){E}")
        print(f"\nPublish:\n  python3 publish_now.py --video '{path}'")
        if args.publish: os.system(f"python3 publish_now.py --video '{path}'")
    except KeyboardInterrupt: print(f"\n{Y}Cancelled.{E}")
    except Exception as ex:
        print(f"\n{R}Error: {ex}{E}"); import traceback; traceback.print_exc()

if __name__ == "__main__": main()
