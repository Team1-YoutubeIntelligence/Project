
import app.API.MetadataGetter as MetadataGetter
import app.API.TranscriptGetter as TranscriptGetter

class YouTubeAPI:
    
    
    def __init__(self):
        self.MetadataGetter = MetadataGetter(YT_API_KEY)
        self.TranscriptGetter = TranscriptGetter()
        
        
    def get_channel_info(creator_id : str):
        return self.MetadataGetter.get_channel_info(creator_id)
     
     
    def get_n_recent_videos_from(channel_id : str, n : int):
        pass
    
     
    def get_video_metadata(video_id : str):
        pass
    
    