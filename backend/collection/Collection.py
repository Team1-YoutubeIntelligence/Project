import app.API.TranscriptGetter as TranscriptGetter
class Collection:


    
    
    def collect(videos_per_channel=2): 
        creator_ids = get_creator_id_list_as_list()
        for creator_id in creator_ids:
            collect_transcripts_for_creator(creator_id, videos_per_channel)
        



    



def collect_claims_for_video(video_id):
    print(f"Collecting claims for video: {video_id}")



def collect_transcripts_for_creator(creator_id, videos_per_channel=2):
    #calls a method to populate the databases schemas
    #TODO: implement the method to populate the database schemas
    #populate videos, channels, transcripts

    print(f"Collecting transcripts for creator: {creator_id} with {videos_per_channel} videos per channel")


def get_creator_id_list_as_list() -> list:
    with open('creator_test_list.txt', 'r') as f:
        creators = f.read().splitlines()
    return creators