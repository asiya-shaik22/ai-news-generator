
import httpx

from app.config import settings


class EmbeddingService:
    """
    Generates text embeddings using Google's Gemini API.

    Document embeddings are used when storing article chunks.
    Query embeddings are used when searching for relevant chunks.
    """

    def __init__(self):
        self.api_key = settings.gemini_api_key
        self.model = settings.embedding_model
        self.dimension = settings.embedding_dimension

        self.api_url = (
            f"https://generativelanguage.googleapis.com/v1beta/"
            f"models/{self.model}:embedContent"
        )

    async def get_embedding(
        self,
        text: str,
        task_type: str = "RETRIEVAL_DOCUMENT",
    ) -> list[float]:
        """
        Generate a Gemini embedding for the supplied text.

        task_type:
        - RETRIEVAL_DOCUMENT: For article chunks being stored.
        - RETRIEVAL_QUERY: For user search queries.
        """

        if not text or not text.strip():
            raise ValueError("Text cannot be empty.")

        payload = {
            "model": f"models/{self.model}",
            "content": {
                "parts": [{"text": text.strip()}]
            },
            "taskType": task_type,
            "outputDimensionality": self.dimension,
        }

        headers = {
            "x-goog-api-key": self.api_key,
            "Content-Type": "application/json",
        }

        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                self.api_url,
                headers=headers,
                json=payload,
            )

            response.raise_for_status()
            result = response.json()

        embedding = result["embedding"]["values"]

        if len(embedding) != self.dimension:
            raise ValueError(
                f"Expected {self.dimension} dimensions, "
                f"received {len(embedding)}."
            )

        return embedding
