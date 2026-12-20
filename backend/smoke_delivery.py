"""End-to-end delivery smoke test, isolated database and no external services."""
import socket
import logging
import json
import zipfile
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch

import uvicorn
from playwright.sync_api import sync_playwright, expect

from . import service, netdisk
from .documents import browser_path
from .main import app


async def simulated_ai(cfg, messages, notify=None):
    if "数字商品选题编辑" in messages[0]["content"]:
        params=json.loads(messages[1]["content"])
        assert params["field"]=="幼儿早教"
        return json.dumps(dict(ideas=[dict(title="加法一题" if params["exclude"] else "亲子数数",
            audience="幼儿家长",need="在家练习",contents="入门题卡",hook="展示亲子玩法")]))
    if "教育商品策划" in messages[0]["content"]:
        params=json.loads(messages[1]["content"])
        assert "每日题量" not in messages[0]["content"]
        goal="加法"
        if "当前草案" in params:
            assert params["当前草案"]["files"][1]["parent"]=="练习"
            assert params["当前草案"]["goal"]==("加法" if len(params["调整记录"])==1 else "口算加法")
            goal=params["调整记录"][-1]
        return json.dumps(dict(audience="学生",goal=goal,files=[
            dict(kind="exercise",name="练习",instruction="一道题"),
            dict(kind="answers",name="答案",parent="练习",instruction="答案"),
            dict(kind="tracker",name="打卡表",instruction="打卡"),
            dict(kind="award",name="证书",instruction="奖状")]))
    if "小红书" in messages[0]["content"]:
        return json.dumps(dict(headline="儿童练习",description="目录",notes=[
            dict(angle="训练",title="笔记",body="训练法")]))
    return json.dumps(dict(title="训练",sections=[dict(heading="第1天",items=[
        dict(text="1+1",answer="2")])]))


