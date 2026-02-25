#will provide a method that will fetch N recent videos for a given
#channel and insert them into the database if they are not already present
#will also fetch transcripts for each new video added and insert them into the database 

import sqlite3

#will fetch videos from all channels in the creators test list
#and insert them into the database if they are not already present
#will only do n recent videos
def fetch_new_videos(number_of_videos_to_fetch):
    print(f"Fetching {number_of_videos_to_fetch} most recent videos for each channel...")
