from youtube_transcript_api import YouTubeTranscriptApi
import sys
import json
import re


class TranscriptGetter:
    
    
    def __init__(self):
        pass
    
    #def __init__(self, video_id):
    #    self.video_id = video_id
    #    self.transcript = self.getTranscript(video_id)
        
    def getTranscript(self, video_id: str):
        video_id = str(video_id)
        
        ytt_api = YouTubeTranscriptApi()
        
        try:
            fetched_transcript = ytt_api.fetch(video_id)
            
            raw_transcript = fetched_transcript.to_raw_data()
            
            pretty_print_json = json.dumps(raw_transcript, indent=4)
            
            # save to log file
            with open (video_id + ".transcript", "w") as f:
                f.write(pretty_print_json)
            
            
            return raw_transcript
        except Exception as error:
            print(f"An exception occured:  {type(error).__name__}", file=sys.stderr)
            
            
    def getTranscriptFromURL(self, url):
        # Credit for the regex: https://stackoverflow.com/questions/2936467/parse-youtube-video-id-using-preg-match/6382259#6382259
        # (?:youtube(?:-nocookie)?\.com/(?:[^/]+/.+/|(?:v|e(?:mbed)?)/|.*[?&]v=)|youtu\.be/)([^"&?/\s]{11})
        
        video_id = re.findall(r'(?:youtube(?:-nocookie)?\.com/(?:[^/]+/.+/|(?:v|e(?:mbed)?)/|.*[?&]v=)|youtu\.be/)([^"&?/\s]{11})', url)[0]
        
        print(video_id)
        self.getTranscript(video_id)
        pass
            