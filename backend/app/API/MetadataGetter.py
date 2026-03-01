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
        
        
    def get_channel_info(self, channel_id : str):
        
        # request channel details
        # 'snippet' contains name/desc/date, 'statistics' contains sub count
        request = self.youtube.channels().list(
            part="snippet,statistics",
            id=channel_id
        )
        response = request.execute()
        
        if not response['items']):
            return "Channel not found."
            
        item = response['items'][0]
        snippet = item['snippet']
        stats = item['statistics']
        
        
        # organizing the metadata
        metadata = {
            "channel_id": item['id'],
            "name": snippet['title'],
            "description": snippet['description'],
            "subscriber_count": int(stats.get("subscriberCount", 0)),
            "created_at": snippet['publishedAt'] # ISO 8601 string
        }
        
        return metadata
        
        
    def get_channel_info_batch(self, channel_ids : list):
        # helps limit api calls
        
        ids_string = ','.join(channel_ids)
        
        # request 50 channels at once
        request = self.youtube.channels().list(
            part="snippet,statistics",
            id=ids_string,
            maxResults=50 # max per batch
        )
        response = request.execute()
        
        results = []
        
        for item in response.get("items", []):
            snippet = item.get("snippet", {})
            stats = item.get("statistics", {})
            
            metadata = {
                "channel_id": item['id'],
                "name": snippet['title'],
                "description": snippet['description'],
                "subscriber_count": int(stats.get("subscriberCount", 0)),
                "created_at": snippet['publishedAt'] # ISO 8601 string
            }
            results.append(metadata)
        
        return results
        
    def get_n_recent_videos_from(self, channel : str, n : int):
        pass
        