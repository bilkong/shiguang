"""Exercise progress UI against an isolated local app with deterministic model output."""

import asyncio, json, threading, socket, time, os
from unittest.mock import patch
from playwright.sync_api import sync_playwright
import uvicorn
from . import service
from .main import app
from .documents import browser_path

stopped = threading.Event()


async def fake_invoke(cfg, messages=None, query=None, notify=None):
    if query:
        await asyncio.sleep(0.25)
        return [dict(title="本地资料", url="https://example.org")]
    info = json.loads(messages[1]["content"])["教学要求"]
    if info["mode"] == "幼儿早教":
        assert info["area"] == "思维训练" and info["scope"] == "袜子配对"
        notify(chars=100, heading="第1天")
        await asyncio.sleep(0.6)
        return json.dumps(
            dict(
                title="袜子配对",
                sections=[
                    dict(heading=f"第{i}天", items=[dict(text="请找出一样的袜子。")])
                    for i in range(1, 8)
                ],
            )
        )
    notify(chars=1260, heading="阅读理解")
    if info["scope"] == "停止测试":
        try:
            await asyncio.sleep(15)
        except asyncio.CancelledError:
            stopped.set()
            raise
    await asyncio.sleep(2)
    sections = []
    for part in info["plan"]:
        item = dict(text="示例题干", answer="答案", explanation="解析")
        if part["heading"] == "选择题":
            item["options"] = list("甲乙丙丁")
        sections.append(
            dict(
                heading=part["heading"],
                passage="示例材料" if part["heading"] == "阅读理解" else "",
                items=[item] * part["count"],
            )
        )
    return json.dumps(dict(title="测试", sections=sections))


with (
    patch.object(service, "config", return_value={"url": "mock", "model": "mock", "provider": "tavily", "fallback": False}),
    patch.object(service, "invoke", fake_invoke),
    socket.socket() as sock,
):
    sock.bind(("127.0.0.1", 0))
    server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
    thread = threading.Thread(
        target=server.run, kwargs={"sockets": [sock]}, daemon=True
    )
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=browser_path())
        for mobile in [False, True]:
            page = browser.new_page(
                viewport={"width": 390 if mobile else 1360, "height": 850}
            )
            page.set_default_timeout(8500)
            page.goto(f"http://127.0.0.1:{sock.getsockname()[1]}")
            page.get_by_text("开始启蒙", exact=True).click()
            assert not page.get_by_label("教材版本").count()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            if os.getenv("SHOTS"):
                page.screenshot(path=f"/tmp/sg-early-{mobile}.png", full_page=True)
            picks = page.locator(".topicOptions button")
            swap = page.get_by_role("button", name="换一批")
            topic = page.get_by_label("活动主题")
            first = picks.all_text_contents()
            picks.first.click()
            swap.click()
            assert topic.input_value() == first[0]
            topic.fill("自选主题")
            seen = first.copy()
            for _ in range(4):
                seen.extend(picks.all_text_contents())
                swap.click()
            assert len(set(seen)) == 15 and picks.all_text_contents() == first
            assert topic.input_value() == "自选主题"
            swap.click()
            page.get_by_label("启蒙方向").select_option("语言表达")
            assert picks.first.inner_text() == "续编睡前故事"
            assert topic.input_value() == "自选主题"
            page.get_by_text("查看本地样例").click()
            page.locator("canvas").wait_for()
            page.get_by_text("返回设置").click()
            page.get_by_label("启蒙方向").select_option("思维训练")
            page.get_by_label("资料形式").select_option("一周计划")
            page.get_by_text("袜子配对", exact=True).click()
            page.get_by_text("生成早教资料").click()
            page.locator(".progressBox:visible").get_by_text("设计启蒙活动").wait_for()
            page.locator("canvas").wait_for()
            page.goto(f"http://127.0.0.1:{sock.getsockname()[1]}")
            page.get_by_text("开始出卷", exact=True).click()
            page.get_by_role("combobox", name="科目").select_option("语文")
            field = page.get_by_label("生成范围")
            field.fill("停止测试" if mobile else "全册")
            if mobile:
                page.get_by_role("switch").click()
            page.get_by_role("button", name="生成试卷", exact=True).click()
            box = page.locator(".progressBox:visible")
            box.get_by_text("正在编写 · 阅读理解").wait_for()
            box.get_by_text("0:01").wait_for()
            assert ("检索教学资料" in box.inner_text()) != mobile
            rect = box.bounding_box()
            assert rect["y"] >= 0 and rect["y"] + rect["height"] < 851, rect
            if os.getenv("SHOTS"):
                box.screenshot(path=f"/tmp/sg-progress-{mobile}.png")
            if mobile:
                box.get_by_text("停止生成").click()
                page.get_by_text("已停止生成", exact=False).wait_for()
                assert field.input_value() == "停止测试" and stopped.wait(3)
            else:
                page.locator("canvas").wait_for()
            page.close()
        browser.close()
    server.should_exit = True
    thread.join(3)
