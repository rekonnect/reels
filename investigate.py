#!/usr/bin/env python3
"""
investigate.py — Fully autonomous investigation of any public figure.
USAGE: python3 investigate.py "Femi Fani-Kayode" --years 2019 2022 --publish
"""
import sys, os, argparse, logging
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent / "backend"))
os.chdir(str(Path(__file__).parent))

try:
    from dotenv import load_dotenv; load_dotenv(".env")
except ImportError: pass

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s", datefmt="%H:%M:%S")
G="\033[92m"; R="\033[91m"; Y="\033[93m"; B="\033[1m"; E="\033[0m"

def main():
    parser = argparse.ArgumentParser(description="Autonomous investigation of any public figure")
    parser.add_argument("entity", help="Full name of the person")
    parser.add_argument("--years", nargs="+", default=[], help="Years to search e.g. 2019 2022")
    parser.add_argument("--max-videos", type=int, default=5)
    parser.add_argument("--skip-ingest", action="store_true")
    parser.add_argument("--publish", action="store_true")
    parser.add_argument("--whisper", default="small", choices=["tiny","base","small","medium"])
    args = parser.parse_args()

    entity = args.entity
    years  = args.years or [""]

    print(f"\n{B}{'='*60}\n  AUTONOMOUS INVESTIGATION: {entity}\n{'='*60}{E}")
    print(f"  Years: {', '.join(str(y) for y in years) if years[0] else 'all years'}")
    print(f"  Auto-publish: {args.publish}\n")

    if not args.skip_ingest:
        print(f"{B}PHASE 1: Ingesting videos (ephemeral — zero permanent storage){E}")
        from backend.app.research.ephemeral_ingestor import EphemeralIngestor
        ingestor = EphemeralIngestor(whisper_model=args.whisper, delete_after=True)
        total = 0
        for year in years:
            print(f"\n  Searching: {entity} {year}...")
            stats = ingestor.ingest_person(entity, year=str(year), max_videos=args.max_videos)
            total += stats["statements_saved"]
            print(f"  {G}✅ {stats['statements_saved']} statements | {stats['videos_processed']} videos | 0MB permanent{E}")
        print(f"\n  Total statements: {total}")
    else:
        print(f"{Y}Skipping ingestion — using existing DB{E}")

    print(f"\n{B}PHASE 2: Detecting contradictions{E}")
    from backend.app.pipeline import run_pipeline
    result = run_pipeline(entity=entity, auto_publish=args.publish, output_dir="./backend/media/reels")

    print(f"\n{B}{'='*60}\n  RESULTS: {entity}\n{'='*60}{E}")
    print(f"  Statements:      {result.statements_loaded}")
    print(f"  Pairs evaluated: {result.pairs_evaluated}")
    print(f"  Contradictions:  {result.contradictions_found}")
    print(f"  Reels generated: {result.reels_generated}")
    print(f"  Published:       {result.reels_published}")
    print(f"  Time:            {result.elapsed_seconds:.1f}s")

    if result.reel_paths:
        print(f"\n{G}Reels:{E}")
        for p in result.reel_paths: print(f"   {p}")
        if not args.publish:
            print(f"\n{B}To publish:{E}")
            for p in result.reel_paths: print(f"   python3 publish_now.py --video '{p}'")

    if result.errors:
        print(f"\n{Y}Errors:{E}")
        for e in result.errors: print(f"  {e}")

if __name__ == "__main__": main()
