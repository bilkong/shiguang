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
            page.route('**/api/render', lambda route: route.fulfill(content_type='application/pdf', body=pdf_bytes))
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
            page.go_back()
            expect(page).to_have_url(base + '/lessons')
            page.go_forward()
            expect(page).to_have_url(preview_url)
            expect(page.get_by_role('heading', name='Route test', exact=True)).to_be_visible()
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
