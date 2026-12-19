import logging
import httpx
from typing import Dict, Any, Optional
from ..config import OLLAMA_MODEL, OLLAMA_BASE_URL

logger = logging.getLogger("tiny_society.ollama")

class OllamaClient:
    def __init__(self, base_url: str = OLLAMA_BASE_URL, model: str = OLLAMA_MODEL):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._client: Optional[httpx.AsyncClient] = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=120.0)
        return self._client

    async def aclose(self):
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    async def generate(self, prompt: str, system: Optional[str] = None, format_json: bool = False, max_tokens: int = 120) -> str:
        payload: Dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "keep_alive": "30m",
            "options": {
                "temperature": 0.7,
                "top_p": 0.9,
                "num_ctx": 2048,
                "num_predict": max_tokens,
            }
        }
        if system:
            payload["system"] = system
        if format_json:
            payload["format"] = "json"

        # 120s timeout to allow local cold-start model load
        client = self._get_client()
        resp = await client.post(f"{self.base_url}/api/generate", json=payload)
        resp.raise_for_status()
        data = resp.json()
        return data.get("response", "")

    async def check_health(self) -> bool:
        try:
            client = self._get_client()
            resp = await client.get(f"{self.base_url}/api/tags", timeout=5.0)
            return resp.status_code == 200
        except Exception as e:
            logger.debug("Ollama health check failed: %s", e)
            return False

# Global instance
ollama_client = OllamaClient()
