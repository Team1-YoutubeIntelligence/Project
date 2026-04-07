import os
import logging
import sys
from apscheduler.schedulers.blocking import BlockingScheduler

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from collection import Collection

#---------------------------------------------------
#logging Configuration
#---------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - WorkerProcess - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def scheduled_job():
    """Trigger the full data update pipelin."""
    logger.info("scheduler triggered: Starting data collection run.")
    #get limit from env (default to 1 video per channel)
    limit = int(os.getenv("COLLECTION_VIDEO_LIMIT", 1))
    #calls logic from collection.py
    Collection.update_data(recent_video_fetch_limits=limit)

if __name__ == "__main__":
    interval_minutes = int(os.getenv("COLLECTION_INTERVAL_MINUTES", 360))

    logger.info(f"Worker process initialized. Frequency: every {interval_minutes} minutes.")

    scheduler = BlockingScheduler()
    scheduler.add_job(
        scheduled_job,
        trigger='interval',
        minutes = interval_minutes,
        id = 'yip_data_pipeline',
        max_instances = 1 #to prevent overlapping runs
    )
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Worker process shutting down gracefully.")