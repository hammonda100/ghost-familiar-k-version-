from abc import ABC, abstractmethod
from typing import List, Dict, Any


class Connector(ABC):
    @abstractmethod
    def read(self, path: str) -> str:
        pass

    @abstractmethod
    def write(self, path: str, content: str, mode: str = "append") -> None:
        pass

    @abstractmethod
    def search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        pass

    @abstractmethod
    def subscribe(self, callback) -> None:
        pass
