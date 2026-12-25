"""Hugging Face Space entrypoint for Twiggy Genie (Gradio + FastAPI + Remote /mcp)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

# Disable Gradio SSR Node daemon so Uvicorn binds port 7860 cleanly
os.environ["GRADIO_SSR_MODE"] = "false"

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Ensure React frontend/dist exists before backend.main mounts /assets
dist_index = ROOT / "frontend" / "dist" / "index.html"
if not dist_index.exists() and (ROOT / "frontend" / "package.json").exists():
    print("[hf-boot] Building React frontend dist...", flush=True)
    subprocess.run(["npm", "install", "--no-audit", "--no-fund"], cwd=str(ROOT / "frontend"), check=True)
    subprocess.run(["npm", "run", "build"], cwd=str(ROOT / "frontend"), check=True)

import gradio as gr
import uvicorn

try:
    import spaces  # Hugging Face ZeroGPU helper
except ImportError:
    spaces = None

from backend.main import app as fastapi_app


def _echo_status(note: str) -> str:
    return note


if spaces is not None:
    _echo_status = spaces.GPU(_echo_status)


def _build_gradio_status() -> gr.Blocks:
    """Lightweight Gradio status view mounted at /gradio for Space SDK health."""
    with gr.Blocks(title="Twiggy Genie - Status") as blocks:
        gr.Markdown(
            "# Twiggy Genie — AI Food Ordering via Remote MCP\n"
            "The full React Genie web app, REST API, and Remote `/mcp` server run at `/`.\n\n"
            "- **Web App:** [Open Twiggy Genie](/)\n"
            "- **API Health:** [`/api/health`](/api/health)\n"
            "- **Remote MCP Endpoint:** `/mcp`\n"
            "- **GitHub:** https://github.com/Dheerajkr09/twiggy-genie"
        )
        txt = gr.Textbox(value="Twiggy Genie Ready", visible=False)
        out = gr.Textbox(visible=False)
        btn = gr.Button("Check", visible=False)
        btn.click(_echo_status, inputs=txt, outputs=out)
    return blocks


demo = _build_gradio_status()
app = gr.mount_gradio_app(fastapi_app, demo, path="/gradio")

# Keep catch-all SPA fallback ("/{path:path}") strictly last so /gradio is never shadowed
spa_routes = [r for r in app.router.routes if getattr(r, "path", None) == "/{path:path}"]
other_routes = [r for r in app.router.routes if getattr(r, "path", None) != "/{path:path}"]
app.router.routes[:] = other_routes + spa_routes

if __name__ == "__main__":
    port = int(os.environ.get("PORT", os.environ.get("GRADIO_SERVER_PORT", "7860")))
    uvicorn.run(app, host="0.0.0.0", port=port)
