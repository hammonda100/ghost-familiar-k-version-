from abc import ABC, abstractmethod
from typing import AsyncIterator, List, Dict, Any, Optional


class LLMProvider(ABC):
    @abstractmethod
    async def chat(self, messages: List[Dict[str, str]], stream: bool = True) -> AsyncIterator[str]:
        pass

    @abstractmethod
    async def complete(self, prompt: str) -> str:
        pass
