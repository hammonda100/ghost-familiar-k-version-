from dataclasses import dataclass
from typing import Dict


@dataclass
class PersonalityVector:
    visual_vs_textual: float = 0.5
    calm_vs_restless: float = 0.5
    depth_vs_breadth: float = 0.5
    methodical_vs_exploratory: float = 0.5
    abstract_vs_concrete: float = 0.5
    solitary_vs_collaborative: float = 0.5
    confidence: float = 0.0

    def to_dict(self) -> Dict[str, float]:
        return {
            "visual_vs_textual": self.visual_vs_textual,
            "calm_vs_restless": self.calm_vs_restless,
            "depth_vs_breadth": self.depth_vs_breadth,
            "methodical_vs_exploratory": self.methodical_vs_exploratory,
            "abstract_vs_concrete": self.abstract_vs_concrete,
            "solitary_vs_collaborative": self.solitary_vs_collaborative,
            "confidence": self.confidence,
        }
