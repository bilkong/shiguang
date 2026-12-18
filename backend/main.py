from .progress import progress_response
from functools import lru_cache
from fastapi import FastAPI, HTTPException, Response, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from playwright.sync_api import Error
from .models import EarlyRequest, RequestData, Render
from .service import config, public, Setting, generate, invoke, ROOT
from .documents import pdf, word, images, LOCK

app = FastAPI(title="拾光教研")
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
)


@app.middleware("http")
async def local(request: Request, call_next):
    if request.method == "POST" and (
        request.headers.get("sec-fetch-site") == "cross-site"
        or request.headers.get("content-type", "").split(";")[0] != "application/json"
    ):
        return Response(status_code=403)
    return await call_next(request)


@app.get("/api/settings")
def settings():
    return {k: public(k) for k in ["ai", "search"]}


@app.post("/api/settings")
def save(setting: Setting):
    config(setting.name, setting, True)
    return public(setting.name)


@app.post("/api/test")
async def test(setting: Setting):
    cfg = config(setting.name, setting)
    if setting.name == "ai":
        await invoke(cfg, [dict(role="user", content="请仅回复 OK")])
    else:
        await invoke(cfg, query="小学数学")
    return {"ok": True}


@app.post("/api/generate")
async def generate_once(req: RequestData | EarlyRequest):
    return await generate(req)


@app.post("/api/generate/stream")
async def generate_stream(req: RequestData | EarlyRequest):
    return progress_response(req, generate)


@lru_cache(maxsize=2)
def cached_pdf(payload):
    return pdf(Render.model_validate_json(payload))


@app.post("/api/render")
def render(req: Render):
    if req.output == "docx":
        with LOCK:
            data = word(req)
        mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    else:
        try:
            data = cached_pdf(
                req.model_copy(update={"output": "pdf", "page": 1}).model_dump_json()
            )
        except Error as exc:
            raise HTTPException(
                500,
                "排版失败，请确认已安装 Chrome / Edge，并在 frontend 运行 npm install",
            ) from exc
        mime = "application/pdf"
        if req.output != "pdf":
            data = images(data, req.page if req.output == "png" else None)
            mime = "image/png" if req.output == "png" else "application/zip"
    return Response(data, media_type=mime, headers={"Cache-Control": "no-store"})


if (ROOT / "frontend/dist").exists():
    def frontend_page():
        return FileResponse(ROOT / "frontend/dist/index.html")

    for page in ("exams", "lessons", "review", "early"):
        app.add_api_route(f"/{page}", frontend_page, methods=["GET"], include_in_schema=False)
        app.add_api_route(
            f"/{page}/preview/{{preview_id}}", frontend_page,
            methods=["GET"], include_in_schema=False,
        )
    app.mount("/", StaticFiles(directory=ROOT / "frontend/dist", html=True))
