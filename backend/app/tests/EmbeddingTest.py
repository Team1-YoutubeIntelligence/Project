from app.api.Embeddings import Embedder


def test_embedder():
    embedder = Embedder()
    texts = ["This is a test sentence.", "Another test sentence for embedding."]

    embeddings = embedder.batch_embed(texts)

    assert len(embeddings) == len(texts)
    assert len(embeddings[0]) != 0

    embedder.print_stats()

    embedder.embed_and_print(texts)

    print("Embedding tests passed.")

    
if __name__ == "__main__":
    test_embedder()