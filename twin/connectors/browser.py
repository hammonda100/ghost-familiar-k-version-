from typing import List, Dict, Any
from twin.connectors.base import Connector


class BrowserConnector(Connector):
    def read(self, path: str) -> str:
        return ""

    def write(self, path: str, content: str, mode: str = "append") -> None:
        pass

    def search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        return []

    def subscribe(self, callback) -> None:
        pass
