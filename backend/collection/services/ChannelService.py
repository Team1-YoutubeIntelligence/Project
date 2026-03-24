#will provide a method to update teh database with new channels in the creator
#test list

import os

import backend.app.api.YouTubeAPI as YouTubeAPI
import sqlite3

PATH_TO_CREATOR_TEST_LIST = os.path.join(os.path.dirname(__file__), '..', 'creator_test_list.txt')
PATH_TO_DATABASE = os.path.join(os.path.dirname(__file__), '..', '..', 'app', 'databases', 'yip.db')

def update_database_with_new_channels() -> None:
    print("Updating database with new channels...")

    creator_ids = []

    with open(PATH_TO_CREATOR_TEST_LIST, 'r', encoding='utf-8') as f:
        creator_ids = [line.strip() for line in f.readlines()]
    
    youtube_api = YouTubeAPI.YouTubeAPI()
    
    for creator_id in creator_ids:

        channel_info = youtube_api.get_channel_info(creator_id)

        if channel_info is None:
            print(f"Failed to fetch channel info for {creator_id}")
            continue

        if check_if_channel_exists(channel_info['channel_id']):
            print(f"Channel {channel_info['channel_id']} already exists in the database. Skipping.")
            continue
        
        insert_channel_into_database(channel_info)
        print(f"Inserted channel {channel_info['name']} into the database.")


def insert_channel_into_database(channel_info:dict) -> None:
    conn = sqlite3.connect(PATH_TO_DATABASE) 
    cur = conn.cursor()
    
    cur.execute(
        """
        INSERT INTO channels (channel_id, name, description, profile_picture_url, subscriber_count, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            channel_info['channel_id'], 
            channel_info['name'], 
            channel_info['description'], 
            channel_info['profile_picture'],
            channel_info['subscriber_count'], 
            channel_info['created_at']))
    
    conn.commit()
    conn.close()
    
def check_if_channel_exists(channel_id) -> bool:
    conn = sqlite3.connect(PATH_TO_DATABASE) 
    cur = conn.cursor()
    cur.execute("SELECT * FROM channels WHERE channel_id = ?", (channel_id,))
    existing_channel = cur.fetchone()
    conn.close()
    return existing_channel is not None
