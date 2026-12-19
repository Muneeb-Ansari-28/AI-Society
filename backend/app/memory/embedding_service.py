import hashlib
import logging
import threading
import httpx
from typing import List, Optional, Dict
from ..config import OLLAMA_BASE_URL, EMBEDDING_MODEL

logger = logging.getLogger("tiny_society.embedding")

class EmbeddingService:
    """
    Connects to local Ollama instance running nomic-embed-text
    to generate 768-dimensional semantic embeddings for agent memories.
    Includes a thread-safe in-memory cache to optimize performance and prevent repeated calls.
    """
    def __init__(self, base_url: str = OLLAMA_BASE_URL, model: str = EMBEDDING_MODEL):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._cache: Dict[str, List[float]] = {}
        self._max_cache_size = 2000
        self._sync_client: Optional[httpx.Client] = None
        self._lock = threading.Lock()

    def _get_sync_client(self) -> httpx.Client:
        with self._lock:
            if self._sync_client is None or self._sync_client.is_closed:
                self._sync_client = httpx.Client(timeout=30.0)
            return self._sync_client

    def close(self):
        with self._lock:
            if self._sync_client is not None and not self._sync_client.is_closed:
                self._sync_client.close()
                self._sync_client = None

    def _cache_key(self, text: str) -> str:
        return hashlib.md5(text.strip().lower().encode("utf-8")).hexdigest()

    def get_embedding_sync(self, text: str) -> Optional[List[float]]:
        cleaned = text.strip()
        if not cleaned:
            return None

        key = self._cache_key(cleaned)
        with self._lock:
            cached = self._cache.get(key)
            if cached is not None:
                return cached

        try:
            client = self._get_sync_client()
            resp = client.post(
                f"{self.base_url}/api/embeddings",
                json={"model": self.model, "prompt": cleaned},
            )
            if resp.status_code == 200:
                data = resp.json()
                embedding = data.get("embedding", [])
                if embedding:
                    with self._lock:
                        if len(self._cache) >= self._max_cache_size:
                            keys_to_remove = list(self._cache.keys())[:1000]
                            for k in keys_to_remove:
                                self._cache.pop(k, None)
                        self._cache[key] = embedding
                    return embedding
        except Exception as e:
            logger.warning("Failed sync embedding generation for '%s...': %s", cleaned[:30], e)
        return None

# Singleton instance
embedding_service = EmbeddingService()
