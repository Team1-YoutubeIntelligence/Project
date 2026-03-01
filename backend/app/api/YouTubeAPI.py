
import MetadataGetter
import TranscriptGetter

class YouTubeAPI:

    
    def __init__(self):
        self.MetadataGetter = MetadataGetter.MetadataGetter(YT_API_KEY)
        self.TranscriptGetter = TranscriptGetter.TranscriptGetter()
        
        
    def get_channel_info(self, creator_id : str):
        return self.MetadataGetter.get_channel_info(creator_id)
     
     
    def get_n_recent_videos_from(self, channel_id : str, n : int):
        video_metadata = self.MetadataGetter.get_n_recent_videos_from(channel_id, n)
        video_ids = self.MetadataGetter.get_n_recent_video_ids(channel_id, n)
        transcripts = self.TranscriptGetter.get_transcripts(video_ids)
        
        return video_metadata, transcripts
    
     
    def get_video_metadata(self, video_id : str):
        return self.MetadataGetter.get_video_metadata(video_id)
    
    