from typing import List, Dict, Any

from twin.db import vectors, events, identity


async def retrieve_memories(query: str, top_k: int = 5) -> List[Dict[str, Any]]:
    # Semantic search in ChromaDB
    semantic_results = vectors.search(query, top_k=top_k)

    # Get recent events that might be relevant
    recent_events = events.get_recent_events(n=20)

    # Get top concepts for context
    top_concepts = identity.get_top_concepts(n=10)

    # Filter and format semantic results
    memories = []
    for r in semantic_results:
        memories.append({
            "type": "semantic",
            "source": r["metadata"].get("source", "unknown"),
            "path": r["metadata"].get("path", ""),
            "title": r["metadata"].get("title", ""),
            "text": r["text"][:500] + ("..." if len(r["text"]) > 500 else ""),
            "relevance": r.get("distance", 0),
        })

    # Add recent events as episodic memories
    for evt in recent_events[:5]:
        memories.append({
            "type": "episodic",
            "source": evt["source"],
            "timestamp": evt["timestamp"],
            "content": evt["content"][:300],
            "summary": evt.get("summary", ""),
        })

    return memories
