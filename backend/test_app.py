import json
import sqlite3
import unittest, tempfile, io, zipfile
from unittest.mock import patch, AsyncMock
from pathlib import Path
import pymupdf as fitz
from fastapi.testclient import TestClient
from .main import app
from . import service

sample = {
    "title": "八年级数学 · 测试卷",
    "sections": [
        {
            "heading": "综合测试",
            "items": [
                {
                    "text": r"如图，求 $\frac{1}{2} \times 4 \times 3$。",
                    "score": 50,
                    "answer": "隐藏答案",
                    "explanation": "三角形面积",
                    "figure": {"type": "polygon", "points": [[0, 0], [4, 0], [4, 3]]},
                },
                {
                    "text": "判断函数 $y=x^2-1$ 的零点。",
                    "score": 50,
                    "answer": "隐藏答案",
                    "explanation": "解方程",
                    "figure": {"type": "function", "coefficients": [1, 0, -1]},
                },
            ],
        }
    ],
}


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        db = patch.object(service, "DB", Path(self.tmp.name) / "test.db")
        db.start()
        self.addCleanup(db.stop)
        self.c = TestClient(app)

    def test_early(self):
        from .early import SECTIONS

        for kind, names in SECTIONS.items():
            payload = dict(
                mode="幼儿早教",
                age="3–4 岁",
                area="思维训练",
                kind=kind,
                minutes=10,
                scope="袜子配对",
            )
            sections = [
                dict(heading=h, items=[dict(text="请找出一样的袜子。")]) for h in names
            ]
            sections[0].update(pictures=["小兔", "红袜子", "红袜子"], layout="场景")
            with (
                patch.object(
                    service, "config", return_value=dict(url="mock", model="mock")
                ),
                patch.object(
                    service,
                    "invoke",
                    side_effect=[
                        "{}",
                        json.dumps(dict(title="配对", sections=sections)),
                    ],
                ) as model,
            ):
                response = self.c.post("/api/generate", json=payload)
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(model.await_count, 2)
                self.assertNotIn("edition", model.call_args.args[1][1]["content"])
                material = response.json()["material"]
                self.assertEqual(len(material["sections"]), len(names))
                self.assertEqual(
                    material["sections"][0]["pictures"], sections[0]["pictures"]
                )
                self.assertEqual(
                    material["sections"][1]["pictures"],
                    ["红袜子", "蓝袜子", "红袜子", "蓝袜子"],
                )
                for output in ["docx", "pdf"]:
                    result = self.c.post(
                        "/api/render",
                        json=dict(
                            mode=payload["mode"],
                            material=material,
                            color=True,
                            teacher=False,
                            output=output,
                        ),
                    )
                    self.assertEqual(result.status_code, 200)
                    if output == "docx":
                        with zipfile.ZipFile(io.BytesIO(result.content)) as archive:
                            self.assertGreaterEqual(
                                sum(
                                    n.startswith("word/media/")
                                    for n in archive.namelist()
                                ),
                                2,
                            )
                    else:
                        with fitz.open(stream=result.content, filetype="pdf") as pdf:
                            self.assertGreaterEqual(
                                sum(len(page.get_image_info()) for page in pdf), 2
                            )

    def test_frontend_routes(self):
        from .service import ROOT

        if not (ROOT / "frontend/dist/index.html").exists():
            self.skipTest("Build the frontend to verify production page routing")
        for module in ("exams", "lessons", "review", "early"):
            for suffix in ("", "/preview/sample", "/preview/expired"):
                with self.subTest(module=module, suffix=suffix):
                    response = self.c.get(f"/{module}{suffix}")
                    self.assertEqual(response.status_code, 200)
                    self.assertIn('<div id="root">', response.text)
        for path in ("/api/missing", "/assets/missing.js", "/missing"):
            self.assertEqual(self.c.get(path).status_code, 404)

    def test_targeted_revision(self):
        payload = dict(mode="智能出卷", material=sample, instruction="把第2题改简单些",
                       history=[dict(instruction="看看题目", reply="可以修改")])
        def revise(**result):
            with patch.object(service, "config", return_value={}), patch.object(
                service, "invoke", AsyncMock(return_value=json.dumps(result))
            ) as call:
                response = self.c.post("/api/revise", json=payload)
                context = json.loads(call.await_args.args[1][1]["content"])
                self.assertEqual(context["最近对话"], payload["history"])
                self.assertEqual(context["当前资料"]["sections"][0]["items"][1]["编号"], 2)
                return response

        changed = revise(reply="已调整", items={"2": dict(text="一加一等于几？", answer="2",
                            explanation="1+1=2", figure=None)})
        self.assertEqual(changed.status_code, 200)
        items = changed.json()["material"]["sections"][0]["items"]
        self.assertEqual(items[0]["text"], sample["sections"][0]["items"][0]["text"])
        self.assertEqual(items[1]["score"], 50)
        self.assertIsNone(items[1]["figure"])
        self.assertEqual(items[1]["answer"], "2")
        self.assertIsNone(revise(reply="请指定题号").json()["material"])
        for change in ({"2": {"score": 10}}, {"0": {"text": "错位"}}, {"1": {"answer": ""}}):
            self.assertEqual(revise(reply="修改", items=change).status_code, 422)

    def test_settings(self):
        cfg = dict(name="ai", url="https://example.com/v1", key="secret", model="test")
        self.assertTrue(self.c.post("/api/settings", json=cfg).json()["hasKey"])
        self.assertNotIn("secret", self.c.get("/api/settings").text)
        cfg.update(url="https://example.org/v1", key="")
        self.assertFalse(self.c.post("/api/settings", json=cfg).json()["hasKey"])

    def test_ai_profiles(self):
        url = "https://example.com/v1"
        db = sqlite3.connect(service.DB)
        with db:
            db.execute("CREATE TABLE settings(name TEXT PRIMARY KEY,url TEXT,model TEXT,key TEXT)")
            db.execute("INSERT INTO settings VALUES('ai',?,'first','legacy-secret')", (url,))
        db.close()

        def post(path, data=None, status=200):
            response = self.c.post("/api/" + path, json=data or {})
            self.assertEqual(response.status_code, status, response.text)
            self.assertNotIn("secret", response.text)
            return response.json()

        first = self.c.get("/api/settings").json()["ai"]
        self.assertEqual(len(first["profiles"]), 1)
        self.assertEqual(first["label"], "默认配置")
        self.assertTrue(first["hasKey"])
        a = first["profileId"]
        second = dict(name="ai", profileId=0, url=url, model="second", label="备用")
        with patch("backend.main.invoke", AsyncMock(return_value="OK")) as invoke:
            post("test", second)
            self.assertEqual(invoke.await_args.args[0]["key"], "")
            self.assertEqual(service.config("ai")["key"], "legacy-secret")
            saved = post("settings", dict(second, key="second-secret"))
            b = saved["profileId"]
            self.assertNotEqual(a, b)
            self.assertEqual(len(saved["profiles"]), 2)
            post("test", dict(second, profileId=a, model="first"))
            self.assertEqual(invoke.await_args.args[0]["key"], "legacy-secret")
            post("test", dict(second, profileId=b, url="https://other.example/v1"))
            self.assertEqual(invoke.await_args.args[0]["key"], "")
        self.assertEqual(service.config("ai")["key"], "second-secret")
        post("settings", second, 409)
        self.assertEqual(service.config("ai")["model"], "second")
        post("settings/ai/%d/activate" % a)
        self.assertEqual(service.config("ai")["key"], "legacy-secret")
        other = dict(second, profileId=b, url="https://other.example/v1")
        self.assertFalse(post("settings", other)["hasKey"])
        post("settings", dict(other, key="other-secret"))
        post("settings/ai/%d/activate" % a)
        post("settings/ai/%d/activate" % b)
        self.assertEqual(service.config("ai"), dict(url=other["url"], model="second", key="other-secret"))
        cleared = post("settings", dict(second, profileId=a, clear=True))
        self.assertEqual(cleared["profileId"], b)
        self.assertFalse(cleared["profiles"][0]["hasKey"])
        self.assertEqual(service.config("ai")["key"], "other-secret")
        post("settings/ai/%d/delete" % b, status=409)
        self.assertEqual(len(post("settings/ai/%d/delete" % a)["profiles"]), 1)
        post("settings/ai/%d/activate" % a, status=404)
        post("settings", dict(second, profileId=a), 404)
        self.assertNotIn("secret", self.c.get("/api/settings").text)

    def test_search_options(self):
        import asyncio
        from .search import normalize, search_with_fallback

        def settings():
            return self.c.get("/api/settings").json()["search"]

        self.assertEqual(settings()["provider"], "openwebsearch")
        legacy = dict(name="search", url="https://api.tavily.com/search", key="saved-key")
        self.c.post("/api/settings", json=legacy)
        self.assertEqual(settings()["provider"], "tavily")
        options = dict(provider="openwebsearch", engines=["baidu"], limit=3, fallback=True)
        local = dict(name="search", url="", options=options)
        response = self.c.post("/api/settings", json=local)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("saved-key", response.text)
        self.assertEqual(service.config("search")["key"], "saved-key")
        self.assertEqual(settings()["engines"], ["baidu"])
        with patch.object(service, "open_search", AsyncMock(return_value=[])) as engine:
            self.assertEqual(self.c.post("/api/test", json=local).status_code, 422)
            engine.assert_awaited_once_with("小学数学 分数 教学设计", ["baidu"], 3)
        refs = normalize([dict(url="https://example.org", description="分数")] * 2, 3)
        self.assertEqual(len(refs), 1)
        self.assertEqual(refs[0]["content"], "分数")
        for provider in ("tavily", "openwebsearch"):
            cfg = dict(options, provider=provider)
            fake = AsyncMock(side_effect=[service.HTTPException(502, "failed"), refs])
            self.assertEqual(asyncio.run(search_with_fallback(cfg, "数学", fake)), refs)
            self.assertEqual(fake.await_args_list[0].args[0]["provider"], provider)
            self.assertNotEqual(fake.await_args_list[1].args[0]["provider"], provider)
            fake = AsyncMock(return_value=[])
            with self.assertRaises(service.HTTPException):
                asyncio.run(search_with_fallback(dict(cfg, fallback=False), "数学", fake))
            self.assertEqual(fake.await_count, 1)
        local["options"]["engines"] = []
        self.assertEqual(self.c.post("/api/settings", json=local).status_code, 422)

    def test_generate(self):
        import json

        self.c.post(
            "/api/settings",
            json=dict(name="ai", url="https://example.com/v1", model="test"),
        )
        req = dict(
            grade="八年级",
            subject="数学",
            edition="北师大版",
            volume="上册",
            scope="全册",
            kind="期末",
            score=100,
            difficulty="适中",
            online=False,
            extra="",
        )
        for mode in service.TASKS:
            replies = [json.dumps(sample)] if mode == "复习资料" else ["无效", json.dumps(sample)]
            with patch.object(
                service, "invoke", AsyncMock(side_effect=replies)
            ):
                self.assertEqual(
                    self.c.post("/api/generate", json=dict(req, mode=mode)).status_code,
                    200,
                )
        with patch.object(
            service, "invoke", AsyncMock(return_value=json.dumps(sample))
        ):
            self.assertEqual(
                self.c.post(
                    "/api/generate", json=dict(req, mode="智能出卷", score=90)
                ).status_code,
                422,
            )

    def test_documents(self):
        for teacher in [False, True]:
            req = dict(material=sample, mode="智能出卷", color=teacher, teacher=teacher)

            def export(output):
                r = self.c.post("/api/render", json=dict(req, output=output))
                self.assertEqual(r.status_code, 200, r.content[:200])
                return r.content

            xml = (
                zipfile.ZipFile(io.BytesIO(export("docx")))
                .read("word/document.xml")
                .decode()
            )
            self.assertIn("m:oMath", xml)
            self.assertIn("w:drawing", xml)
            self.assertEqual("隐藏答案" in xml, teacher)
            with fitz.open(stream=export("pdf"), filetype="pdf") as doc:
                text = "".join(p.get_text() for p in doc)
                self.assertIn("综合测试", text)
                self.assertEqual("隐藏答案" in text, teacher)
                self.assertEqual(
                    len(doc), len(zipfile.ZipFile(io.BytesIO(export("zip"))).namelist())
                )
                self.assertTrue(export("png").startswith(b"\x89PNG"))

    def test_search_and_chat_protocol(self):
        import json
        import httpx
        from functools import partial

        calls = []

        def provider(request):
            body = json.loads(request.content)
            calls.append(request.url.path)
            if request.url.path == "/search":
                self.assertEqual(request.headers["Authorization"], "Bearer search-test")
                self.assertIn("全册", body["query"])
                self.assertIn("广东深圳", body["query"])
                self.assertIn("北师大版", body["query"])
                return httpx.Response(
                    200,
                    json={
                        "results": [
                            {
                                "title": "参考材料",
                                "url": "https://example.com/a",
                                "content": "学习目标描述",
                            }
                        ]
                    },
                )
            self.assertEqual(request.headers["Authorization"], "Bearer ai-test")
            self.assertIn("学习目标描述", body["messages"][1]["content"])
            return httpx.Response(
                200, json={"choices": [{"message": {"content": json.dumps(sample)}}]}
            )

        for name, path in [("ai", "v1"), ("search", "search")]:
            self.c.post(
                "/api/settings",
                json=dict(
                    name=name,
                    url="https://example.com/" + path,
                    key=name + "-test",
                    model="test",
                ),
            )
        req = dict(
            mode="智能出卷",
            grade="八年级",
            subject="数学",
            edition="北师大版",
            volume="下册",
            scope="全册",
            kind="期末",
            score=100,
            difficulty="适中",
            region="广东深圳",
            online=True,
            extra="",
        )
        with patch.object(
            service.httpx,
            "AsyncClient",
            partial(httpx.AsyncClient, transport=httpx.MockTransport(provider)),
        ):
            r = self.c.post("/api/generate", json=req)
        self.assertEqual(calls, ["/search", "/v1/chat/completions"])
        self.assertEqual(
            r.json()["sources"], [{"title": "参考材料", "url": "https://example.com/a"}]
        )

    def test_concise_review(self):
        import httpx
        from functools import partial
        from .review_limits import MAX_RAW, MAX_TOKENS, concise_review

        req = dict(mode="复习资料", grade="八年级", subject="语文", edition="统编版",
                   volume="上册", scope="全册", kind="期末", score=100,
                   difficulty="适中", online=False, extra="")
        item = dict(text="重点", answer="答案", explanation="解析")
        section = dict(heading="考点", items=[item] * 3)
        def result(sections):
            return json.dumps(dict(title="速记", sections=sections), ensure_ascii=False)
        doc, reduced = concise_review(result([section] * 31))
        self.assertFalse(reduced)
        self.assertEqual(len(doc.sections), 31)
        doc, reduced = concise_review(result([dict(section, items=[item] * 81)]))
        self.assertFalse(reduced)
        self.assertEqual(len(doc.sections[0].items), 81)
        from .models import Render
        for sections in ([section] * 31, [dict(section, items=[item] * 81)]):
            args = dict(material=dict(title="速记", sections=sections), color=True, teacher=False, output="pdf")
            Render(mode="复习资料", **args)
            with self.assertRaisesRegex(ValueError, "资料小节或条目过多"):
                Render(mode="智能出卷", **args)
        large = dict(heading="考点", columns=["词", "义"], items=[dict(item, cells=["字" * 1500])] * 15)
        doc, reduced = concise_review(result([large]))
        self.assertTrue(reduced)
        self.assertEqual(len(doc.sections[0].items), 14)
        self.assertEqual(doc.sections[0].items[-1].explanation, "解析")
        truncated = result([large]).split('}, {')[0] + '}, {"text":"未完成'
        doc, reduced = concise_review(truncated)
        self.assertTrue(reduced)
        self.assertEqual(len(doc.sections[0].items), 1)
        self.assertEqual(doc.sections[0].items[0].cells, ["字" * 1500])

        topics = ["字词", "诗歌", "文言文", "现代文", "写作"]
        parts = [json.dumps(dict(title="全册", batches=topics, sections=[
            dict(heading=t, items=[dict(text="字" * 4000)])])) for t in topics]
        with patch.object(service, "config", return_value=dict(url="mock", model="test")), patch.object(
            service, "invoke", AsyncMock(side_effect=parts + [parts[0], TimeoutError()])
        ) as model:
            events = self.c.post("/api/generate/stream", json=req).text.splitlines()
            full = json.loads(events[-1])["result"]
            self.assertFalse(full["reduced"])
            self.assertEqual([s["heading"] for s in full["material"]["sections"]], topics)
            self.assertEqual(sum(len(s["items"][0]["text"]) for s in full["material"]["sections"]), 20000)
            self.assertEqual(model.await_count, 5)
            partial_doc = self.c.post("/api/generate", json=req).json()
            self.assertTrue(partial_doc["reduced"])
            self.assertEqual(len(partial_doc["material"]["sections"]), 1)

        calls = []
        class Endless(httpx.AsyncByteStream):
            async def __aiter__(self):
                for chunk in [result([section])[:-2] + ',{"heading":"过长', "字" * MAX_RAW]:
                    event = {"choices": [{"delta": {"content": chunk}}]}
                    yield ("data: " + json.dumps(event) + "\n\n").encode()
                raise AssertionError("continued reading after limit")

        def provider(request):
            body = json.loads(request.content)
            calls.append(body)
            if body.get("stream"):
                return httpx.Response(200, stream=Endless())
            return httpx.Response(200, json={"choices": [{"message": {"content": "无效"}}]})

        with patch.object(service, "config", return_value=dict(url="https://example.org", model="test", key="")), patch.object(
            service.httpx, "AsyncClient", partial(httpx.AsyncClient, transport=httpx.MockTransport(provider))
        ):
            events = self.c.post("/api/generate/stream", json=req).text.splitlines()
            final = json.loads(events[-1])["result"]
            self.assertTrue(final["reduced"])
            self.assertEqual(len(final["material"]["sections"]), 1)
            self.assertEqual(self.c.post("/api/generate", json=req).status_code, 422)
        self.assertEqual(len(calls), 2)
        self.assertTrue(all(c["max_tokens"] == MAX_TOKENS for c in calls))
        with patch.object(service, "config", return_value=dict(url="mock", model="test")), patch.object(
            service, "invoke", AsyncMock(side_effect=TimeoutError)
        ) as model:
            self.assertEqual(self.c.post("/api/generate", json=req).status_code, 504)
            model.assert_awaited_once()

    def test_review_layout(self):
        from docx import Document
        row = dict(text="通假字", cells=["略无阙处", "阙同**缺**，空隙。"])
        section = dict(heading="文言现象", caption="字词对照", columns=["类型", "例句", "说明"],
                       items=[row] * 55)
        doc = dict(title="期末复习", sections=[section])
        req = dict(mode="复习资料", grade="八年级", subject="语文", edition="统编版",
                   volume="上册", scope="文言文", kind="期末", score=100,
                   difficulty="适中", online=False, extra="")
        with patch.object(service, "config", return_value={"url":"mock", "model":"mock"}), patch.object(
            service, "invoke", AsyncMock(side_effect=[json.dumps(doc), json.dumps(sample)])
        ) as model:
            generated = self.c.post("/api/generate", json=req)
            self.assertEqual(generated.status_code, 200)
            self.assertFalse(generated.json()["reduced"])
            self.assertEqual(len(generated.json()["material"]["sections"][0]["items"]), 55)
            self.assertIn("文言现象", model.await_args.args[1][0]["content"])
            self.assertEqual(self.c.post("/api/generate", json=dict(req, reviewLayout="text")).status_code, 200)
            self.assertIn("纯文本", model.await_args.args[1][0]["content"])
        settings = dict(mode="复习资料", material=doc, teacher=False, color=True)
        def render(output, **overrides):
            response = self.c.post("/api/render", json=dict(settings, output=output, **overrides))
            self.assertEqual(response.status_code, 200)
            return response.content
        word = Document(io.BytesIO(render("docx")))
        self.assertEqual(word.tables[0].cell(1, 2).text, "阙同缺，空隙。")
        self.assertIn("tblHeader", word.tables[0]._tbl.xml)
        self.assertIn("B42318", word.tables[0]._tbl.xml)
        plain = Document(io.BytesIO(render("docx", reviewLayout="text")))
        self.assertFalse(plain.tables)
        self.assertIn("【说明】阙同缺，空隙。", plain.paragraphs[2].text)
        with fitz.open(stream=render("pdf"), filetype="pdf") as pdf:
            self.assertGreater(len(pdf), 1)
            self.assertTrue(all("例句" in page.get_text() for page in pdf))
            self.assertEqual(sum(page.get_text().count("略无阙处") for page in pdf), 55)

    def test_mixed_review_revision(self):
        from .documents import rows
        from .models import Render

        plain = dict(heading="阅读方法", items=[dict(text="先找动词。")])
        table = dict(heading="字词辨析", columns=["原句", "释义"],
                     items=[dict(text="略无阙处", cells=["完全没有空隙。"])])
        doc = dict(title="复习", sections=[plain, table, plain])
        def tables(material, layout="smart"):
            req = Render(material=material, mode="复习资料", color=True, teacher=False,
                         output="pdf", reviewLayout=layout)
            return [text for kind, text, _ in rows(req) if kind == "table"]
        self.assertEqual(tables(doc), ["表 1　字词辨析"])
        self.assertEqual(len(tables(doc, "table")), 3)
        self.assertFalse(tables(doc, "text"))
        def revise(layout, change):
            with patch.object(service, "config", return_value={}), patch.object(
                service, "invoke", AsyncMock(return_value=json.dumps(dict(reply="已改", sections=change)))
            ):
                response = self.c.post("/api/revise", json=dict(mode="复习资料", material=doc,
                                       reviewLayout=layout, instruction="只改指定小节"))
                self.assertEqual(response.status_code, 200)
                return response.json()
        result = revise("table", {"2": {"reviewStyle": "text"}})
        self.assertEqual(result["reviewLayout"], "smart")
        self.assertEqual(len(tables(result["material"])), 2)
        self.assertEqual(result["material"]["sections"][1]["items"][0]["cells"], ["完全没有空隙。"])
        result = revise("text", {"1": {"reviewStyle": "table", "columns": ["步骤", "做法"],
                                      "items": [{"text": "第一步", "cells": ["先找动词。"]}]}})
        self.assertEqual(tables(result["material"]), ["表 1　阅读方法"])

    def test_multiple_pages(self):
        req = dict(
            mode="复习资料",
            teacher=False,
            color=True,
            material={
                "title": "多页练习",
                "sections": [
                    {"heading": "第一节", "items": [{"text": "巩固练习。" * 24}] * 40}
                ],
            },
        )
        data = self.c.post("/api/render", json=dict(req, output="pdf")).content
        with fitz.open(stream=data, filetype="pdf") as doc:
            self.assertGreater(len(doc), 1)
            self.assertAlmostEqual(doc[0].rect.width, 595, delta=2)
            response = self.c.post(
                "/api/render", json=dict(req, output="png", page=len(doc) + 1)
            )
            self.assertEqual(response.status_code, 400)

    def test_sheet_layout(self):
        from docx import Document
        from docx.oxml.ns import qn

        for paper, width, height in [("A3", 420, 297), ("8K", 390, 270)]:
            items = [
                dict(text=f"Q{i:03d} 请计算下列各题。", score=2) for i in range(50)
            ]
            req = dict(
                mode="智能出卷",
                teacher=False,
                color=False,
                paper=paper,
                seal=True,
                binding=True,
                space="large",
                material={
                    "title": "多栏试卷",
                    "sections": [{"heading": "计算题", "items": items}],
                },
            )

            def export(output):
                r = self.c.post("/api/render", json=dict(req, output=output))
                self.assertEqual(r.status_code, 200)
                return r.content

            with fitz.open(stream=export("pdf"), filetype="pdf") as doc:
                self.assertAlmostEqual(doc[0].rect.width, width * 72 / 25.4, delta=0.1)
                self.assertAlmostEqual(
                    doc[0].rect.height, height * 72 / 25.4, delta=0.1
                )
                self.assertGreater(len(doc), 1)
                text = "".join(p.get_text() for p in doc)
                for i in range(50):
                    self.assertEqual(text.count(f"Q{i:03d}"), 1)
                self.assertTrue(
                    any(
                        w[0] > doc[0].rect.width / 2 and "Q" in w[4]
                        for w in doc[0].get_text("words")
                    )
                )
            section = Document(io.BytesIO(export("docx"))).sections[0]
            self.assertAlmostEqual(section.page_width.mm, width, delta=0.1)
            self.assertEqual(section._sectPr.find(qn("w:cols")).get(qn("w:num")), "2")
            self.assertIn("wp:anchor", section.header._element.xml)
            self.assertIn("NUMPAGES", section.footer._element.xml)

    def test_planned_exam(self):
        import json

        self.c.post(
            "/api/settings",
            json=dict(name="ai", url="https://example.com/v1", model="test"),
        )
        req = dict(
            mode="智能出卷",
            grade="五年级",
            subject="语文",
            edition="统编版",
            volume="上册",
            scope="全册",
            kind="期末考试",
            score=10,
            difficulty="适中",
            online=False,
            extra="",
            plan=[
                dict(heading="选择题", count=1, points=3),
                dict(heading="阅读理解", count=2, points=7),
            ],
        )
        q = dict(text="请概括文章。", answer="示例答案", explanation="评分要点")
        doc = dict(
            title="冗长的标题",
            sections=[
                dict(
                    heading="选择题",
                    items=[
                        dict(
                            q, text="选择正确项（　）", options=["甲", "乙", "丙", "丁"]
                        )
                    ],
                ),
                dict(heading="阅读理解", passage="这是一段阅读材料。", items=[q, q]),
            ],
        )
        with patch.object(
            service,
            "invoke",
            AsyncMock(side_effect=[json.dumps(sample), json.dumps(doc)]),
        ) as call:
            bad = self.c.post("/api/generate", json=dict(req, score=11))
            self.assertEqual(bad.status_code, 422)
            call.assert_not_called()
            r = self.c.post("/api/generate", json=req)
            self.assertEqual(r.status_code, 200, r.text)
            self.assertEqual(call.await_count, 2)
        result = r.json()["material"]
        self.assertEqual(
            [q["score"] for part in result["sections"] for q in part["items"]],
            [3, 3, 4],
        )
        from .documents import rows
        from .models import Render

        rendered = "\n".join(
            t
            for _, t, _ in rows(
                Render(
                    material=result,
                    mode=req["mode"],
                    teacher=False,
                    color=False,
                    output="pdf",
                )
            )
        )
        for expected in [
            "一、选择题",
            "二、阅读理解",
            "D. 丁",
            "这是一段阅读材料",
            "共 7 分",
        ]:
            self.assertIn(expected, rendered)
        self.assertNotIn("示例答案", rendered)
        doc["sections"][0]["items"][0]["options"] = []
        with patch.object(service, "invoke", AsyncMock(return_value=json.dumps(doc))):
            r = self.c.post("/api/generate", json=req)
            self.assertEqual(r.status_code, 422)
            self.assertIn("选项", r.json()["detail"])

    def test_generation_stream(self):
        import json, httpx
        from functools import partial

        self.c.post(
            "/api/settings",
            json=dict(name="ai", url="https://example.com/v1", model="test"),
        )
        req = dict(
            mode="智能出卷",
            grade="八年级",
            subject="数学",
            edition="北师大版",
            volume="上册",
            scope="全册",
            kind="期中考试",
            score=100,
            difficulty="适中",
            online=False,
            extra="",
        )
        output = json.dumps(sample, ensure_ascii=False)

        def provider(request):
            self.assertTrue(json.loads(request.content)["stream"])
            chunks = [
                {"reasoning_content": "private"},
                {"content": output[:65]},
                {"content": output[65:]},
            ]
            body = (
                "".join(
                    "data: " + json.dumps({"choices": [{"delta": c}]}) + "\n\n"
                    for c in chunks
                )
                + "data: [DONE]\n\n"
            )
            return httpx.Response(
                200, headers={"Content-Type": "text/event-stream"}, text=body
            )

        def events(fn):
            with patch.object(
                service.httpx,
                "AsyncClient",
                partial(httpx.AsyncClient, transport=httpx.MockTransport(fn)),
            ):
                r = self.c.post("/api/generate/stream", json=req)
            self.assertNotIn("private", r.text)
            return [json.loads(line) for line in r.text.splitlines()]

        seq = events(provider)
        self.assertEqual(seq[0]["stage"], "prepare")
        self.assertTrue(any(e.get("heading") == "综合测试" for e in seq))
        self.assertEqual(seq[-2]["stage"], "check")
        self.assertEqual(seq[-1]["result"]["material"]["title"], sample["title"])

        def fallback(request):
            if json.loads(request.content).get("stream"):
                return httpx.Response(400)
            return httpx.Response(
                200, json={"choices": [{"message": {"content": output}}]}
            )

        seq = events(fallback)
        self.assertTrue(any(e.get("fallback") for e in seq))
        self.assertIn("result", seq[-1])
        with patch.object(
            service,
            "invoke",
            AsyncMock(
                side_effect=[
                    [dict(title="source", url="https://example.org")],
                    "not JSON",
                    output,
                ]
            ),
        ):
            seq = [
                json.loads(line)
                for line in self.c.post(
                    "/api/generate/stream", json=dict(req, online=True)
                ).text.splitlines()
            ]
            self.assertEqual(seq[1]["stage"], "search")
            self.assertTrue(
                any(e.get("attempt") == 2 and e.get("sources") == 1 for e in seq)
            )
        self.assertIn("error", events(lambda r: httpx.Response(401))[-1])
