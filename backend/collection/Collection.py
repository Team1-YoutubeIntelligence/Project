import os
import sys
import sqlite3
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from .services import ChannelService 
from .services import VideosService 
from .services import ClaimService
from .services.ClaimService import extract_claims_from_transcripts_with_no_claims as _run_claim_extraction
from .services.NarrativeService import extract_narratives_from_transcripts_with_no_narratives as _run_narrative_extraction
from .services import NarrativeService

DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'app', 'databases', 'yip.db')


class Collection:


    def update_data(recent_video_fetch_limit:int) -> None: 
        print("Starting data update...")
        ChannelService.update_database_with_new_channels()
        VideosService.fetch_new_videos(recent_video_fetch_limit)
        _run_claim_extraction()
        NarrativeService.extract_narratives_from_transcripts_with_no_narratives()
        #ensure channels in creator test list are in the database
        #insert new videos
        #extract claims from transcripts with no claims and insert into database

        print("Data update complete.")

    def reset() -> None:
        print("Resetting collection data...")
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM channels")
        cursor.execute("DELETE FROM videos")
        cursor.execute("DELETE FROM transcripts")
        cursor.execute("DELETE FROM claims")
        cursor.execute("DELETE FROM narratives")
        conn.commit()
        conn.close()
        print("Data reset complete.")
    
    def collect_claims_only() -> None:
        print("Starting claims-only data collection...")
        _run_claim_extraction()
        print("Claims-only data collection complete.")
        
    def collect_narratives_only() -> None:
        print("Starting narrative-only data collection...")
        _run_narrative_extraction()
        print("Narrative-only data collection complete.")

        



if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python collection.py [command] [options]")
        print("Commands:")
        print("  collect [n]   - Collects data, fetching the 'n' most recent videos (default: 1).")
        print("  reset         - Resets collection data.")
        sys.exit(1)

    command = sys.argv[1]

    if command == "collect":
        limit = 1  # Default value
        if len(sys.argv) > 2:
            try:
                limit = int(sys.argv[2])
            except ValueError:
                print(f"Invalid number '{sys.argv[2]}'. Using default limit of {limit}.")
        Collection.update_data(recent_video_fetch_limit=limit)

    elif command == "reset":
        Collection.reset()

    elif command == "collect_claims_only":
        Collection.collect_claims_only()

    else:
        print(f"Unknown command: '{command}'")
        sys.exit(1)
