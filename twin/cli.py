import os
import sys
import json
import signal
import time
import subprocess
import webbrowser
from pathlib import Path

import click

from twin.config import TWIN_DIR, load_config

PID_FILE = TWIN_DIR / "daemon.pid"


def _get_pid() -> int | None:
    if PID_FILE.exists():
        try:
            return int(PID_FILE.read_text().strip())
        except ValueError:
            return None
    return None


def _is_running(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except (OSError, ProcessLookupError):
        return False


@click.group()
def main():
    pass


@main.command()
@click.option("--port", default=7842, help="Port to run on")
@click.option("--no-browser", is_flag=True, help="Don't open browser")
def start(port: int, no_browser: bool):
    existing = _get_pid()
    if existing and _is_running(existing):
        click.echo(f"Twin is already running on port {load_config().port} (PID {existing})")
        return

    click.echo("Starting twin daemon...")
    env = os.environ.copy()
    env["TWIN_PORT"] = str(port)

    if sys.platform == "win32":
        creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        if hasattr(subprocess, "DETACHED_PROCESS"):
            creationflags |= subprocess.DETACHED_PROCESS
        proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "twin.daemon:app", "--host", "127.0.0.1", "--port", str(port)],
            creationflags=creationflags,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            cwd=str(Path(__file__).parent.parent),
        )
    else:
        proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "twin.daemon:app", "--host", "127.0.0.1", "--port", str(port)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )

    PID_FILE.write_text(str(proc.pid))
    click.echo(f"Daemon started on PID {proc.pid}")

    if not no_browser:
        time.sleep(1.5)
        webbrowser.open(f"http://localhost:{port}")


@main.command()
def stop():
    pid = _get_pid()
    if not pid:
        click.echo("Twin is not running.")
        return
    if not _is_running(pid):
        click.echo(f"Stale PID file found. Removing.")
        PID_FILE.unlink(missing_ok=True)
        return

    try:
        os.kill(pid, signal.SIGTERM)
        click.echo(f"Sent stop signal to twin (PID {pid})")
        time.sleep(0.5)
        if _is_running(pid):
            os.kill(pid, signal.SIGKILL)
            click.echo("Force killed.")
    except ProcessLookupError:
        click.echo("Process already exited.")
    PID_FILE.unlink(missing_ok=True)


@main.command()
def status():
    pid = _get_pid()
    config = load_config()
    if pid and _is_running(pid):
        click.echo(f"Twin is running on PID {pid}, port {config.port}")
        click.echo(f"Vault: {config.vault_path or 'not connected'}")
        click.echo(f"LLM: {config.llm.provider} ({config.llm.model})")
        click.echo(f"Setup complete: {config.setup_complete}")
    else:
        click.echo("Twin is stopped.")
        if PID_FILE.exists():
            PID_FILE.unlink(missing_ok=True)


@main.command()
def bootstrap():
    click.echo("Triggering personality bootstrap...")
    import httpx
    try:
        r = httpx.post("http://localhost:7842/api/setup", json={})
        click.echo(f"Bootstrap triggered: {r.status_code}")
    except Exception as e:
        click.echo(f"Error: {e}")


@main.command()
@click.confirmation_option(prompt="Are you sure you want to delete ~/.twin/ and start over?")
def reset():
    import shutil
    if TWIN_DIR.exists():
        shutil.rmtree(TWIN_DIR)
        click.echo("Deleted ~/.twin/. Run 'twin start' to begin fresh.")
    else:
        click.echo("No ~/.twin/ directory found.")


if __name__ == "__main__":
    main()
