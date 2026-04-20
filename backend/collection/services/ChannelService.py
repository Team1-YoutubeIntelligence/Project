#will provide a method to update teh database with new channels in the creator
#test list

import os

import app.api.YouTubeAPI as YouTubeAPI
import sqlite3
import logging
from collection.job_control import raise_if_cancelled


PATH_TO_CREATOR_TEST_LIST = os.path.join(os.path.dirname(__file__), '..', 'creator_test_list.txt')
PATH_TO_DATABASE = os.path.join(os.path.dirname(__file__), '..', '..', 'app', 'databases', 'yip.db')

logger = logging.getLogger(__name__)

def update_database_with_new_channels() -> None:
    logger.info("Starting channel update process...")

    try:
        with open(PATH_TO_CREATOR_TEST_LIST, 'r', encoding='utf-8') as f:
            creator_ids = [line.strip() for line in f.readlines()]
        logger.info(f"Found {len(creator_ids)} creator IDs in the test list.")
    except FileNotFoundError:
        logger.error(f"Creator test list not found at: {PATH_TO_CREATOR_TEST_LIST}")
        return

    youtube_api = YouTubeAPI.YouTubeAPI()

    for creator_id in creator_ids:
        raise_if_cancelled()
        if not creator_id:
            continue

        try:
            logger.debug(f"Fetching channel info for creator ID: {creator_id}")
            channel_info = youtube_api.get_channel_info(creator_id)

            if channel_info is None:
                logger.warning(f"Failed to fetch channel info for {creator_id}. API returned None.")
                continue

            if check_if_channel_exists(channel_info['channel_id']):
                logger.info(f"Channel '{channel_info['name']}' ({channel_info['channel_id']}) already exists. Skipping.")
                continue

            insert_channel_into_database(channel_info)
            logger.info(f"Successfully inserted channel '{channel_info['name']}' ({channel_info['channel_id']}).")

        except Exception as e:
            logger.error(f"An error occurred while processing creator ID {creator_id}: {e}", exc_info=True)

    logger.info("Channel update process finished.")


def insert_channel_into_database(channel_info:dict) -> None:
    try:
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
                channel_info['created_at']
            )
        )
        
        conn.commit()
        logger.debug(f"Successfully committed channel '{channel_info['name']}' to the database.")
    except sqlite3.Error as e:
        logger.error(f"Database error while inserting channel {channel_info.get('channel_id')}: {e}", exc_info=True)
        if conn:
            conn.rollback()
    finally:
        if conn:
            conn.close()
    
def check_if_channel_exists(channel_id) -> bool:
    conn = sqlite3.connect(PATH_TO_DATABASE) 
    cur = conn.cursor()
    cur.execute("SELECT * FROM channels WHERE channel_id = ?", (channel_id,))
    existing_channel = cur.fetchone()
    conn.close()
    return existing_channel is not None
