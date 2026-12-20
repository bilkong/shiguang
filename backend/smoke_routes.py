"""Verify routing in an isolated local instance using mocked generation and PDFs."""

import json
import re
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pymupdf
from playwright.sync_api import sync_playwright, expect
from backend.documents import browser_path

with socket.socket() as port_probe:
    port_probe.bind(('127.0.0.1', 0))
    port = port_probe.getsockname()[1]
base = f'http://127.0.0.1:{port}'
server = subprocess.Popen(
    [sys.executable, '-m', 'uvicorn', 'backend.main:app', '--host', '127.0.0.1', '--port', str(port)],
    cwd=Path(__file__).resolve().parents[1],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
)
try:
    for _ in range(50):
        try:
            with urllib.request.urlopen(base + '/docs', timeout=1):
                break
        except OSError:
            if server.poll() is not None:
                raise RuntimeError('Routing test server failed to start')
            time.sleep(0.2)
    else:
        raise RuntimeError('Routing test server did not become ready')
    with pymupdf.open() as pdf:
        pdf.new_page()
        pdf_bytes = pdf.tobytes()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=browser_path())
        try:
            page = browser.new_page()
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            renders = []
            def render(route):
                renders.append(route.request.post_data_json)
                route.fulfill(content_type='application/pdf', body=pdf_bytes)
            page.route('**/api/render', render)
            def revise(route):
                body = route.request.post_data_json
                if body['history']:
                    assert body['material']['title'] == '修改后的标题'
                    route.fulfill(json=dict(reply='已检查', material=None))
                else:
                    assert body['material']['title'] == '手动标题'
                    body['material']['title'] = '修改后的标题'
                    route.fulfill(json=dict(reply='标题已更新', material=body['material']))
            page.route('**/api/revise', revise)
            page.route('**/api/settings', lambda route: route.fulfill(json={
                'ai': dict(url='', model='', hasKey=False),
                'search': dict(url='https://api.tavily.com/search', model='', hasKey=False),
            }))
            result = dict(material=dict(title='Route test', sections=[dict(heading='Test', items=[dict(text='Test')])]), sources=[])
            page.route('**/api/generate/stream', lambda route: route.fulfill(
                content_type='application/x-ndjson', body=json.dumps(dict(result=result)) + '\n'))
            page.goto(base)
            modules = [('exams', '智能出卷'), ('lessons', '备课资料'), ('review', '复习资料'), ('early', '幼儿早教')]
            for path, title in modules:
                page.get_by_role('link', name=title, exact=True).click()
                expect(page).to_have_url(base + '/' + path)
                expect(page.get_by_role('heading', name=title, exact=True)).to_be_visible()
                expect(page.get_by_role('link', name=title, exact=True)).to_have_attribute('aria-current', 'page')
                page.reload()
                expect(page.get_by_role('heading', name=title, exact=True)).to_be_visible()
                page.get_by_role('button', name='查看本地样例', exact=True).click()
                expect(page).to_have_url(base + '/' + path + '/preview/sample')
                expect(page.get_by_role('button', name='打印', exact=True)).to_be_enabled()
                page.go_back()
                expect(page).to_have_url(base + '/' + path)
                page.go_forward()
                expect(page.get_by_role('button', name='打印', exact=True)).to_be_enabled()
                page.reload()
                expect(page.get_by_role('button', name='打印', exact=True)).to_be_enabled()
                page.get_by_role('button', name='返回设置', exact=True).click()
                expect(page).to_have_url(base + '/' + path)
                print(f'PASS: /{path}: navigation, direct access, refresh, preview and browser history.')
            page.get_by_role('button', name='系统设置', exact=True).click()
            expect(page).to_have_url(base + '/early?settings=ai')
            expect(page.get_by_role('textbox', name='Base URL', exact=True)).to_be_enabled()
            page.go_back()
            expect(page.get_by_role('dialog')).not_to_be_visible()
            page.go_forward()
            expect(page.get_by_role('textbox', name='Base URL', exact=True)).to_be_enabled()
            page.get_by_role('button', name='联网搜索', exact=True).click()
            expect(page).to_have_url(base + '/early?settings=search')
            provider = page.get_by_role('combobox', name='搜索服务', exact=True)
            provider.select_option('openwebsearch')
            expect(page.get_by_label('API Key', exact=True)).not_to_be_visible()
            page.get_by_label('必应', exact=True).uncheck()
            expect(page.get_by_label('百度', exact=True)).to_be_disabled()
            page.get_by_label('搜狗', exact=True).check()
            page.get_by_role('combobox', name='最多返回', exact=True).select_option('7')
            provider.select_option('tavily')
            expect(page.get_by_role('textbox', name='搜索接口完整地址', exact=True)).to_have_value('https://api.tavily.com/search')
            page.reload()
            expect(page.get_by_role('textbox', name='搜索接口完整地址', exact=True)).to_have_value('https://api.tavily.com/search')
            page.get_by_role('button', name='关闭', exact=True).click()
            expect(page).to_have_url(base + '/early')
            print('PASS: settings URL, back/forward, search tab refresh and closing.')
            page.get_by_role('link', name='备课资料', exact=True).click()
            page.get_by_role('textbox', name='生成范围', exact=True).fill('Test')
            page.get_by_role('button', name='生成备课资料', exact=True).click()
            expect(page).to_have_url(re.compile(re.escape(base) + '/lessons/preview/[a-f0-9-]+$'))
            preview_url = page.url
            expect(page.get_by_role('heading', name='Route test', exact=True)).to_be_visible()
            prompt = page.get_by_label('修改要求')
            export = page.get_by_text('Word 文档', exact=True)
            expect(prompt).to_be_visible()
            expect(export).to_be_visible()
            viewer = page.locator('.viewer')
            assert prompt.bounding_box()['x'] < viewer.bounding_box()['x'] < export.bounding_box()['x']
            edit = page.get_by_role('button', name='编辑标题')
            title_input = page.get_by_role('textbox', name='资料标题')
            edit.click()
            expect(title_input).to_have_value('Route test')
            title_input.fill('   ')
            expect(page.get_by_role('button', name='保存', exact=True)).to_be_disabled()
            title_input.press('Escape')
            expect(page.get_by_role('heading', name='Route test', exact=True)).to_be_visible()
            edit.click()
            title_input.fill('  手动标题  ')
            title_input.press('Enter')
            expect(page.get_by_label('打印', exact=True)).to_be_enabled()
            assert renders[-1]['material']['title'] == '手动标题'
            page.get_by_role('button', name='撤销').click()
            expect(page.get_by_role('heading', name='Route test', exact=True)).to_be_visible()
            page.get_by_role('button', name='重做').click()
            expect(page.get_by_role('heading', name='手动标题', exact=True)).to_be_visible()
            prompt.fill('改标题')
            page.get_by_role('button', name='收起 AI 修改').click()
            expect(prompt).to_be_hidden()
            page.get_by_role('button', name='AI 修改', exact=True).click()
            expect(prompt).to_have_value('改标题')
            prompt.press('Enter')
            expect(page.get_by_text('标题已更新')).to_be_visible()
            expect(page.get_by_label('打印', exact=True)).to_be_enabled()
            assert renders[-1]['material']['title'] == '修改后的标题'
            prompt.fill('检查一下')
            page.get_by_role('button', name='发送').click()
            expect(page.get_by_text('已检查')).to_be_visible()
            page.get_by_role('button', name='撤销').click()
            expect(page.get_by_label('打印', exact=True)).to_be_enabled()
            assert renders[-1]['material']['title'] == '手动标题'
            page.get_by_role('button', name='重做').click()
            expect(page.get_by_role('heading', name='修改后的标题', exact=True)).to_be_visible()
            edit.click()
            title_input.fill('最终标题')
            page.get_by_role('button', name='保存', exact=True).click()
            for width in (1100, 960, 390, 1280):
                page.set_viewport_size(dict(width=width, height=850))
                expect(prompt).to_be_visible()
                expect(export).to_be_visible()
                assert page.evaluate('document.body.scrollWidth <= innerWidth')
            with page.expect_download() as download:
                page.get_by_text('Word 文档').click()
            assert download.value.suggested_filename == '最终标题_A4.docx'
            assert renders[-1]['output'] == 'docx'
            assert renders[-1]['material']['title'] == '最终标题'
            page.go_back()
            expect(page).to_have_url(base + '/lessons')
            page.go_forward()
            expect(page).to_have_url(preview_url)
            expect(page.get_by_text('标题已更新')).to_be_visible()
            expect(page.get_by_role('heading', name='最终标题', exact=True)).to_be_visible()
            print('PASS: title editing, undo/redo, AI revisions, export and navigation.')
            page.reload()
            expect(page.get_by_role('heading', name='预览内容已失效')).to_be_visible()
            page.get_by_role('link', name='返回备课资料', exact=True).click()
            expect(page).to_have_url(base + '/lessons')
            print('PASS: generated preview has a unique URL, survives back/forward and explains expired content after refresh.')
            page.get_by_role('link', name='工作台', exact=True).click()
            page.set_viewport_size(dict(width=390, height=844))
            assert page.evaluate('document.body.scrollWidth <= innerWidth')
            page.get_by_role('link', name='幼儿早教', exact=True).click()
            expect(page.get_by_role('heading', name='幼儿早教', exact=True)).to_be_visible()
            assert page.evaluate('document.body.scrollWidth <= innerWidth')
            assert not errors, errors
            print('PASS: mobile navigation and no uncaught browser errors.')
        finally:
            browser.close()
finally:
    server.terminate()
    server.wait(timeout=10)
