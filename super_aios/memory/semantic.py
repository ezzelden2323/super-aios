"""Semantic Memory module backed by ChromaDB for persistent vector storage."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Optional

import chromadb
from pydantic import BaseModel, Field

from super_aios.config import MemoryConfig

logger = logging.getLogger(__name__)


class MemoryEntry(BaseModel):
    """A single entry in semantic memory."""

    id: str
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat())


class QueryResult(BaseModel):
    """Result from a semantic memory query."""

    id: str
    content: str
    metadata: dict[str, Any]
    distance: float


class SemanticMemory:
    """Persistent semantic memory using ChromaDB.

    Provides storage, retrieval, and semantic search over text documents.
    Memory persists across sessions via ChromaDB's built-in persistence.
    """

    def __init__(self, config: Optional[MemoryConfig] = None) -> None:
        self._config = config or MemoryConfig()
        self._client: Optional[chromadb.ClientAPI] = None
        self._collection: Optional[chromadb.Collection] = None

    def initialize(self) -> None:
        """Initialize the ChromaDB client and collection."""
        logger.info(
            "Initializing SemanticMemory with persist_directory=%s",
            self._config.persist_directory,
        )
        if self._config.persist_directory:
            self._client = chromadb.PersistentClient(
                path=self._config.persist_directory,
            )
        else:
            self._client = chromadb.EphemeralClient()
        self._collection = self._client.get_or_create_collection(
            name=self._config.collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info(
            "SemanticMemory initialized. Collection '%s' has %d entries.",
            self._config.collection_name,
            self._collection.count(),
        )

    @property
    def collection(self) -> chromadb.Collection:
        """Return the active ChromaDB collection, initializing if needed."""
        if self._collection is None:
            self.initialize()
        assert self._collection is not None
        return self._collection

    def store(
        self,
        content: str,
        memory_id: Optional[str] = None,
        metadata: Optional[dict[str, Any]] = None,
    ) -> str:
        """Store a document in semantic memory.

        Args:
            content: The text content to store.
            memory_id: Optional ID for the entry. Auto-generated if not provided.
            metadata: Optional metadata dict to attach.

        Returns:
            The ID of the stored entry.
        """
        import uuid

        entry_id = memory_id or str(uuid.uuid4())
        entry_metadata = metadata or {}
        entry_metadata["timestamp"] = datetime.utcnow().isoformat()

        self.collection.add(
            ids=[entry_id],
            documents=[content],
            metadatas=[entry_metadata],
        )
        logger.debug("Stored memory entry %s", entry_id)
        return entry_id

    def query(
        self,
        query_text: str,
        n_results: Optional[int] = None,
        where: Optional[dict[str, Any]] = None,
    ) -> list[QueryResult]:
        """Search semantic memory by similarity.

        Args:
            query_text: The text to search for.
            n_results: Maximum number of results (defaults to config max_results).
            where: Optional ChromaDB where filter.

        Returns:
            List of QueryResult objects sorted by relevance.
        """
        n = n_results or self._config.max_results
        kwargs: dict[str, Any] = {
            "query_texts": [query_text],
            "n_results": min(n, self.collection.count()) if self.collection.count() > 0 else n,
        }
        if where:
            kwargs["where"] = where

        if self.collection.count() == 0:
            return []

        results = self.collection.query(**kwargs)

        query_results: list[QueryResult] = []
        ids = results.get("ids", [[]])[0]
        documents = results.get("documents", [[]])[0]
        metadatas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]

        for i, entry_id in enumerate(ids):
            query_results.append(
                QueryResult(
                    id=entry_id,
                    content=documents[i],
                    metadata=metadatas[i] if metadatas[i] else {},
                    distance=distances[i],
                )
            )
        return query_results

    def get(self, memory_id: str) -> Optional[MemoryEntry]:
        """Retrieve a specific memory entry by ID.

        Args:
            memory_id: The ID of the entry to retrieve.

        Returns:
            MemoryEntry if found, None otherwise.
        """
        result = self.collection.get(ids=[memory_id])
        if not result["ids"]:
            return None
        return MemoryEntry(
            id=result["ids"][0],
            content=result["documents"][0] if result["documents"] else "",
            metadata=result["metadatas"][0] if result["metadatas"] else {},
        )

    def delete(self, memory_id: str) -> bool:
        """Delete a memory entry by ID.

        Args:
            memory_id: The ID of the entry to delete.

        Returns:
            True if deleted, False if not found.
        """
        existing = self.get(memory_id)
        if existing is None:
            return False
        self.collection.delete(ids=[memory_id])
        logger.debug("Deleted memory entry %s", memory_id)
        return True

    def count(self) -> int:
        """Return the total number of entries in memory."""
        return self.collection.count()

    def clear(self) -> None:
        """Clear all entries from memory."""
        if self._client is not None:
            self._client.delete_collection(self._config.collection_name)
            self._collection = self._client.get_or_create_collection(
                name=self._config.collection_name,
                metadata={"hnsw:space": "cosine"},
            )
            logger.info("Cleared all memory entries.")

    def list_entries(
        self,
        limit: int = 100,
        offset: int = 0,
    ) -> list[MemoryEntry]:
        """List memory entries with pagination.

        Args:
            limit: Maximum number of entries to return.
            offset: Number of entries to skip.

        Returns:
            List of MemoryEntry objects.
        """
        result = self.collection.get(limit=limit, offset=offset)
        entries: list[MemoryEntry] = []
        for i, entry_id in enumerate(result["ids"]):
            entries.append(
                MemoryEntry(
                    id=entry_id,
                    content=result["documents"][i] if result["documents"] else "",
                    metadata=result["metadatas"][i] if result["metadatas"] else {},
                )
            )
        return entries