@patch.object(netdisk, "protect", lambda data, decrypt=False:data)
@patch("backend.workshop.log",new=logging.getLogger("test"))
@patch.object(service,"invoke",simulated_ai)
def run():
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock, patch.object(
        service, "DB", Path(tmp) / "settings.db"
    ):
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(.05)
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=browser_path())
                page = browser.new_page(permissions=["clipboard-read", "clipboard-write"])
                page.set_default_timeout(12000)
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(url+"/review/preview/chinese")
                def click(text):
                    page.get_by_role("button", name=text, exact=True).click()
                click("保存为商品")
                with page.expect_download() as download:
                    click("下载文件")
                assert download.value.suggested_filename.endswith(".pdf")
                click("自动上传")
                page.locator("section").get_by_role("button", name="连接百度网盘").click()
                page.get_by_role("dialog").get_by_role("button", name="关闭").click()
                page.evaluate("navigator.clipboard.writeText('分享的文件：资料\\n链接：https://pan.baidu.com/s/demo?pwd=a8k2\\n提取码：a8k2')")
                page.get_by_label("分享链接").focus()
                page.keyboard.press("Control+v")
                expect(page.get_by_label("提取码", exact=False)).to_have_value("a8k2")
                click("保存商品")
                expect(page.get_by_label("发货文案")).to_be_visible()
                page.reload()
                click("复制发货文案")
                expect(page.get_by_role("status")).to_have_text("已复制发货文案")
                assert "提取码：a8k2" in page.evaluate("navigator.clipboard.readText()")
                click("登记商品")
                expect(page.get_by_text("登记已有商品", exact=True)).to_be_visible()
                page.get_by_label("商品名称").fill("手动登记")
                page.get_by_label("分享链接").fill("https://example.org/manual")
                click("保存商品")
                expect(page.get_by_label("发货文案")).to_have_value("您好，感谢购买《手动登记》！\n资料链接：https://example.org/manual\n请及时转存。如有文件缺失或无法打开，请通过平台联系我。\n拾光教研")
                for width in (375, 768, 1280):
                    page.set_viewport_size(dict(width=width, height=850))
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
                click("创建商品")
                expect(page.get_by_text("新建商品方案",exact=True)).to_be_visible()
                page.get_by_role("combobox",name="教育领域").select_option("幼儿早教")
                click("生成商品创意")
                expect(page.get_by_text("亲子数数",exact=True)).to_be_visible()
                click("换一批")
                expect(page.get_by_text("加法一题",exact=True)).to_be_visible()
                page.get_by_text("选用此创意",exact=True).click()
                expect(page.get_by_label("商品名称")).to_have_value("加法一题")
                click("创建并策划")
                expect(page.get_by_label("适用人群")).to_have_value("幼儿家长")
                page.reload()
                expect(page.get_by_label("目标与大纲")).to_have_value("在家练习\n入门题卡")
                assert "展示亲子玩法" in page.get_by_label("补充要求").input_value()
                page.get_by_label("最少文件数").fill("3")
                page.get_by_label("最多文件数").fill("2")
                expect(page.get_by_role("button",name="AI 规划商品")).to_be_disabled()
                page.get_by_label("最少文件数").fill("2")
                click("AI 规划商品")
                expect(page.get_by_text("建议方案 · 2 份",exact=True)).to_be_visible()
                expect(page.get_by_label("目标与大纲")).to_have_count(0)
                click("修改制作要求")
                expect(page.get_by_label("最多文件数")).to_have_value("2")
                expect(page.get_by_label("目标与大纲")).to_be_visible()
                click("收起制作要求")
                for goal in ("口算加法","竖式加法"):
                    page.get_by_label("方案调整要求").fill(goal)
                    click("发送调整")
                    expect(page.get_by_text(goal,exact=True)).to_be_visible()
                click("撤回上次调整")
                expect(page.get_by_text("口算加法",exact=True)).to_be_visible()
                click("采用方案并编辑文件")
                click("一键后台制作全部文件")
                expect(page.get_by_text("制作完成", exact=True)).to_be_visible()
                page.reload()
                page.get_by_role("button",name="编辑原稿",exact=True).first.click()
                click("保存文件修改")
                click("宣传图")
                click("创建主图")
                page.get_by_label("封面插画").select_option("fox")
                page.get_by_label("年龄或年级标识").fill("4–5岁")
                click("添加附图")
                expect(page.get_by_label("来源文件").first).to_be_visible()
                click("主图")
                expect(page.locator("canvas")).to_be_visible(timeout=20000)
                logo = page.get_by_role("checkbox",name="显示拾光教研 Logo")
                expect(logo).not_to_be_checked()
                def header_ink():
                    return page.locator("canvas").evaluate("""el => {
                        const data=el.getContext('2d').getImageData(0,0,750,105).data;
                        return data.filter((v,i)=>i%4===0 && v<80).length;
                    }""")
                assert not header_ink()
                logo.check()
                expect(page.locator("canvas")).to_be_visible(timeout=20000)
                assert header_ink()
                click("保存宣传图设计")
                expect(page.get_by_text("宣传图设计已保存")).to_be_visible()
                page.reload()
                expect(logo).to_be_checked()
                expect(page.get_by_label("封面插画")).to_have_value("fox")
                expect(page.get_by_label("年龄或年级标识")).to_have_value("4–5岁")
                logo.uncheck()
                expect(page.locator("canvas")).to_be_visible(timeout=20000)
                assert not header_ink()
                with page.expect_download() as single:
                    click("下载 PNG")
                with page.expect_download(timeout=30000) as promos:
                    click("下载宣传图与文案 ZIP")
                with zipfile.ZipFile(promos.value.path()) as bundle:
                    assert bundle.read("商品宣传图/01.png")==single.value.path().read_bytes()
                    assert "商品宣传图/02.png" in bundle.namelist()
                click("附图 1")
                click("设为主图")
                expect(page.get_by_label("封面书名")).to_be_visible()
                click("推广与上架")
                click("生成商品介绍与 3 组推广笔记")
                expect(page.get_by_label("笔记标题")).to_have_value("笔记")
                click("商品交付")
                with page.expect_download(timeout=30000) as archive:
                    click("下载文件")
                with zipfile.ZipFile(archive.value.path()) as bundle:
                    assert len(bundle.namelist()) == 2
                page.goto(url+"/review/preview/chinese")
                click("添加到已有商品")
                click("确认添加")
                expect(page.get_by_text("交付清单 · 3 份", exact=True)).to_be_visible()
                page.set_viewport_size(dict(width=375,height=850))
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                assert not errors, errors
                browser.close()
                print("PASS preview, PDF, drive dialog, pasted link, save, reload, copy, manual entry and responsive layout")
        finally:
            server.should_exit = True
            thread.join(5)


if __name__ == "__main__":
    run()
