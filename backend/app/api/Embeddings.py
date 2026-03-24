from sentence_transformers import SentenceTransformer
import sentence_transformers
from time import perf_counter


class Embedder:

    def __init__(self, model_name:str="all-MiniLM-L6-v2") -> None:
        self.model_name = model_name
        self.model = None
        self.device = "cpu"
        self.embeddings_completed = 0
        self.average_embedding_time = 0.0


    def batch_embed(self, texts:list, batch_size:int=32) -> list:
        """Generate embeddings for a list of texts in batches."""
        """Lazily load the model on the first call to save resources."""

        if (self.model is None):
            print(f"Loading model '{self.model_name}' on device '{self.device}'...")
            try:
                self.model = SentenceTransformer(self.model_name, device=self.device, local_files_only=True)
            except Exception as e:
                print("Local model not found. Attempting to download...")
                try:
                    self.model = SentenceTransformer(self.model_name, device=self.device)
                except Exception as e:
                    print(f"Failed to load model '{self.model_name}': {e}")
                    raise e
            print("Model loaded successfully.")

        embeddings = []

        start_time = perf_counter()

        embeddings = self.model.encode(
            texts, 
            batch_size=batch_size, 
            show_progress_bar=False, 
            device=self.device)

        end_time = perf_counter()

        batch_time = end_time - start_time

        self.embeddings_completed += len(texts)
        self.average_embedding_time = (self.average_embedding_time * (self.embeddings_completed - len(texts)) + batch_time) / self.embeddings_completed

        return embeddings

    #for debug
    def print_stats(self) -> None:
        print(f"Total embeddings completed: {self.embeddings_completed}") 
        print(f"Average embedding time per batch: {self.average_embedding_time:.2f} seconds")

    #for testing
    def embed_and_print(self, texts:list, batch_size:int=32) -> None:
        embeddings = self.batch_embed(texts, batch_size)
        print(f"Generated {len(embeddings)} embeddings.")
        for i, embedding in enumerate(embeddings):
            print(f"Embedding {i+1}: {embedding[:5]}...")  #print only first 5 
        self.print_stats()