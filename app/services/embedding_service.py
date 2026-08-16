from sentence_transformers import SentenceTransformer


class EmbeddingService:
    """
    Local lightweight embedding model.
    Converts text into semantic vectors for RAG retrieval.
    """

    def __init__(self):
        self.model = SentenceTransformer("all-MiniLM-L6-v2")

    async def get_embedding(self, text: str) -> list[float]:

        try:
            if not text or not text.strip():
                text = "general news"

            vector = self.model.encode(text)

            return vector.tolist()

        except Exception as e:
            raise Exception(f"Local embedding generation failed: {str(e)}")