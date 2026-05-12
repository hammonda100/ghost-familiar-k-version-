import json
import re
from pathlib import Path
from typing import Dict, List, Any, Optional
from collections import Counter


def scan_for_memories() -> Dict[str, Any]:
    home = Path.home()
    memory_files = []
    conversation_exports = []
    topics = Counter()
    questions = []
    facts = []

    # Common memory file patterns
    patterns = [
        "**/memory.json",
        "**/memories.json",
        "**/*.memory.json",
        "**/context.json",
        "**/history.json",
        "**/*.jsonl",
        "**/conversations.json",
        "**/messages.json",
        "**/chat_export.json",
        "**/claude_export.json",
    ]

    search_dirs = [
        home / "Downloads",
        home / "Documents",
        home / "Desktop",
        home / ".config",
        home / "code",
        home / "projects",
        home / "dev",
    ]

    for search_dir in search_dirs:
        if not search_dir.exists():
            continue
        for pattern in patterns:
            for file_path in search_dir.rglob(pattern.replace("**/", "")):
                if not file_path.is_file():
                    continue
                if file_path.stat().st_size > 50 * 1024 * 1024:  # Skip >50MB
                    continue
                try:
                    content = file_path.read_text(encoding="utf-8", errors="ignore")
                    parsed = _try_parse_json(content)
                    if parsed:
                        memory_files.append(str(file_path))
                        extracted = _extract_from_json(parsed)
                        topics.update(extracted.get("topics", []))
                        questions.extend(extracted.get("questions", []))
                        facts.extend(extracted.get("facts", []))
                except Exception:
                    continue

    # Also scan for ChromaDB directories
    chroma_dirs = []
    for search_dir in search_dirs:
        if not search_dir.exists():
            continue
        for chroma_path in search_dir.rglob("chroma.sqlite3"):
            chroma_dirs.append(str(chroma_path.parent))

    return {
        "memory_files_found": len(memory_files),
        "memory_file_paths": memory_files[:20],
        "chroma_dirs_found": len(chroma_dirs),
        "chroma_dirs": chroma_dirs[:10],
        "topics": dict(topics.most_common(30)),
        "questions": questions[:50],
        "facts": facts[:50],
        "question_count": len(questions),
    }


def _try_parse_json(content: str) -> Optional[Any]:
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        # Try JSONL
        lines = content.strip().split("\n")
        if len(lines) > 1:
            results = []
            for line in lines[:1000]:  # Limit lines
                try:
                    results.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
            return results if results else None
        return None


def _extract_from_json(data: Any) -> Dict[str, Any]:
    topics = Counter()
    questions = []
    facts = []

    def traverse(obj, depth=0):
        if depth > 20:
            return
        if isinstance(obj, dict):
            for key, value in obj.items():
                key_lower = key.lower()
                if "topic" in key_lower or "subject" in key_lower or "theme" in key_lower:
                    if isinstance(value, str):
                        topics[value.lower()] += 1
                    elif isinstance(value, list):
                        for v in value:
                            if isinstance(v, str):
                                topics[v.lower()] += 1
                if "question" in key_lower or "query" in key_lower or "prompt" in key_lower:
                    if isinstance(value, str) and len(value) > 5:
                        questions.append(value)
                if "fact" in key_lower or "memory" in key_lower or "context" in key_lower:
                    if isinstance(value, str) and len(value) > 10:
                        facts.append(value)
                if "content" in key_lower or "text" in key_lower or "message" in key_lower:
                    if isinstance(value, str):
                        _extract_from_text(value, topics, questions, facts)
                traverse(value, depth + 1)
        elif isinstance(obj, list):
            for item in obj[:500]:  # Limit list traversal
                traverse(item, depth + 1)

    traverse(data)
    return {"topics": topics, "questions": questions, "facts": facts}


def _extract_from_text(text: str, topics: Counter, questions: List[str], facts: List[str]):
    # Extract questions
    q_matches = re.findall(r'[A-Z][^?.!]*\?', text)
    for q in q_matches:
        if 10 < len(q) < 200:
            questions.append(q)

    # Extract potential topics (capitalized phrases)
    topic_matches = re.findall(r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}\b', text)
    for t in topic_matches:
        if len(t) > 3 and t.lower() not in {"the", "and", "for", "are", "but", "not", "you", "all", "can", "had", "her", "was", "one", "our", "out", "day", "get", "has", "him", "his", "how", "its", "may", "new", "now", "old", "see", "two", "way", "who", "boy", "did", "she", "use", "her", "than", "them", "well", "were", "will", "with", "have", "this", "that", "from", "they", "know", "want", "been", "good", "much", "some", "time", "very", "when", "come", "here", "just", "like", "long", "make", "many", "over", "such", "take", "than", "them", "well", "were", "what", "your", "said", "each", "which", "their", "would", "there", "could", "other", "after", "first", "never", "these", "think", "where", "being", "every", "great", "might", "shall", "still", "those", "while", "about", "before", "right", "through", "years", "should", "little", "around", "another", "because", "between", "without", "something", "nothing", "everything", "someone", "anyone", "everyone", "myself", "himself", "herself", "itself", "ourselves", "themselves"}:
            topics[t.lower()] += 1

    # Extract declarative facts
    fact_matches = re.findall(r'([A-Z][^.!?]{20,150}\.)', text)
    for f in fact_matches:
        facts.append(f)
