# ClickForge web prototype — Phase 1

Phase 1 adds a small FastAPI web layer around the existing ClickForge CLI. It does not replace or modify the factory pipeline.

## Local setup

From the repository root:

```bash
python -m pip install -r requirements.txt -r requirements-web.txt
git clone https://github.com/pallets/click.git upstream-click
git -C upstream-click checkout 8.5.1
python -m pip install -e ./upstream-click
uvicorn webapp.main:app --host 0.0.0.0 --port 8000
```

Open http://localhost:8000.

If the Click checkout is elsewhere, set `CLICKFORGE_CLICK_REPO=/absolute/path/to/click-checkout` before starting Uvicorn. The API only runs the preconfigured local checkout; it intentionally does not accept arbitrary repository URLs or shell commands.

## API

- `GET /api/health` — backend and target checkout readiness.
- `POST /api/generate` — start the existing deterministic `python -m forge generate` pipeline.
- `GET /api/status` — current run state and live process log.
- `GET /api/report` — download/open the report from the latest successful run.

Generation writes to `web_runs/`. The API prevents overlapping runs within one process. This in-memory job state is intended for a single-instance prototype, not multi-worker production deployment.

## Important deployment note

The generation engine needs a local Git checkout of pallets/click, pytest and the installed Click package metadata for the selected release. Harbor validation additionally needs Docker and is not exposed by this Phase 1 web API. A static GitHub Pages site cannot execute this backend; deploy the FastAPI service to a Python host with persistent disk and sufficient CPU/time for test execution before presenting the web URL as a live interactive prototype.
