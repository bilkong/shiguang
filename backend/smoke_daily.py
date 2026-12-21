"""Exercise the built daily page without touching user settings or spending credits."""
import base64
import json
import os
import socket
import struct
import tempfile
import threading
import time
import zipfile
from pathlib import Path
from unittest.mock import patch

import uvicorn
from playwright.sync_api import expect, sync_playwright

from . import service
from .documents import browser_path
from .main import app
from .test_daily import content


async def reply(cfg, messages):
    ctx = json.loads(messages[1]["content"])
    return json.dumps(content(ctx["topic"] + str(len(ctx["recent"]))))


def exercise(browser, base):
    page = browser.new_page(viewport={"width": 1360, "height": 960})
    page.set_default_timeout(8000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("dialog", lambda dialog: dialog.accept())
    page.goto(base)
    page.get_by_text("准备今日笔记").click()
    expect(page.get_by_text("生成今日笔记")).to_be_visible()
    shots = os.getenv("SHOTS")
    for width in [1360, 390, 320]:
        page.set_viewport_size({"width": width, "height": 940})
        assert page.locator("main").evaluate("e => e.scrollWidth <= e.clientWidth"), width
        if shots:
            page.screenshot(path=str(Path(shots) / f"daily-{width}.png"))
    page.set_viewport_size({"width": 1360, "height": 960})
    for day in page.locator(".dyDays button").all():
        day.click()
        for card in page.locator(".dyTabs button").all():
            card.click()
            expect(page.locator("[role=alert]")).to_have_count(0)
    page.get_by_role("button", name="今天", exact=True).click()
    expect(page.locator(".dyStyles button")).to_have_count(6)
    original = page.get_by_label("笔记正文").input_value()
    page.get_by_label("标题 1", exact=True).fill("这是一个用来测试各个封面在较长的中文标题下能否正常展示的测试标题")
    for style in page.locator(".dyStyles button").all():
        style.click()
        expect(style).to_have_attribute("aria-pressed", "true")
        expect(page.locator("[role=alert]")).to_have_count(0)
    expect(page.get_by_label("笔记正文")).to_have_value(original)
    page.get_by_text("撤销修改").click()
    page.locator(".dyStyles").get_by_text("手帐批注").click()
    page.get_by_label("使用标题 2").check()
    page.get_by_label("标题 2", exact=True).fill("本地测试标题")
    page.get_by_role("button", name="图 2", exact=True).click()
    page.get_by_label("图上标题").fill("图上测试")
    page.get_by_text("保存为草稿").click()
    expect(page.get_by_text("已保存到本机。")).to_be_visible()
    page.reload()
    expect(page.get_by_label("使用标题 2")).to_be_checked()
    expect(page.locator(".dyStyles button[aria-pressed=true]")).to_have_text("手帐批注")
    cover = page.locator(".dyArt canvas").evaluate("c => c.toDataURL().split(',')[1]")
    page.get_by_role("button", name="图 2", exact=True).click()
    expect(page.get_by_label("图上标题")).to_have_value("图上测试")
    with page.expect_download() as download:
        page.get_by_text("下载图文 ZIP").click()
    with zipfile.ZipFile(download.value.path()) as archive:
        files = archive.namelist()
        assert len(files) == 5
        assert archive.read(files[0]) == base64.b64decode(cover)
        for name in files[:4]:
            assert struct.unpack(">II", archive.read(name)[16:24]) == (1080, 1440)
        assert archive.read(files[-1]).decode().startswith("本地测试标题")
    page.get_by_label("我已手动发布").check()
    page.get_by_label("新增关注", exact=True).fill("3")
    page.get_by_text("保存记录").click()
    expect(page.locator(".dySummary")).to_contain_text("新增关注 3")
    page.get_by_text("延伸选题").click()
    assert "本地测试标题" in page.get_by_label("本篇选题").input_value()
    page.get_by_label("本篇选题").fill("")
    page.get_by_text("内容偏好", exact=True).click()
    page.get_by_label("长期主题").fill("幼儿数感")
    page.get_by_label("默认封面风格").select_option("fox")
    page.get_by_text("保存偏好", exact=True).click()
    page.get_by_text("再生成一篇").click()
    expect(page.get_by_label("标题 1", exact=True)).to_have_value("幼儿数感1怎么练")
    expect(page.locator(".dyStyles button[aria-pressed=true]")).to_have_text("童趣绘本")
    page.get_by_text("内容偏好", exact=True).click()
    page.get_by_label("默认封面风格").select_option("rotate")
    page.get_by_text("保存偏好", exact=True).click()
    page.get_by_text("补齐 7 天", exact=False).click()
    expect(page.get_by_text("7 天已备齐")).to_be_visible()
    rotated = set()
    for day in page.locator(".dyDays button").all()[1:]:
        day.click()
        rotated.add(page.locator(".dyStyles button[aria-pressed=true]").inner_text())
    assert len(rotated) == 6
    page.reload()
    expect(page.get_by_text("7 天已备齐")).to_be_visible()
    expect(page.locator(".dySummary")).to_contain_text("新增关注 3")
    assert not errors, errors
    browser.close()


if __name__ == "__main__":
    with (
        tempfile.TemporaryDirectory() as tmp,
        patch.object(service, "DB", Path(tmp) / "settings.db"),
        patch.object(service, "invoke", reply),
        socket.socket() as sock,
    ):
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.05)
            with sync_playwright() as pw:
                exercise(pw.chromium.launch(executable_path=browser_path()), f"http://127.0.0.1:{sock.getsockname()[1]}")
        finally:
            server.should_exit = True
            thread.join(timeout=5)
    print("Daily smoke passed")
