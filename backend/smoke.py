"""Run against an already running local instance. Uses built-in samples only."""

import os, tempfile
from playwright.sync_api import sync_playwright
from .documents import browser_path

with sync_playwright() as client, tempfile.TemporaryDirectory() as tmp:
    browser = client.chromium.launch(executable_path=browser_path())
    page = browser.new_page(viewport={"width": 1350, "height": 920})
    page.set_default_timeout(12000)
    page.on("pageerror", lambda e: print("browser error", e))
    page.goto("http://127.0.0.1:" + os.getenv("SHIGUANG_PORT", "8765"))

    def click(text):
        page.get_by_text(text, exact=True).first.click()

    click("系统设置")
    click("联网搜索")
    page.get_by_label("关闭").click()
    if os.getenv("SHOTS"):
        page.screenshot(path="/tmp/shiguang-home.png")
    for i, title in enumerate(["开始出卷", "开始备课", "开始复习"]):
        click(title)
        edition = page.get_by_role("combobox", name="教材版本")
        assert edition.input_value() == "北师大版"
        if i == 0:
            subject = page.get_by_role("combobox", name="科目")
            grade = page.get_by_role("combobox", name="年级")
            subject.select_option("英语")
            assert "深圳小学英语" in edition.input_value()
            grade.select_option("七年级")
            assert "深圳初中英语" in edition.input_value()
            subject.select_option("语文")
            assert edition.input_value() == "统编版"
            plan = page.locator(".examplan")
            assert "23 小题" in plan.inner_text()
            grade.select_option("五年级")
            assert "25 小题" in plan.inner_text()
            assert plan.get_by_label("第一大题题型").input_value() == "选择题"
            if os.getenv("SHOTS"):
                plan.screenshot(path="/tmp/shiguang-plan.png")
            plan.get_by_label("上移第三大题").click()
            assert plan.get_by_label("第二大题题型").input_value() == "填空题"
            plan.get_by_label("第一大题总分").fill("10")
            assert "还差 2 分" in plan.inner_text()
            assert page.get_by_role("button", name="生成试卷", exact=True).is_disabled()
            click("添加大题")
            plan.get_by_label("第七大题自定义名称").fill("改写句子")
            assert page.get_by_role("button", name="生成试卷", exact=True).is_enabled()
            plan.get_by_label("删除第七大题").click()
            click("恢复推荐")
            assert plan.get_by_label("第一大题总分").input_value() == "12"
            click("不限地区")
            edition.select_option("其他（手动填写）")
            page.get_by_label("自定义教材版本").fill("学校自选教材")
            click("广东深圳")
            grade.select_option("五年级")
            subject.select_option("数学")
            assert edition.input_value() == "北师大版"
        click("查看本地样例")
        page.locator("canvas").wait_for()
        page.wait_for_function('document.querySelector("canvas")?.width>1000')
        paper = page.get_by_role("combobox", name="纸张与布局")
        assert paper.input_value() == ("A3" if i == 0 else "A4")
        if i == 0:
            page.wait_for_function(
                'document.querySelector("canvas")?.width > document.querySelector("canvas")?.height'
            )
            paper.select_option("8K")
            page.wait_for_function(
                'document.querySelector("canvas")?.width/document.querySelector("canvas")?.height>1.43'
            )
            for mark in ["密封线", "装订线", "页码"]:
                with page.expect_response("**/api/render") as rendering:
                    page.get_by_label(mark, exact=True).click()
                assert rendering.value.ok
                page.wait_for_function('document.querySelector("canvas")?.width>1000')
            if os.getenv("SHOTS"):
                page.screenshot(path="/tmp/shiguang-preview.png")
            click("教师版")
            page.locator("canvas").wait_for()
            click("精美彩色")
            page.locator("canvas").wait_for()
            for label in ["Word 文档", "PDF 文档", "当前页 PNG", "全部图片 ZIP"]:
                with page.expect_download() as download:
                    click(label)
                download.value.save_as(tmp + "/" + download.value.suggested_filename)
                print(download.value.suggested_filename)
        click("返回设置")
        click("返回工作台")
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    assert page.evaluate(
        "Array.from(document.querySelectorAll('.card')).every(c => c.querySelector('svg').getBoundingClientRect().right < c.querySelector('h2').getBoundingClientRect().left)"
    )
    if os.getenv("SHOTS"):
        page.screenshot(path="/tmp/shiguang-mobile.png", full_page=True)
    browser.close()
