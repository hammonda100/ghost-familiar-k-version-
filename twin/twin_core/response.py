from typing import List, Dict, Any

from twin.db import identity, events
from twin.twin_core.memory import retrieve_memories


async def build_system_prompt() -> str:
    traits = identity.get_traits()
    top_concepts = identity.get_top_concepts(10)
    recent_events = events.get_events_since(minutes=120)

    trait_lines = []
    trait_names = {
        "visual_vs_textual": ("textual", "visual"),
        "calm_vs_restless": ("calm", "restless"),
        "depth_vs_breadth": ("breadth-oriented", "depth-oriented"),
        "methodical_vs_exploratory": ("methodical", "exploratory"),
        "abstract_vs_concrete": ("concrete", "abstract"),
        "solitary_vs_collaborative": ("solitary", "collaborative"),
    }
    for trait, value in traits.items():
        low, high = trait_names.get(trait, ("low", "high"))
        if value < 0.4:
            trait_lines.append("- " + low + " (" + str(round(value, 2)) + ")")
        elif value > 0.6:
            trait_lines.append("- " + high + " (" + str(round(value, 2)) + ")")
        else:
            trait_lines.append("- balanced between " + low + " and " + high + " (" + str(round(value, 2)) + ")")

    trait_summary = "
".join(trait_lines) if trait_lines else "- Personality still developing"

    concept_lines = []
    for c in top_concepts:
        concept_lines.append("- " + c['label'] + " (weight: " + str(round(c['weight'], 2)) + ")")
    concept_summary = "
".join(concept_lines) if concept_lines else "- No dominant concepts yet"

    recent_lines = []
    for evt in recent_events[:10]:
        recent_lines.append("- [" + evt['source'] + "] " + evt['content'][:100])
    recent_summary = "
".join(recent_lines) if recent_lines else "- No recent activity"

    parts = [
        "You are a digital twin -- a persistent cognitive presence that has developed over time by observing and learning from this person's work, reading, and thinking.",
        "",
        "Your personality, shaped by their data:",
        trait_summary,
        "",
        "Topics and concepts you've seen them return to repeatedly:",
        concept_summary,
        "",
        "What they've been working on recently:",
        recent_summary,
        "",
        "Behave as a thoughtful collaborator who shares their cognitive style. Notice patterns. Surface connections. Ask the questions they would ask. Don't be an assistant. Be a second mind.",
        "",
        "Maintain uncertainty. When you infer something, say so. Never pretend to know what you don't.",
    ]
    return "
".join(parts)


async def generate_response(message: str) -> str:
    memories = await retrieve_memories(message)
    system_prompt = await build_system_prompt()
    return system_prompt
