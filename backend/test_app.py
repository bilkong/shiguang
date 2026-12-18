import json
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

    def test_settings(self):
        cfg = dict(name="ai", url="https://example.com/v1", key="secret", model="test")
        self.assertTrue(self.c.post("/api/settings", json=cfg).json()["hasKey"])
        self.assertNotIn("secret", self.c.get("/api/settings").text)
        cfg.update(url="https://example.org/v1", key="")
        self.assertFalse(self.c.post("/api/settings", json=cfg).json()["hasKey"])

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
            with patch.object(
                service, "invoke", AsyncMock(side_effect=["无效", json.dumps(sample)])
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
