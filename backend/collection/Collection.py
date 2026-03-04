import os
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from .services import ChannelService 
from .services import VideosService 
from .services import ClaimService
from .services import NarrativeService



class Collection:


    def update_data(recent_video_fetch_limit:int) -> None: 
        print("Starting data update...")
        ChannelService.update_database_with_new_channels()
        VideosService.fetch_new_videos(recent_video_fetch_limit)
        ClaimService.extract_claims_from_transcripts_with_no_claims()
        NarrativeService.extract_narratives_from_transcripts_with_no_narratives()
        #ensure channels in creator test list are in the database
        #insert new videos
        #extract claims from transcripts with no claims and insert into database

        print("Data update complete.")
        
    
        
if __name__ == "__main__":
    Collection.update_data(1)



    
 

