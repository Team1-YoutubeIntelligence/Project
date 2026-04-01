from collection.services.VideosService import VideosService

CHANNEL = "UCX6b17PVsYBQ0ip5gyeme-Q"   # Veritasium channel ID
N = 3

service = VideosService()

result = service.fetch_new_videos(CHANNEL, N)

print("RESULT:", result)
