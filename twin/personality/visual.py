from typing import Dict, Any, Tuple


VISUAL_FORMS = [
    "breathing_glyph",
    "particle_field",
    "flow_field",
    "topology_graph",
    "typographic_orbit",
    "weather_field",
    "cellular_growth",
    "oscilloscope",
]


def select_form(traits: Dict[str, float]) -> Tuple[str, Dict[str, float]]:
    v = traits.get("visual_vs_textual", 0.5)
    c = traits.get("calm_vs_restless", 0.5)
    d = traits.get("depth_vs_breadth", 0.5)
    m = traits.get("methodical_vs_exploratory", 0.5)
    a = traits.get("abstract_vs_concrete", 0.5)
    s = traits.get("solitary_vs_collaborative", 0.5)

    # Scoring each form
    scores = {}

    # breathing_glyph: calm + textual
    scores["breathing_glyph"] = (1 - c) * 0.6 + (1 - v) * 0.4

    # particle_field: restless + visual
    scores["particle_field"] = c * 0.6 + v * 0.4

    # flow_field: exploratory + organic
    scores["flow_field"] = m * 0.5 + (1 - c) * 0.3 + a * 0.2

    # topology_graph: systemic + structural
    scores["topology_graph"] = (1 - m) * 0.4 + d * 0.4 + (1 - a) * 0.2

    # typographic_orbit: textual + minimal
    scores["typographic_orbit"] = (1 - v) * 0.7 + (1 - c) * 0.3

    # weather_field: calm + ambient
    scores["weather_field"] = (1 - c) * 0.7 + (1 - v) * 0.3

    # cellular_growth: biology/nature domains (abstract + depth)
    scores["cellular_growth"] = a * 0.5 + d * 0.5

    # oscilloscope: technical + code-heavy
    scores["oscilloscope"] = (1 - a) * 0.5 + (1 - v) * 0.3 + m * 0.2

    # Override for strong signals
    if c > 0.7 and v > 0.6:
        form = "particle_field"
    elif c < 0.3 and v < 0.4:
        form = "breathing_glyph"
    elif m > 0.7 and d > 0.6:
        form = "flow_field"
    elif (1 - m) > 0.7 and d > 0.6:
        form = "topology_graph"
    elif v < 0.3 and (1 - c) > 0.6:
        form = "typographic_orbit"
    elif (1 - c) > 0.7 and v < 0.5:
        form = "weather_field"
    elif a > 0.7 and d > 0.6:
        form = "cellular_growth"
    elif (1 - a) > 0.7 and v < 0.5:
        form = "oscilloscope"
    else:
        form = max(scores, key=scores.get)

    # Derive visual params
    speed = c  # restless = faster
    density = d  # depth = denser
    color_temperature = 0.5
    if (1 - a) > 0.6:  # technical/concrete = cooler
        color_temperature = 0.3
    elif a > 0.6:  # abstract = warmer
        color_temperature = 0.7
    complexity = (a + d) / 2  # abstract + depth = more complex

    return form, {
        "speed": round(min(max(speed, 0.1), 0.9), 2),
        "density": round(min(max(density, 0.1), 0.9), 2),
        "color_temperature": round(min(max(color_temperature, 0.1), 0.9), 2),
        "complexity": round(min(max(complexity, 0.1), 0.9), 2),
    }
