#will provide a method to update teh database with new channels in the creator
#test list
import app.API.YouTubeAPI as YouTubeAPI
import sqlite3

def update_database_with_new_channels():
    print("Updating database with new channels...")

    creator_ids = []

    with open('../creator_test_list.txt', 'r') as f:
        creator_ids = [line.strip() for line in f.readlines()]
    
    
    for creator_id in creator_ids:
        channel_info = YouTubeAPI.get_channel_info(creator_id)

        if channel_info is None:
            print(f"Failed to fetch channel info for {creator_id}")
            continue

        if check_if_channel_exists(channel_info['channel_id']):
            print(f"Channel {channel_info['channel_id']} already exists in the database. Skipping.")
            continue
        
        insert_channel_into_database(channel_info)
        print(f"Inserted channel {channel_info['name']} into the database.")


def insert_channel_into_database(channel_info:dict):
    conn = sqlite3.connect('yip.db') 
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
    conn = sqlite3.connect('yip.db') 
    cur = conn.cursor()
    cur.execute("SELECT * FROM channels WHERE channel_id = ?", (channel_id,))
    existing_channel = cur.fetchone()
    conn.close()
    return existing_channel is not None
