"""Local product records and manual or Baidu delivery."""
import io
import json
import os
import re
import sqlite3
import time
import uuid
import zipfile
import zlib
from contextlib import contextmanager
from datetime import date
from typing import Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field, HttpUrl, model_validator

from . import service, netdisk
from .models import Render

router = APIRouter(prefix="/api/delivery")


@contextmanager
def database():
    path = service.DB.with_name("delivery.db")
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    try:
        if os.name != "nt":
            path.chmod(0o600)
        db.row_factory = sqlite3.Row
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS drive (id INTEGER PRIMARY KEY, auth BLOB)")
            db.execute("CREATE TABLE IF NOT EXISTS workshops (product INTEGER PRIMARY KEY, data BLOB)")
            db.execute("CREATE TABLE IF NOT EXISTS revised (product INTEGER PRIMARY KEY)")
            db.execute("""CREATE TABLE IF NOT EXISTS goods (
                id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, share BLOB,
                source BLOB, uploads TEXT DEFAULT '[]')""")
            db.execute("""CREATE TABLE IF NOT EXISTS production (
                id INTEGER PRIMARY KEY AUTOINCREMENT, product INTEGER, active INTEGER,
                priority INTEGER, data TEXT)""")
            db.execute('CREATE UNIQUE INDEX IF NOT EXISTS production_one ON production(product) WHERE active=1')
            yield db
    finally:
        db.close()


def unlocked(db, key):
    if db.execute('SELECT 1 FROM production WHERE product=? AND active=1', (key,)).fetchone():
        raise HTTPException(409, '该商品已有后台任务。请等待完成或取消任务后再修改。')


def encode(value):
    return netdisk.protect(json.dumps(value).encode())


def decode(value):
    return json.loads(netdisk.protect(value, decrypt=True))


