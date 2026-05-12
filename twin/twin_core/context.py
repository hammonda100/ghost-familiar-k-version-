import json
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List

from twin.config import load_config
from twin.db import events, identity


async def assemble_context() -> Dict[str, Any]:
    config = load_config()

    # Recent events (last 2 hours)
    recent_events = events.get_events_since(minutes=120)

    # Top concepts
    top_concepts = identity.get_top_concepts(10)

    # Current traits
    traits = identity.get_traits()

    # Vault connection status
    vault_status = "connected" if config.vault_path else "disconnected"

    # Time context
    now = datetime.now(timezone.utc)
    time_of_day = _get_time_of_day(now)

    return {
        "timestamp": now.isoformat(),
        "time_of_day": time_of_day,
        "vault_status": vault_status,
        "recent_events": recent_events[:20],
        "top_concepts": top_concepts,
        "traits": traits,
        "llm_provider": config.llm.provider,
        "llm_model": config.llm.model,
    }


def _get_time_of_day(dt: datetime) -> str:
    hour = dt.hour
    if 5 <= hour < 12:
        return "morning"
    elif 12 <= hour < 17:
        return "afternoon"
    elif 17 <= hour < 22:
        return "evening"
    else:
        return "night"
