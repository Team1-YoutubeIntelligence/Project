import services.ChannelService as ChannelService
import services.VideosService as VideosService
import services.ClaimService as ClaimService

class Collection:


    def update_data(recent_video_fetch_limit:int): 
        ChannelService.update_database_with_new_channels()
        VideosService.fetch_new_videos(recent_video_fetch_limit)
        ClaimService.extract_claims_from_transcripts_with_no_claims()
        #ensure channels in creator test list are in the database
        #insert new videos
        #extract claims from transcripts with no claims and insert into database

        print("Data update complete.")
        
    
        



    
 

