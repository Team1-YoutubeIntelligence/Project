#will provide a method to update teh database with new channels in the creator
#test list
import os
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..')))

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
COLLECTION_DIR = os.path.join(SCRIPT_DIR, '..')
CREATOR_LIST_PATH = os.path.join(COLLECTION_DIR, 'creator_test_list.txt')

import backend.app.API.YouTubeAPI as YouTubeAPI
import sqlite3

DATABASE_PATH = os.path.join(SCRIPT_DIR, '..', '..','app','databases', 'yip.db')

def update_database_with_new_channels():
    youtube_api = YouTubeAPI.YouTubeAPI()
    print("Updating database with new channels...")

    creator_ids = []

    with open(CREATOR_LIST_PATH, 'r', encoding='utf-8') as f:
        creator_ids = [line.strip() for line in f.readlines()]
    
    
    
    for creator_id in creator_ids:
        print (f"Processing creator ID: {creator_id}")
        channel_info = youtube_api.get_channel_info(creator_id)

        if channel_info is None:
            print(f"Failed to fetch channel info for {creator_id}")
            continue

        if check_if_channel_exists(channel_info['channel_id']):
            print(f"Channel {channel_info['channel_id']} already exists in the database. Skipping.")
            continue
        
        insert_channel_into_database(channel_info)
        print(f"Inserted channel {channel_info['name']} into the database.")


def insert_channel_into_database(channel_info:dict):
    conn = sqlite3.connect(DATABASE_PATH) 
    cur = conn.cursor()
    
    cur.execute(
        """
        INSERT INTO channels (channel_id, name, description, subscriber_count, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            channel_info['channel_id'], 
            channel_info['name'], 
            channel_info['description'], 
            channel_info['subscriber_count'], 
            channel_info['created_at']))
    
    conn.commit()
    conn.close()
    
def check_if_channel_exists(channel_id):
    conn = sqlite3.connect(DATABASE_PATH) 
    cur = conn.cursor()
    cur.execute("SELECT * FROM channels WHERE channel_id = ?", (channel_id,))
    existing_channel = cur.fetchone()
    conn.close()
    return existing_channel is not None
