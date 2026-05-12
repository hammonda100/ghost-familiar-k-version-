import os
import sys
import json
import asyncio
import webbrowser
import importlib.util
from pathlib import Path
from contextlib import asynccontextmanager
from typing import Optional, List, Dict, Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware

# Internal imports
from twin.config import load_config, save_config, TwinConfig, TWIN_DIR
from twin.db import events, vectors
from twin.llm.ollama import OllamaProvider
from twin.llm.api import APIProvider

# Determine static directory
STATIC_DIR = Path(__file__).parent / "static"

# Global state
active_ws_connections: List[WebSocket] = []
bootstrap_task: Optional[asyncio.Task] = None
bootstrap_progress: Dict[str, Any] = {"step": "idle", "percent": 0}


class ConnectionManager:
    def __init__(self):
        self.active: List[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket):
        if ws in self.active:
            self.active.remove(ws)

    async def broadcast(self, message: str):
        for ws in self.active:
            try:
                await ws.send_text(message)
            except Exception:
                pass


ws_manager = ConnectionManager()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    events.init_schema()
    yield
    # Shutdown
    for ws in ws_manager.active:
        try:
            await ws.close()
        except Exception:
            pass


app = FastAPI(title="Twin Daemon", lifespan=lifespan)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files at /static
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


# ─── Routes ───

@app.get("/")
async def serve_index():
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/status")
async def api_status():
    config = load_config()
    ollama = OllamaProvider()
    ollama_available = await ollama.check_available()
    return {
        "running": True,
        "setup_complete": config.setup_complete,
        "port": config.port,
        "vault_connected": config.vault_path is not None and Path(config.vault_path).exists(),
        "ollama_available": ollama_available,
        "llm_provider": config.llm.provider,
        "llm_model": config.llm.model,
        "bootstrap_progress": bootstrap_progress,
    }


@app.post("/api/setup")
async def api_setup(payload: Dict[str, Any]):
    config = load_config()
    if "vault_path" in payload:
        config.vault_path = payload["vault_path"]
    if "llm" in payload:
        config.llm.provider = payload["llm"].get("provider", "ollama")
        config.llm.model = payload["llm"].get("model", "llama3")
        config.llm.api_key = payload["llm"].get("api_key")
        config.llm.base_url = payload["llm"].get("base_url", "http://localhost:11434")
    if "screen_observation" in payload:
        config.screen_observation = payload["screen_observation"]
    config.setup_complete = True
    save_config(config)

    # Trigger bootstrap in background
    global bootstrap_task
    if bootstrap_task is None or bootstrap_task.done():
        bootstrap_task = asyncio.create_task(_run_bootstrap(config))

    return {"status": "ok", "setup_complete": True}


async def _run_bootstrap(config: TwinConfig):
    global bootstrap_progress
    try:
        from twin.bootstrap.runner import BootstrapRunner
        runner = BootstrapRunner(config)
        async for update in runner.run():
            bootstrap_progress.update(update)
            await ws_manager.broadcast(json.dumps({"type": "bootstrap", "data": update}))
    except Exception as e:
        bootstrap_progress = {"step": f"error: {e}", "percent": 0}
        await ws_manager.broadcast(json.dumps({"type": "bootstrap", "data": bootstrap_progress}))


@app.get("/api/setup/progress")
async def api_setup_progress(request: Request):
    async def event_generator():
        last = None
        while True:
            if bootstrap_progress != last:
                last = dict(bootstrap_progress)
                yield f"data: {json.dumps(last)}\n\n"
            if bootstrap_progress.get("percent") == 100:
                break
            await asyncio.sleep(0.5)
    return StreamingResponse(event_generator(), media_type="text/event-stream")


@app.get("/api/identity")
async def api_identity():
    identity_path = TWIN_DIR / "identity.json"
    if identity_path.exists():
        with open(identity_path) as f:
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


@app.get("/api/concepts")
async def api_concepts(limit: int = 20):
    return {"concepts": events.get_concepts(limit)}


@app.post("/api/chat")
async def api_chat(payload: Dict[str, Any]):
    message = payload.get("message", "")
    config = load_config()

    # Build LLM provider
    if config.llm.provider == "ollama":
        llm = OllamaProvider(base_url=config.llm.base_url, model=config.llm.model)
    else:
        llm = APIProvider(
            provider=config.llm.provider,
            api_key=config.llm.api_key or "",
            model=config.llm.model,
            base_url=config.llm.base_url
        )

    # Build system prompt
    from twin.twin_core.response import build_system_prompt
    system_prompt = await build_system_prompt()

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": message}
    ]

    async def stream_response():
        async for token in llm.chat(messages, stream=True):
            yield token

    return StreamingResponse(stream_response(), media_type="text/plain")


@app.get("/api/context")
async def api_context():
    from twin.twin_core.context import assemble_context
    return await assemble_context()


@app.post("/api/obsidian/search")
async def api_obsidian_search(payload: Dict[str, Any]):
    query = payload.get("query", "")
    from twin.connectors.obsidian import ObsidianConnector
    config = load_config()
    if not config.vault_path:
        return {"results": []}
    conn = ObsidianConnector(config.vault_path)
    return {"results": conn.search(query)}


@app.post("/api/obsidian/write")
async def api_obsidian_write(payload: Dict[str, Any]):
    path = payload.get("path", "")
    content = payload.get("content", "")
    mode = payload.get("mode", "append")
    from twin.connectors.obsidian import ObsidianConnector
    config = load_config()
    if not config.vault_path:
        return {"error": "No vault configured"}
    conn = ObsidianConnector(config.vault_path)
    conn.write(path, content, mode)
    return {"status": "ok"}


@app.get("/api/events/recent")
async def api_events_recent(n: int = 20):
    return {"events": events.get_recent_events(n)}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            # Echo or handle commands
            if data.startswith("ping"):
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)


def start_daemon(port: int = 7842, open_browser: bool = True):
    import uvicorn
    if open_browser:
        asyncio.get_event_loop().call_later(1.5, lambda: webbrowser.open(f"http://localhost:{port}"))
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="info")
