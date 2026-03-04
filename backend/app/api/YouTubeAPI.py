from backend.app.api.MetadataGetter import MetadataGetter
from backend.app.api.TranscriptGetter import TranscriptGetter
from backend.Config import YOUTUBE_API

class YouTubeAPI:

    def __init__(self):
        self.MetadataGetter = MetadataGetter(YOUTUBE_API)
        self.TranscriptGetter = TranscriptGetter()
        
    def get_channel_info(self, creator_id : str) -> dict:
        return self.MetadataGetter.get_channel_info(creator_id)
     
     
    def get_n_recent_videos_from(self, channel_id : str, n : int) -> tuple[dict, list[list[dict]]]:
        video_metadata = self.MetadataGetter.get_n_recent_videos_from(channel_id, n)
        video_ids = self.MetadataGetter.get_n_recent_video_ids(channel_id, n)
        transcripts = self.TranscriptGetter.get_transcripts(video_ids)
        
        return video_metadata, transcripts
    
     
    def get_video_metadata(self, video_id : str) -> dict:
        return self.MetadataGetter.get_video_metadata(video_id)
    
    