"""One interface for every model, so a provider can be swapped in settings.

Works with any OpenAI-compatible server: vLLM on Kaggle, Groq, or Gemini's compatible endpoint.
Set MODEL_URL, MODEL_NAME and, if needed, MODEL_KEY. Never commit a key.
"""
import json
import os
import time
import urllib.error
import urllib.request
from typing import Protocol


class ModelClient(Protocol):
    def ask(self, system: str, user: str) -> str: ...


class HttpClient:
    def __init__(self, url: str | None = None, model: str | None = None, key: str | None = None,
                 extra: dict | None = None, wait: float = 2.0):
        self.url = (url or os.environ["MODEL_URL"]).rstrip("/") + "/chat/completions"
        self.model = model or os.environ["MODEL_NAME"]
        self.key = key or os.environ.get("MODEL_KEY", "")
        self.extra = extra if extra is not None else json.loads(os.environ.get("MODEL_EXTRA", "{}"))
        self.wait = wait
        self.calls = self.tokens = 0

    def ask(self, system: str, user: str) -> str:
        return self._send(system, user)

    def look(self, system: str, user: str, image_url: str) -> str:
        """Ask about a picture. The model must be able to see, such as Qwen3.5 with its vision file."""
        return self._send(system, [{"type": "image_url", "image_url": {"url": image_url}}, {"type": "text", "text": user}])

    def _send(self, system: str, content: str | list) -> str:
        body = json.dumps({
            "model": self.model, "temperature": 0, "max_tokens": 1200,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}],
            **self.extra}).encode()
        headers = {"Content-Type": "application/json"}
        if self.key:
            headers["Authorization"] = f"Bearer {self.key}"
        for attempt in range(4):
            try:
                request = urllib.request.Request(self.url, body, headers)
                with urllib.request.urlopen(request, timeout=300) as response:
                    data = json.load(response)
                self.calls += 1
                self.tokens += data.get("usage", {}).get("total_tokens", 0)
                return data["choices"][0]["message"]["content"] or ""
            except urllib.error.HTTPError as error:
                # Retry only when the server is busy or rate limited.
                if error.code not in (429, 500, 502, 503) or attempt == 3:
                    raise
                time.sleep(self.wait * 2 ** attempt)
        raise RuntimeError("unreachable")
