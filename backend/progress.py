"""Stream stages and public output statistics, never model reasoning or partial answers."""

import asyncio
import json
import logging
import re
from time import monotonic
from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from .models import EarlyRequest, RequestData
from .review_limits import MAX_RAW


async def stream_chat(client, url, headers, payload, notify, *, review=False):
    async with client.stream(
        "POST", url, headers=headers, json={**payload, "stream": True}
    ) as response:
        if response.status_code in (400, 405, 406, 415, 422, 501):
            # Some otherwise compatible gateways only implement regular completions.
            notify(fallback=True)
            return None
        response.raise_for_status()
        if "application/json" in response.headers.get("content-type", ""):
            choice = json.loads(await response.aread())["choices"][0]
            if not review and choice.get("finish_reason") == "length":
                raise HTTPException(502, "AI 输出达到模型长度上限，请减小每批内容。")
            return choice["message"]["content"]
        text = ""
        last = 0

        def publish():
            headings = re.findall(r'"heading"\s*:\s*("(?:[^"\\]|\\.)*")', text)
            # A partial or malformed heading must not abort receipt of the full response.
            try:
                heading = json.loads(headings[-1])[:48] if headings else ""
            except json.JSONDecodeError:
                heading = ""
            notify(chars=len(text), heading=heading)

        async for line in response.aiter_lines():
            if not line.startswith("data:"):
                continue
            raw = line[5:].strip()
            if raw == "[DONE]":
                break
            if not raw:
                continue
            event = json.loads(raw)
            if "error" in event:
                raise HTTPException(502, "模型在生成过程中返回错误，请检查接口与额度。")
            if not event.get("choices"):
                continue
            choice = event["choices"][0]
            if not review and choice.get("finish_reason") == "length":
                raise HTTPException(502, "AI 输出达到模型长度上限，请减小每批内容。")
            content = (choice.get("delta") or choice.get("message") or {}).get(
                "content"
            )
            if not content:
                continue
            if review and len(text) + len(content) >= MAX_RAW:
                text += content[:MAX_RAW - len(text)]
                break
            text += content
            if monotonic() - last >= 0.35:
                publish()
                last = monotonic()
        if not text.strip():
            raise ValueError("empty completion")
        publish()
        return text


def progress_response(req: RequestData | EarlyRequest, generate):
    async def events():
        queue = asyncio.Queue()

        async def run():
            try:
                result = await generate(req, queue.put_nowait)
                queue.put_nowait(
                    {"result": {**result, "material": result["material"].model_dump()}}
                )
            except HTTPException as exc:
                queue.put_nowait({"error": exc.detail})
            except Exception:
                logging.exception("Generation failed")
                queue.put_nowait({"error": "生成中断，请检查本地服务后重试。"})

        task = asyncio.create_task(run())
        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), 10)
                except asyncio.TimeoutError:
                    event = {"heartbeat": True}
                yield json.dumps(event) + "\n"
                if "result" in event or "error" in event:
                    break
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    return StreamingResponse(
        events(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
