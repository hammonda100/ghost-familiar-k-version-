# Twin — Local Digital Twin Daemon

A local-first digital twin that runs as a background process, learns from your Obsidian vault, browser history, git repos, and prior AI conversations, and presents itself as an ambient presence in the browser.

## Quick Start

```bash
pip install twin-daemon
twin start
```

Then open http://localhost:7842 and follow the setup wizard.

## Commands

- `twin start` — Start daemon and open browser
- `twin stop` — Stop daemon
- `twin status` — Show running status
- `twin bootstrap` — Re-run personality bootstrap
- `twin reset` — Delete ~/.twin/ and start over

## Architecture

- **Backend**: Pure Python (FastAPI + SQLite + ChromaDB)
- **Frontend**: Vanilla JS + HTML + Canvas (no build step)
- **LLM**: Auto-detects Ollama, falls back to OpenAI/Anthropic API
- **Storage**: Everything in `~/.twin/`

## Requirements

- Python 3.10+
- Optional: Ollama running on port 11434
- Optional: Obsidian vault for personality bootstrap
