from youtube_transcript_api import YouTubeTranscriptApi
import sys
import json


class TranscriptGetter:
    
    
    def __init__(self, video_id):
        self.video_id = video_id
        self.transcript = self.getTranscript(video_id)
        
    def getTranscript(self, video_id: str):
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
            print(f"An exception occured: {type(error).__name__} - {error}", file=sys.stderr)
            