"""Turn text into vectors, using any OpenAI-compatible server, such as Ollama with nomic-embed-text."""
import json
import os
import urllib.request
from typing import Protocol


class Embedder(Protocol):
    def embed(self, texts: list[str], query: bool = False) -> list[list[float]]: ...


class HttpEmbedder:
    def __init__(self, url: str | None = None, model: str | None = None, key: str | None = None):
        self.url = (url or os.environ.get("EMBED_URL") or os.environ["MODEL_URL"]).rstrip("/") + "/embeddings"
        self.model = model or os.environ.get("EMBED_MODEL", "nomic-embed-text")
        self.key = key or os.environ.get("MODEL_KEY", "")

    def embed(self, texts: list[str], query: bool = False) -> list[list[float]]:
        if "nomic" in self.model:  # this model was trained with these two prefixes
            texts = [("search_query: " if query else "search_document: ") + t for t in texts]
        headers = {"Content-Type": "application/json"} | ({"Authorization": f"Bearer {self.key}"} if self.key else {})
        body = json.dumps({"model": self.model, "input": texts}).encode()
        with urllib.request.urlopen(urllib.request.Request(self.url, body, headers), timeout=120) as response:
            return [row["embedding"] for row in sorted(json.load(response)["data"], key=lambda r: r["index"])]
