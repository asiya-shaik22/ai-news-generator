import asyncio
from app.services.embedding_service import EmbeddingService

async def test():
    emb = await EmbeddingService().get_embedding("Artificial intelligence in healthcare")
    print("vector length:", len(emb))
    print(emb[:10])

asyncio.run(test())