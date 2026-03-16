from youtube_transcript_api import YouTubeTranscriptApi
import sys
import json
import re


class TranscriptGetter:
    
    
    def __init__(self):
        pass
        
        
    def get_transcript(self, video_id: str) -> list[dict] | None:
        video_id : str = str(video_id)
        
        ytt_api = YouTubeTranscriptApi()
        
        try:
            fetched_transcript = ytt_api.fetch(video_id)
            
            raw_transcript = fetched_transcript.to_raw_data()
            
            pretty_print_json = json.dumps(raw_transcript, indent=4)
            
            print(pretty_print_json)
            # save to log file
            """
            with open (video_id + ".transcript", "w") as f:
                f.write(pretty_print_json)
            """
            
            
            return raw_transcript
        except Exception as error:
            print(f"An exception occured:  {type(error).__name__}", file=sys.stderr)
            
            
    def get_transcripts(self, video_ids : list[str]) -> list[list[dict]] | None:
        
        transcripts : list = []
        
        for id in video_ids:
            transcripts.append(self.get_transcript(id))
            
        return transcripts    
            
    def get_transcript_from_URL(self, url : str) -> list[dict] | None:
        # Credit for the regex: https://stackoverflow.com/questions/2936467/parse-youtube-video-id-using-preg-match/6382259#6382259
        # (?:youtube(?:-nocookie)?\.com/(?:[^/]+/.+/|(?:v|e(?:mbed)?)/|.*[?&]v=)|youtu\.be/)([^"&?/\s]{11})        
        video_id = re.findall(r'(?:youtube(?:-nocookie)?\.com/(?:[^/]+/.+/|(?:v|e(?:mbed)?|shorts)/|.*[?&]v=)|youtu\.be/)([^\"&?/\s]{11})', url)[0]
        return self.get_transcript(video_id)
        
    def get_transcript_text_only(self, video_id: str) -> str:
        video_id = str(video_id)
        
        try:
            fetched_transcript = YouTubeTranscriptApi().fetch(video_id)
            
            
            #print(fetched_transcript)
            
            transcript_text = " ".join([chunk.text for chunk in fetched_transcript.snippets])
            
            print(f"Transcript length: {len(transcript_text)} characters")
            
            return transcript_text
        except Exception as error:
            print(f"An exception occurred for video ID {video_id} while fetching transcript text: {type(error).__name__} - {error}", file=sys.stderr)
            return ""
