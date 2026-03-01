
import app.API.MetadataGetter as MetadataGetter
import app.API.TranscriptGetter as TranscriptGetter

class YouTubeAPI:
    
    
    
    def __init__(self):
        self.MetadataGetter = MetadataGetter()
        self.TranscriptGetter = TranscriptGetter()
        
        
    def get_channel_info(creator_id : str):
        # channel_id, name, description, subscriber_count, created_at
        pass