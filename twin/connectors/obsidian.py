import re
import time
from pathlib import Path
from typing import List, Dict, Any, Optional

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler, FileModifiedEvent, FileCreatedEvent

from twin.db import vectors, events


class VaultEventHandler(FileSystemEventHandler):
    def __init__(self, vault_path: str):
        self.vault_path = Path(vault_path).expanduser()

    def on_modified(self, event):
        if not event.is_directory and event.src_path.endswith('.md'):
            self._process_file(event.src_path)

    def on_created(self, event):
        if not event.is_directory and event.src_path.endswith('.md'):
            self._process_file(event.src_path)

    def _process_file(self, path: str):
        try:
            file_path = Path(path)
            text = file_path.read_text(encoding="utf-8", errors="ignore")
            rel_path = str(file_path.relative_to(self.vault_path))
            doc_id = f"obsidian:{rel_path}"

            # Re-index in ChromaDB
            vectors.add_document(doc_id, text, {
                "source": "obsidian",
                "path": rel_path,
                "title": file_path.stem,
                "last_modified": time.time(),
            })

            # Log event
            events.log_event(
                source="obsidian",
                content=f"Note updated: {rel_path}",
                summary=text[:200],
            )
        except Exception:
            pass


class ObsidianConnector:
    def __init__(self, vault_path: str):
        self.vault_path = Path(vault_path).expanduser()
        self.observer: Optional[Observer] = None

    def start_watching(self):
        if self.observer:
            return
        handler = VaultEventHandler(str(self.vault_path))
        self.observer = Observer()
        self.observer.schedule(handler, str(self.vault_path), recursive=True)
        self.observer.start()

    def stop_watching(self):
        if self.observer:
            self.observer.stop()
            self.observer.join()
            self.observer = None

    def index_all(self):
        for md_file in self.vault_path.rglob("*.md"):
            try:
                text = md_file.read_text(encoding="utf-8", errors="ignore")
                rel_path = str(md_file.relative_to(self.vault_path))
                doc_id = f"obsidian:{rel_path}"

                # Extract metadata
                tags = re.findall(r'#([a-zA-Z0-9_/-]+)', text)
                links = re.findall(r'\[\[([^\]]+)\]\]', text)

                vectors.add_document(doc_id, text, {
                    "source": "obsidian",
                    "path": rel_path,
                    "title": md_file.stem,
                    "tags": tags,
                    "backlink_count": len(links),
                    "word_count": len(text.split()),
                    "last_modified": md_file.stat().st_mtime,
                })
            except Exception:
                continue

    def search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        results = vectors.search(query, top_k=top_k)
        output = []
        for r in results:
            if r["metadata"].get("source") == "obsidian":
                text = r["text"]
                # Extract snippet around best match (simplified)
                snippet = text[:300] + ("..." if len(text) > 300 else "")
                output.append({
                    "path": r["metadata"].get("path", ""),
                    "title": r["metadata"].get("title", ""),
                    "snippet": snippet,
                    "score": r.get("distance", 0),
                })
        return output

    def write(self, path: str, content: str, mode: str = "append"):
        target = self.vault_path / path
        timestamp = time.strftime("%Y-%m-%d %H:%M")
        block = f"\n\n---\n*twin \u00b7 {timestamp}*\n{content}\n"

        if mode == "create" or not target.exists():
            target.write_text(content, encoding="utf-8")
        else:
            with open(target, "a", encoding="utf-8") as f:
                f.write(block)

    def get_backlinks(self, note_name: str) -> List[str]:
        backlinks = []
        for md_file in self.vault_path.rglob("*.md"):
            text = md_file.read_text(encoding="utf-8", errors="ignore")
            if f"[[{note_name}]]" in text or f"[[{note_name}|" in text:
                backlinks.append(str(md_file.relative_to(self.vault_path)))
        return backlinks
