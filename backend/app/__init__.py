from app.api.Embeddings import Embedder
from app.helpers.ChannelAutoComplete import populate_cache

#Here we intilize singleton objects
embedder = Embedder()
print("Initialized Embedder singleton in __init__.py")


def get_app():
    from app.app import create_app
    return create_app()
