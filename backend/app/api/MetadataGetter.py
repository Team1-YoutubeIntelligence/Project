from googleapiclient.discovery import build
import unicodedata
import re

DASH_MAP = str.maketrans({
    '\u2010': '-', '\u2011': '-', '\u2012': '-', '\u2013': '-', '\u2014': '-', '\u2015': '-',
    '\u2212': '-', '\uFE58': '-', '\uFE63': '-', '\uFF0D': '-'
})

VALID_ID_CHARS = re.compile(r'[^A-Za-z0-9_-]')
class MetadataGetter:
    

    
    def __init__(self, api_key):
        self.youtube = build('youtube', 'v3', developerKey=api_key)
    
    def _sanitize_channel_id(self, channel_id: str) -> str:
        """Normalize various characters to standard ASCII"""
        
        try:
            channel_id = channel_id.encode('windows-1252').decode('utf-8')
        except UnicodeError: 
            pass
        
        channel_id = unicodedata.normalize('NFKC', channel_id)
        
        channel_id = channel_id.translate(DASH_MAP)
        
        return VALID_ID_CHARS.sub('', channel_id)
    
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
            "view_count": video_data['statistics'].get('viewCount'),
            "comment_count": video_data['statistics'].get('commentCount'),
            "duration": video_data['contentDetails']['duration'] # Format: ISO 8601 (e.g., PT5M20S)
        }
        
        return metadata
    

    def get_video_comments(self, video_id : str, max_comments : int = 100):
        video_id = str(video_id)
        comments = []
        next_page_token = None
        
        try:
            while (len(comments) < max_comments):
                # Request Comments with max batch size
                request = self.youtube.commentThreads().list(
                    part="snippet",
                    videoId=video_id,
                    maxResults=min(100, max_results - len(comments)),
                    pageToken=next_page_token,
                    textFormat="plainText"
                )
                response = request.execute()
                
                for item in response.get("items", []):
                    snippet = item['snippet']['topLevelComment']['snippet']
                    comments.append({
                        "author": snippet['authorDisplayName'],
                        "text": snippet['textDisplay'],
                        "like_count": snippet.get('likeCount', 0),
                        "published_at": snippet['publishedAt']
                    })
                    
                next_page_token = response.get('nextPageToken')
                if not next_page_token:
                    break
            
            return comments
            
        except Exception as e:
            print((f"Could not fetch comments for {video_id}: {e}") # not exactly sure where we are logging errors yet
            return []
    
        
    def get_channel_info(self, channel_id : str):
        
        channel_id = self._sanitize_channel_id(channel_id)
        
        request = self.youtube.channels().list(
            part="snippet,statistics",
            id=channel_id
        )
        response = request.execute()

        print(f"Channel ID: {channel_id}, API Response: {response}")
        
        if not response['items']:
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
        
        # Sanitize all channel IDs
        channel_ids = [self._sanitize_channel_id(cid) for cid in channel_ids]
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
        
    def get_n_recent_videos_from(self, channel_id : str, n : int):
        
        channel_id = self._sanitize_channel_id(channel_id)
        channel_request = self.youtube.channels().list(
            part="contentDetails",
            id=channel_id
        )
        channel_response = channel_request.execute()
        
        uploads_playlist_id = channel_response["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
        
        videos = []
        next_page_token = None
        
        while len(videos) < n:
            remaining = n - len(videos)
            page_size = min(remaining, 50)
            
            playlist_response = self.youtube.playlistItems().list(
                part="snippet,contentDetails",
                playlistId=uploads_playlist_id,
                maxResults=page_size,
                pageToken=next_page_token
            ).execute()
            
            batch_ids = [item["contentDetails"]["videoId"] for item in playlist_response.get("items", [])]
            
            if not batch_ids:
                break


            stats_response = self.youtube.videos().list(
                part="statistics,contentDetails",
                id=",".join(batch_ids)
            ).execute()

            # Map stats to their video IDs for easy lookup
            stats_map = {v['id']: v for v in stats_response.get("items", [])}


            for item in playlist_response.get("items", []):
                vid_id = item["contentDetails"]["videoId"]
                video_data = stats_map.get(vid_id, {})
                
                videos.append({
                    "title": item["snippet"]["title"],
                    "video_id": vid_id,
                    "published_at": item["snippet"]["publishedAt"],
                    "view_count": video_data.get('statistics', {}).get('viewCount', 0),
                    "comment_count": video_data.get('statistics', {}).get('commentCount', 0),
                    "duration": video_data.get('contentDetails', {}).get('duration')
                })
            
            next_page_token = playlist_response.get("nextPageToken")
            
            if not next_page_token:
                break
                
        return videos[:n]
        
    def get_n_recent_video_ids(self, channel_id : str, n : int):
        
        channel_id = self._sanitize_channel_id(channel_id)
        channel_request = self.youtube.channels().list(
            part="contentDetails",
            id=channel_id
        )
        channel_response = channel_request.execute()
        
        uploads_playlist_id = channel_response["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
        
        video_ids = []
        next_page_token = None
        
        while len(video_ids) < n:
            
            remaining = n = len(video_ids)
            page_size = min(remaining, 50) # API max of 50
            
            playlist_response = self.youtube.playlistItems().list(
                part="snippet,contentDetails",
                playlistId=uploads_playlist_id,
                maxResults=page_size,
                pageToken=next_page_token
            ).execute()
            
            for item in playlist_response.get("items", []):
                video_ids.append(item["contentDetails"]["videoId"])
            
            next_page_token = playlist_response.get("nextPageToken")
            
            if not next_page_token:
                break
                
        return video_ids[:n] 
        
        
    def get_channel_id(self, identifier: str):
        
        #Converts a handle (e.g., '@google') or username to a Channel ID.
        
        # Clean the identifier
        identifier = identifier.strip()
        
        if identifier.startswith('@'):
            # Modern YouTube Handle lookup
            response = self.youtube.channels().list(
                part="id",
                forHandle=identifier
            ).execute()
        else:
            # Legacy Username lookup
            response = self.youtube.channels().list(
                part="id",
                forUsername=identifier
            ).execute()

        items = response.get("items", [])
        if not items:
            raise ValueError(f"Could not find channel for: {identifier}")
            
        return items[0]["id"]