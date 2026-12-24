
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.article import Article


# Dimension used for vector embeddings. Must match the dimension used by the embedding provider.
EMBEDDING_DIMENSION = 768


class ArticleChunk(Base):
    """
    Stores individual article text chunks and their
    vector embeddings for semantic search.
    """

    __tablename__ = "article_chunks"

    # Primary key
    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )

    # Every chunk belongs to one article.
    # ON DELETE CASCADE removes chunks when the article is deleted.
    article_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("articles.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Position of this chunk within its article.
    # Example: 0, 1, 2, 3...
    chunk_index: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    # Actual text content of this chunk.
    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    # Vector representation of the chunk.
    # Initially nullable because the embedding is generated
    # after the article and chunk are stored.
    embedding: Mapped[list[float] | None] = mapped_column(
        Vector(EMBEDDING_DIMENSION),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Many chunks belong to one article.
    article: Mapped["Article"] = relationship(
        "Article",
        back_populates="chunks",
    )

    __table_args__ = (
        # Prevent duplicate chunk positions for one article.
        UniqueConstraint(
            "article_id",
            "chunk_index",
            name="uq_article_chunk_position",
        ),

        Index("ix_article_chunks_article_id", "article_id"),

        # Enables efficient cosine similarity searches.
        Index(
            "ix_article_chunks_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={
                "embedding": "vector_cosine_ops",
            },
        ),
    )
