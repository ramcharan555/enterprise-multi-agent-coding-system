import numpy as np
from app.embedding.encoder import CodeEmbedder


class QueryEncoder:

    def __init__(self):
        self.embedder = CodeEmbedder()

    def encode(self, text):
        return np.asarray(self.embedder.encode([text])[0], dtype=np.float32)
