from googleapiclient.discovery import build



class MetadataGetter:
    
    
    def __init__(self, api_key):
        self.youtube = build('youtube', 'v3', developerKey=api_key)
        
    
    def get_video_metadata(self, video_id : str):
        video_id = str(video_id)
        
        # Request video details
        # 'part' determines what data you get (snippet = title/desc, statistics = views/likes)
        request = self.youtube.videos().list(
            part="snippet,contentDetails,statistics",
            id=video_id
        )
        response = request.execute()

        if not response['items']:
            return "Video not found."

        video_data = response['items'][0]
        
        # Organizing the metadata
        metadata = {
            "title": video_data['snippet']['title'],
            "description": video_data['snippet']['description'],
            "published_at": video_data['snippet']['publishedAt'],
            "channel_title": video_data['snippet']['channelTitle'],
            "tags": video_data['snippet'].get('tags', []),
            
            "view_count": video_data['statistics'].get('viewCount'),
            "like_count": video_data['statistics'].get('likeCount'),
            "comment_count": video_data['statistics'].get('commentCount'),
            "duration": video_data['contentDetails']['duration'] # Format: ISO 8601 (e.g., PT5M20S)
        }
        
        return metadata
        
        
    def get_channel_info(self, channel : str):
        pass
        
        
    def get_n_recent_videos_from(self, channel : str, n : int):
        pass
        
    
def __main__():
    API_KEY = ""
    VIDEO_ID = "LPZh9BOjkQs"
    
    getter = MetadataGetter(API_KEY)

    data = getter.get_video_metadata(VIDEO_ID)

    for key, value in data.items():
        print(f"{key.capitalize()}: {value}")
    
    
if __name__ == "__main__":
    __main__()