class Product(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    link: HttpUrl | None = None
    pwd: str = Field(default="", max_length=32, pattern=r"^[\w-]*$")
    expires: date | None = None

    @model_validator(mode="after")
    def check(self):
        self.title = self.title.strip()
        if not self.title or (not self.link and (self.pwd or self.expires)):
            raise HTTPException(422, "请填写商品名称，并检查链接及提取码。")
        if self.link and (self.link.username or self.link.password):
            raise HTTPException(422, "链接不能包含账号或密码。")
        return self

    def share(self, upload_id=None):
        info = self.model_dump(mode="json", include={"link", "pwd", "expires"})
        return encode(dict(info, linkedUpload=upload_id))


class Brief(BaseModel):
    audience: str = ""
    goal: str = ""
    style: str = "清爽教辅"
    scale: str = "AI 决定"
    extra: str = ""
    minFiles: int | None = Field(None, ge=1, le=40, strict=True)
    maxFiles: int | None = Field(None, ge=1, le=40, strict=True)

    @model_validator(mode="after")
    def file_range(self):
        if self.minFiles and self.maxFiles and self.minFiles > self.maxFiles:
            raise ValueError("最少文件数不能超过最多文件数")
        return self


class NewProduct(Product):
    source: Render | None = None
    brief: Brief | None = None


def record(row, db=None):
    if not row:
        raise HTTPException(404, "未找到商品。")
    changed = bool(db and db.execute("SELECT 1 FROM revised WHERE product=?", (row["id"],)).fetchone())
    return dict(id=row["id"], title=row["title"], source=bool(row["source"]), changed=changed,
                uploads=json.loads(row["uploads"]), **decode(row["share"]))


def get(db, key):
    return db.execute("SELECT * FROM goods WHERE id=?", (key,)).fetchone()


@router.get("")
def listing(response: Response):
    response.headers["Cache-Control"] = "no-store"
    with database() as db:
        rows = db.execute("SELECT id,title,share,uploads,source IS NOT NULL AS source FROM goods ORDER BY id DESC")
        return [record(row, db) for row in rows]


@router.post("")
def create(product: NewProduct):
    source = zlib.compress(product.source.model_dump_json().encode()) if product.source else None
    with database() as db:
        key = db.execute("INSERT INTO goods(title,share,source) VALUES(?,?,?)",
                         (product.title, product.share(), source)).lastrowid
        if product.brief:
            from .workshop import load, store
            workspace = load(db, key)
            workspace.brief = product.brief
            store(db, key, workspace)
        return record(get(db, key), db)


@router.post("/{key:int}/save")
def save(key: int, product: Product):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        unlocked(db, key)
        current = record(get(db, key))
        if current["uploads"] and product.link and str(product.link) == current["link"]:
            linked = current["linkedUpload"]
        else:
            linked = current["uploads"][0]["id"] if current["uploads"] else None
            if product.link:
                db.execute("DELETE FROM revised WHERE product=?", (key,))
        db.execute("UPDATE goods SET title=?,share=? WHERE id=?",
                   (product.title, product.share(linked), key))
        return record(get(db, key), db)


@router.post("/{key:int}/remove")
def remove(key: int):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        unlocked(db, key)
        db.execute("DELETE FROM production WHERE product=?", (key,))
        db.execute("DELETE FROM goods WHERE id=?", (key,))
        db.execute("DELETE FROM workshops WHERE product=?", (key,))
        db.execute("DELETE FROM revised WHERE product=?", (key,))
    return {"ok": True}


class Code(BaseModel):
    code: str


@router.post("/connect")
def connect(cfg: netdisk.Credentials):
    return netdisk.start(cfg)


@router.post("/confirm")
def confirm(body: Code):
    auth = netdisk.finish(body.code)
    with database() as db:
        db.execute("INSERT OR REPLACE INTO drive VALUES(1,?)", (encode(auth),))
    return {"app": auth["app"]}


@router.post("/disconnect")
def disconnect():
    with netdisk.auth_lock:
        netdisk.pending.clear()
    with database() as db:
        db.execute("DELETE FROM drive")
    return {"app": ""}


def authorization():
    with database() as db:
        row = db.execute("SELECT auth FROM drive WHERE id=1").fetchone()
    auth = decode(row[0]) if row else {}
    return auth if auth.get("expires", 0) > time.time() + 30 else {}


@router.get("/status")
def status():
    return {"app": authorization().get("app", "")}


class Export(BaseModel):
    format: Literal["pdf", "docx", "zip", "bundle"]


def generate_file(key, fmt):
    from .main import render

    with database() as db:
        row = get(db, key)
        if fmt == "bundle":
            from .workshop import load, bundle, safe
            space = load(db, key)
    if fmt == "bundle":
        return f"SG{key:04d}-{safe(row['title'])}", bundle(space)
    if not row or not row["source"]:
        raise HTTPException(404, "该商品没有保存预览资料，请手动上传。")
    req = Render.model_validate_json(zlib.decompress(row["source"]))
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", row["title"])[:60].strip(". ")
    name = f"SG{key:04d}-{name}"
    if fmt != "zip":
        return name, render(req.model_copy(update={"output": fmt})).body
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for ext in ("pdf", "docx"):
            archive.writestr(name + "." + ext, render(req.model_copy(update={"output": ext})).body)
    return name, buffer.getvalue()


@router.post("/{key:int}/download")
def download(key: int, body: Export):
    _, data = generate_file(key, body.format)
    return Response(data, media_type="application/octet-stream", headers={"Cache-Control": "no-store"})


@router.post("/{key:int}/upload")
def upload(key: int, body: Export):
    auth = authorization()
    if not auth:
        raise HTTPException(409, "请先连接百度网盘或重新授权。")
    name, data = generate_file(key, body.format)
    folder = f"/apps/{auth['app']}/{name}-{uuid.uuid4().hex[:8]}"
    with netdisk.client() as http:
        created = netdisk.call(http, netdisk.FILE, dict(method="create", access_token=auth["token"]),
                               data=dict(path=folder, isdir=1, rtype=0))
        if created.get("path") != folder or created.get("status", 0) != 0:
            raise HTTPException(502, "未能确认商品目录，请检查网盘。")
        ext = "zip" if body.format == "bundle" else body.format
        item = netdisk.upload(http, auth["token"], f"{folder}/{name}.{ext}", data)
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        product = record(get(db, key))
        uploads = [item, *product["uploads"]]
        db.execute("UPDATE goods SET uploads=? WHERE id=?", (json.dumps(uploads), key))
        return record(get(db, key), db)
