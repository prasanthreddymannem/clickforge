"""ClickForge browser prototype API.

The API runs the existing CLI against a preconfigured local pallets/click checkout.
It deliberately does not accept arbitrary repository URLs or shell commands.
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
CLICK_REPO = Path(os.getenv("CLICKFORGE_CLICK_REPO", ROOT / "upstream-click")).resolve()
OUTPUT_ROOT = Path(os.getenv("CLICKFORGE_OUTPUT", ROOT / "web_runs")).resolve()
REF = os.getenv("CLICKFORGE_CLICK_REF", "8.5.1")
PYTHON = sys.executable
STATIC = Path(__file__).parent / "static"

app = FastAPI(title="ClickForge", version="0.1.0",
              description="Browser interface for the ClickForge coding-task factory")
app.mount("/static", StaticFiles(directory=STATIC), name="static")

_lock = threading.Lock()
_state: dict[str, Any] = {
    "status": "idle", "started_at": None, "finished_at": None,
    "return_code": None, "log": "", "output_dir": None,
}


class GenerateRequest(BaseModel):
    # Phase 1 exposes the deterministic, tested blueprint pipeline only.
    confirm: bool = Field(default=True)


def _run_generation() -> None:
    global _state
    run_dir = OUTPUT_ROOT / time.strftime("run-%Y%m%d-%H%M%S")
    run_dir.mkdir(parents=True, exist_ok=True)
    command = [PYTHON, "-m", "forge", "generate", "--repo", str(CLICK_REPO),
               "--ref", REF, "--out", str(run_dir)]
    with _lock:
        _state.update(status="running", started_at=time.time(), finished_at=None,
                      return_code=None, log="$ " + " ".join(command) + "\n",
                      output_dir=str(run_dir))
    try:
        proc = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, bufsize=1)
        lines: list[str] = []
        assert proc.stdout is not None
        for line in proc.stdout:
            lines.append(line)
            with _lock:
                _state["log"] = ("$ " + " ".join(command) + "\n" + "".join(lines))[-30000:]
        code = proc.wait()
        with _lock:
            _state.update(status="succeeded" if code == 0 else "failed",
                          finished_at=time.time(), return_code=code)
    except Exception as exc:
        with _lock:
            _state.update(status="failed", finished_at=time.time(),
                          return_code=-1, log=_state["log"] + f"\nERROR: {exc}")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
def health():
    return {"ok": True, "service": "clickforge", "version": app.version,
            "click_repo_configured": CLICK_REPO.is_dir(),
            "click_ref": REF}


@app.post("/api/generate")
def generate(request: GenerateRequest):
    if not request.confirm:
        raise HTTPException(status_code=400, detail="Generation was not confirmed.")
    if not CLICK_REPO.is_dir() or not (CLICK_REPO / ".git").exists():
        raise HTTPException(status_code=503,
                            detail=f"Target checkout not found at {CLICK_REPO}. Clone pallets/click and configure CLICKFORGE_CLICK_REPO.")
    if not _lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="A generation run is already active.")
    _lock.release()
    with _lock:
        if _state["status"] == "running":
            raise HTTPException(status_code=409, detail="A generation run is already active.")
        _state.update(status="queued", log="", return_code=None)
    thread = threading.Thread(target=_run_generation, daemon=True)
    thread.start()
    return {"accepted": True, "status": "queued"}


@app.get("/api/status")
def status():
    with _lock:
        return dict(_state)


@app.get("/api/report")
def report():
    with _lock:
        output_dir = _state.get("output_dir")
        state = _state.get("status")
    if state != "succeeded" or not output_dir:
        raise HTTPException(status_code=404, detail="No completed generation report is available.")
    path = Path(output_dir) / "REPORT.md"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Report file was not generated.")
    return FileResponse(path, media_type="text/markdown", filename="clickforge-report.md")
