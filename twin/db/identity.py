import json
from pathlib import Path
from typing import Dict, Any, List, Optional

from twin.config import TWIN_DIR
from twin.db import events

IDENTITY_PATH = TWIN_DIR / "identity.json"


def load_identity() -> Dict[str, Any]:
    if IDENTITY_PATH.exists():
        with open(IDENTITY_PATH, "r") as f:
            return json.load(f)
    return {
        "version": 1,
        "bootstrapped_at": None,
        "traits": {k: 0.5 for k in [
            "visual_vs_textual", "calm_vs_restless", "depth_vs_breadth",
            "methodical_vs_exploratory", "abstract_vs_concrete", "solitary_vs_collaborative"
        ]},
        "visual_form": "breathing_glyph",
        "visual_params": {"speed": 0.5, "density": 0.5, "color_temperature": 0.5, "complexity": 0.5},
        "top_concepts": [],
        "confidence": 0.0,
    }


def save_identity(identity: Dict[str, Any]) -> None:
    with open(IDENTITY_PATH, "w") as f:
        json.dump(identity, f, indent=2)


def update_trait(trait: str, value: float, confidence: float) -> None:
    identity = load_identity()
    identity["traits"][trait] = value
    identity["confidence"] = max(identity.get("confidence", 0), confidence)
    save_identity(identity)


def add_concept(label: str, weight: float = 1.0) -> None:
    identity = load_identity()
    concepts = identity.get("top_concepts", [])
    # Check if exists
    for c in concepts:
        if c["label"] == label:
            c["weight"] = max(c["weight"], weight)
            break
    else:
        concepts.append({"label": label, "weight": weight})
    concepts.sort(key=lambda x: x["weight"], reverse=True)
    identity["top_concepts"] = concepts[:30]
    save_identity(identity)
    # Also update SQLite
    import uuid
    events.upsert_concept(str(uuid.uuid4()), label, weight)


def get_top_concepts(n: int = 10) -> List[Dict[str, Any]]:
    identity = load_identity()
    return identity.get("top_concepts", [])[:n]


def get_traits() -> Dict[str, float]:
    identity = load_identity()
    return identity.get("traits", {})
