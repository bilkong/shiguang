from .progress import progress_response
from functools import lru_cache
from typing import Literal
from fastapi import FastAPI, HTTPException, Response, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from playwright.sync_api import Error
from .models import EarlyRequest, RequestData, Render
from .service import config, public, manage_profile, Setting, generate, invoke, ROOT
from .documents import pdf, word, images, LOCK
from .revision import revise
from . import rule_center, templates
from .delivery import router as delivery_router
from .workshop import router as workshop_router

from .courses import router as courses_router
from .daily import router as daily_router
from .jobs import router as job_router, lifespan

app = FastAPI(title="拾光教研", lifespan=lifespan)
app.include_router(rule_center.router)
app.include_router(courses_router)
app.include_router(daily_router)
app.include_router(job_router)
app.include_router(delivery_router)
app.include_router(workshop_router)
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


@app.post("/api/settings/ai/{profile_id}/{action}")
def update_profile(profile_id: int, action: Literal["activate", "delete"]):
    return manage_profile(profile_id, action)


@app.post("/api/test")
async def test(setting: Setting):
    cfg = config(setting.name, setting)
    if setting.name == "ai":
        await invoke(cfg, [dict(role="user", content="请仅回复 OK")])
    else:
        refs = await invoke(cfg, query="小学数学 分数 教学设计")
        if not refs:
            raise HTTPException(422, "未获得有效搜索结果，请检查网络或换一个搜索引擎")
        return {"ok": True, "count": len(refs)}
    return {"ok": True}


app.add_api_route("/api/revise", revise, methods=["POST"])


@app.post("/api/generate")
async def generate_once(req: RequestData | EarlyRequest):
    return await generate(req)


@app.post("/api/generate/stream")
async def generate_stream(req: RequestData | EarlyRequest):
    return progress_response(req, generate)


@lru_cache(maxsize=2)
def cached_pdf(payload):
    return pdf(Render.model_validate_json(payload))


def prepare_render(req: Render):
    req = templates.standardize(req)
    library = rule_center.current()[1]
    return req.model_copy(update={'readingLayout': library.layout,
                                  'layouts': templates.resolve(req, library, req.templateIds)})


@app.post("/api/render")
def render(req: Render):
    req = prepare_render(req)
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

    app.add_api_route("/rules", frontend_page, methods=["GET"], include_in_schema=False)
    app.add_api_route("/courses", frontend_page, methods=["GET"], include_in_schema=False)
    app.add_api_route("/daily", frontend_page, methods=["GET"], include_in_schema=False)
    app.add_api_route("/tasks", frontend_page, methods=["GET"], include_in_schema=False)
    app.add_api_route("/products", frontend_page, methods=["GET"], include_in_schema=False)
    for page in ("exams", "lessons", "review", "early"):
        app.add_api_route(f"/{page}", frontend_page, methods=["GET"], include_in_schema=False)
        app.add_api_route(
            f"/{page}/preview/{{preview_id}}", frontend_page,
            methods=["GET"], include_in_schema=False,
        )
    app.mount("/", StaticFiles(directory=ROOT / "frontend/dist", html=True))
