import sqlite3
import os

import torch

DATABASE_PATH = os.path.join(os.path.dirname(__file__), '..', 'databases', 'yip.db')
#used for in memory storage of channel name embeddings
channel_embeddings_cache: dict = {
    "names": [],
    "embeddings": None
}

is_cache_populated = False



#used for populating embedding cache on first query
def populate_cache():
    from app import embedder
    channel_names: list[str] = []
    conn = sqlite3.connect(DATABASE_PATH)
    cur = conn.cursor()
    cur.execute("SELECT name FROM channels")
    rows = cur.fetchall()
    for row in rows:
        channel_names.append(row[0])

    conn.close()

    if not channel_names:
        print("No channel names found in the database to populate cache.")
        return

    print(f"Populating cache with {len(channel_names)} channel names.")
    channel_embeddings_cache["names"] = channel_names
    # Pre-compute and cache embeddings as a tensor
    embeddings = embedder.batch_embed(channel_names, batch_size=32)
    channel_embeddings_cache["embeddings"] = torch.tensor(embeddings)

    global is_cache_populated
    is_cache_populated = True


#returns closest channel name to one inputted by semantics
def get_nearest_match(query:str) -> str:
    from app import embedder
    from sentence_transformers import util

    if not is_cache_populated:
        populate_cache()

    #embed the query
    query_embedding = embedder.batch_embed([query], batch_size=1)[0]
    query_embedding_tensor = torch.tensor(query_embedding)

    #batch compute distances to all cached embeddings
    all_similarities = util.cos_sim(query_embedding_tensor, channel_embeddings_cache["embeddings"])[0]

    #get index of closest match
    top_result_index = torch.argmax(all_similarities).item()
    
    #get similarity score and name of closest match
    similarity_score = all_similarities[top_result_index]
    best_match_name = channel_embeddings_cache["names"][top_result_index]

    print ("Closest match:", best_match_name, "with similarity score:", similarity_score)
    return best_match_name


def sort_results(ranked_results: list[tuple, float]) -> list[tuple, float]:
    return sorted(ranked_results, key=lambda x: x[1], reverse=True)