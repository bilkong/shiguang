import asyncio
import json
import shutil
import subprocess
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import HTTPException
from pydantic import BaseModel, Field


class SearchOptions(BaseModel):
    provider: Literal["openwebsearch", "tavily"] = "openwebsearch"
    engines: list[Literal["baidu", "bing", "sogou"]] = Field(
        default=["baidu", "bing"], min_length=1, max_length=3
    )
    limit: int = Field(default=5, ge=1, le=10)
    fallback: bool = False


def normalize(items, limit):
    if not isinstance(items, list):
        raise ValueError("Invalid search response")
    refs = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        url = item.get("url")
        if not isinstance(url, str):
            continue
        try:
            parsed = urlsplit(url)
            if parsed.scheme not in ("http", "https") or not parsed.hostname:
                continue
        except ValueError:
            continue
        if parsed.hostname.endswith(".baidu.com") and parsed.path == "/baidu.php":
            continue
        refs[url] = dict(
            url=url, title=str(item.get("title") or url)[:160],
            content=str(item.get("content") or item.get("description") or "")[:1200],
        )
        if len(refs) == limit:
            break
    return list(refs.values())


async def open_search(query, engines, limit):
    node = shutil.which("node")
    script = Path(__file__).with_name("open_search.mjs")
    if not node:
        raise HTTPException(503, "OpenWebSearch 需要 Node.js，请检查安装后重启项目")
    payload = json.dumps(dict(query=query, engines=list(dict.fromkeys(engines)),
                              limit=max(limit, len(engines)) + 2)).encode()
    try:
        proc = await asyncio.create_subprocess_exec(
            node, str(script), stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        try:
            output, _ = await asyncio.wait_for(proc.communicate(payload), 30)
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()
        if proc.returncode:
            raise ValueError("Search process failed")
        return normalize(json.loads(output), limit)
    except TimeoutError:
        raise HTTPException(504, "OpenWebSearch 超时，请更换搜索引擎或检查网络")
    except (OSError, ValueError, NotImplementedError):
        raise HTTPException(502, "OpenWebSearch 调用失败，请检查网络和项目依赖")


async def search_with_fallback(cfg, query, invoke):
    primary = cfg["provider"]
    backup = "tavily" if primary == "openwebsearch" else "openwebsearch"
    for provider in ([primary, backup] if cfg["fallback"] else [primary]):
        try:
            refs = await invoke({**cfg, "provider": provider}, query=query)
            if refs:
                return refs
            raise HTTPException(422, "未检索到可用资料，请调整范围或关闭联网搜索")
        except HTTPException as exc:
            if not cfg["fallback"]:
                raise
            if provider == backup:
                raise HTTPException(502, f"两种搜索服务均未成功。备用服务提示：{exc.detail}")
