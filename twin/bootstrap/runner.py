import json
import asyncio
from datetime import datetime, timezone
from pathlib import Path
from typing import AsyncIterator, Dict, Any

from twin.config import TwinConfig, TWIN_DIR
from twin.db import events, vectors
from twin.bootstrap.obsidian import analyze_vault
from twin.bootstrap.browser import analyze_browser_history
from twin.bootstrap.conversations import scan_for_memories
from twin.bootstrap.git import analyze_git_repos
from twin.personality.inference import infer_personality
from twin.personality.visual import select_form


class BootstrapRunner:
    def __init__(self, config: TwinConfig):
        self.config = config
        self.signals: Dict[str, Any] = {}

    async def run(self) -> AsyncIterator[Dict[str, Any]]:
        steps = [
            ("Scanning Obsidian vault", self._step_obsidian, 15),
            ("Reading browser history", self._step_browser, 25),
            ("Scanning agent memories", self._step_memories, 35),
            ("Analyzing git repositories", self._step_git, 50),
            ("Scanning conversation exports", self._step_conversations, 60),
            ("Inferring personality", self._step_personality, 80),
            ("Selecting visual form", self._step_visual, 95),
            ("Finalizing", self._step_finalize, 100),
        ]

        for label, step_fn, percent in steps:
            yield {"step": label, "percent": percent - 5}
            try:
                await asyncio.to_thread(step_fn)
            except Exception as e:
                yield {"step": f"{label} (skipped: {e})", "percent": percent}
                continue
            yield {"step": label, "percent": percent}
            await asyncio.sleep(0.1)

    def _step_obsidian(self):
        if not self.config.vault_path:
            return
        result = analyze_vault(self.config.vault_path)
        self.signals["obsidian"] = result
        # Index vault in ChromaDB
        if "error" not in result:
            vault = Path(self.config.vault_path).expanduser()
            for md_file in vault.rglob("*.md"):
                try:
                    text = md_file.read_text(encoding="utf-8", errors="ignore")
                    rel_path = str(md_file.relative_to(vault))
                    doc_id = f"obsidian:{rel_path}"
                    vectors.add_document(doc_id, text, {
                        "source": "obsidian",
                        "path": rel_path,
                        "title": md_file.stem,
                    })
                except Exception:
                    continue

    def _step_browser(self):
        result = analyze_browser_history()
        self.signals["browser"] = result

    def _step_memories(self):
        result = scan_for_memories()
        self.signals["memories"] = result

    def _step_git(self):
        result = analyze_git_repos()
        self.signals["git"] = result

    def _step_conversations(self):
        # Already covered by scan_for_memories, but can add more specific logic
        self.signals["conversations"] = self.signals.get("memories", {})

    def _step_personality(self):
        traits, confidence = infer_personality(self.signals)
        self.signals["traits"] = traits
        self.signals["confidence"] = confidence

    def _step_visual(self):
        traits = self.signals.get("traits", {})
        form_name, visual_params = select_form(traits)
        self.signals["visual_form"] = form_name
        self.signals["visual_params"] = visual_params

    def _step_finalize(self):
        identity = {
            "version": 1,
            "bootstrapped_at": datetime.now(timezone.utc).isoformat(),
            "traits": self.signals.get("traits", {}),
            "visual_form": self.signals.get("visual_form", "breathing_glyph"),
            "visual_params": self.signals.get("visual_params", {
                "speed": 0.5, "density": 0.5, "color_temperature": 0.5, "complexity": 0.5
            }),
            "top_concepts": self._get_top_concepts(),
            "confidence": self.signals.get("confidence", 0.0),
        }
        identity_path = TWIN_DIR / "identity.json"
        with open(identity_path, "w") as f:
            json.dump(identity, f, indent=2)

        # Log bootstrap event
        events.log_event(
            source="bootstrap",
            content="Personality bootstrap completed",
            summary=f"Visual form: {identity['visual_form']}, confidence: {identity['confidence']:.2f}",
        )

    def _get_top_concepts(self) -> list:
        concepts = []
        obs = self.signals.get("obsidian", {})
        if "top_concepts" in obs:
            concepts.extend([{"label": c[0], "weight": c[1]} for c in obs["top_concepts"][:15]])
        mem = self.signals.get("memories", {})
        if "topics" in mem:
            for topic, count in mem["topics"].items():
                concepts.append({"label": topic, "weight": float(count)})
        # Deduplicate and sort
        seen = set()
        unique = []
        for c in sorted(concepts, key=lambda x: x["weight"], reverse=True):
            if c["label"] not in seen:
                seen.add(c["label"])
                unique.append(c)
        return unique[:20]
