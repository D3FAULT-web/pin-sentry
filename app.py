import asyncio
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.templating import Jinja2Templates
from starlette.middleware.trustedhost import TrustedHostMiddleware

from core import scan

templates = Jinja2Templates(directory=Path(__file__).parent / "templates")


async def refresh(app):
    mode = os.getenv("MODE", "simulate")
    try:
        if mode == "simulate":
            result = await scan(simulate=True)
        elif mode == "live":
            result = await scan(Path(os.getenv("INPUT", "/input")), Path(os.getenv("BASELINE", "/policy.json")))
        else:
            raise ValueError("Invalid mode")
    except (ValueError, OSError, RecursionError):
        result = dict(status="error", files=0, total=0, findings=[], counts={})
    for item in result["findings"]:
        item["file"] = f"File {app.state.ids.setdefault(item['file'], len(app.state.ids)+1)}"
    app.state.ids.clear()
    result.update(mode=mode if mode in ("live", "simulate") else "invalid",
                  checked=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    app.state.report = result


@asynccontextmanager
async def lifespan(app):
    interval = max(2, int(os.getenv("INTERVAL", "15")))
    app.state.ids = {}
    await refresh(app)

    async def poll():
        while True:
            await asyncio.sleep(interval)
            await refresh(app)

    task = asyncio.create_task(poll())
    try:
        yield
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])


@app.get("/api/report")
async def report(request: Request):
    return request.app.state.report


@app.get("/")
@app.get("/panel")
async def page(request: Request):
    name = "panel.html" if request.url.path == "/panel" else "index.html"
    return templates.TemplateResponse(request, name, {"r": request.app.state.report},
                                      headers={"Cache-Control": "no-store", "X-Frame-Options": "DENY"})
