import os
from typing import AsyncIterator, List, Dict, Any, Optional
import httpx

from .base import LLMProvider


class APIProvider(LLMProvider):
    def __init__(self, provider: str, api_key: str, model: str, base_url: Optional[str] = None):
        self.provider = provider.lower()
        self.api_key = api_key
        self.model = model
        self.base_url = base_url
        self.client = httpx.AsyncClient(timeout=120.0)

    async def chat(self, messages: List[Dict[str, str]], stream: bool = True) -> AsyncIterator[str]:
        if self.provider == "openai":
            url = self.base_url or "https://api.openai.com/v1/chat/completions"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": self.model,
                "messages": messages,
                "stream": True
            }
            async with self.client.stream("POST", url, headers=headers, json=payload) as response:
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data = line[6:]
                        if data.strip() == "[DONE]":
                            break
                        try:
                            import json
                            parsed = json.loads(data)
                            delta = parsed["choices"][0].get("delta", {})
                            if "content" in delta:
                                yield delta["content"]
                        except (json.JSONDecodeError, KeyError):
                            continue

        elif self.provider == "anthropic":
            url = self.base_url or "https://api.anthropic.com/v1/messages"
            headers = {
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json"
            }
            # Convert messages to Anthropic format
            system_msg = ""
            user_msgs = []
            for msg in messages:
                if msg["role"] == "system":
                    system_msg = msg["content"]
                else:
                    user_msgs.append(msg)

            payload = {
                "model": self.model,
                "max_tokens": 4096,
                "messages": user_msgs,
                "system": system_msg,
                "stream": True
            }
            async with self.client.stream("POST", url, headers=headers, json=payload) as response:
                async for line in response.aiter_lines():
                    if not line:
                        continue
                    try:
                        import json
                        parsed = json.loads(line)
                        if parsed.get("type") == "content_block_delta":
                            yield parsed["delta"].get("text", "")
                    except (json.JSONDecodeError, KeyError):
                        continue

    async def complete(self, prompt: str) -> str:
        messages = [{"role": "user", "content": prompt}]
        result = []
        async for chunk in self.chat(messages, stream=False):
            result.append(chunk)
        return "".join(result)
