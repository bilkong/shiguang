import hashlib
import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs

import httpx
from fastapi import HTTPException
from fastapi.testclient import TestClient
from . import service, netdisk
from .main import app


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.enterContext(patch.object(service, "DB", Path(temp.name) / "settings.db"))
        self.enterContext(patch.object(netdisk, "pending", {}))
        self.c = TestClient(app)
        self.path = "/api/delivery"
        self.product = dict(title="测试", source=dict(
            material=dict(title="资料", sections=[dict(heading="章节", items=[dict(text="第一条")])]),
            output="pdf", mode="复习资料", teacher=False, color=True))

    def test_manual(self):
        item = dict(title="学习计划", link="https://pan.baidu.com/s/demo", pwd="a123")
        self.assertEqual(self.c.post(self.path, json=item).status_code, 200)
        self.assertEqual(self.c.get(self.path).json()[0]["pwd"], "a123")
        self.assertEqual(self.c.post(self.path+"/1/save", json=dict(item, link="javascript:alert(0)")).status_code, 422)
        self.assertEqual(self.c.post(self.path+"/1/save", json=dict(item, pwd="new1")).json()["pwd"], "new1")
        self.assertEqual(self.c.post(self.path+"/1/remove", json={}).status_code, 200)
        self.assertFalse(self.c.get(self.path).json())

    def test_formats(self):
        self.c.post(self.path, json=self.product).raise_for_status()
        self.assertEqual(self.c.post(self.path+"/1/upload", json={"format":"pdf"}).status_code, 409)
        content = self.c.post(self.path+"/1/download", json={"format":"zip"}).raise_for_status().content
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            self.assertEqual(len(archive.namelist()), 2)
            self.assertTrue(archive.read("SG0001-测试.pdf").startswith(b"%PDF"))
            self.assertTrue(archive.read("SG0001-测试.docx").startswith(b"PK"))

    def test_cloud(self):
        data = b"x" * (netdisk.BLOCK + 12)
        corrupt = False
        def provider(req):
            q = req.url.params
            form = parse_qs(req.content.decode()) if req.url.path.endswith("xpan/file") else {}
            if req.url.path.endswith("device/code"):
                result = dict(user_code="abc", device_code="device")
            elif req.url.path.endswith("token"):
                result = dict(access_token="dummy-token", expires_in=3600)
            elif q["method"] == "precreate":
                result = dict(uploadid="abc", block_list=[0,1])
            elif q["method"] == "locateupload":
                result = dict(servers=[dict(server="https://d.pcs.baidu.com")])
            elif q["method"] == "upload":
                start = int(q["partseq"]) * netdisk.BLOCK
                result = dict(md5="invalid" if corrupt else hashlib.md5(data[start:start+netdisk.BLOCK]).hexdigest())
            else:
                self.assertEqual(q["method"], "create")
                self.assertTrue(form["path"][0].startswith("/apps/test/SG0001-"))
                result = dict(path=form["path"][0], fs_id=1234, size=len(data))
            return httpx.Response(200, json=result)
        self.enterContext(patch.object(netdisk, "client", lambda: httpx.Client(transport=httpx.MockTransport(provider))))
        self.enterContext(patch("backend.delivery.generate_file", return_value=("SG0001-demo",data)))
        self.c.post(self.path, json=dict(self.product, link="https://example.org/old")).raise_for_status()
        self.c.post(self.path+"/connect", json=dict(key="test",secret="test",app="test")).raise_for_status()
        self.c.post(self.path+"/confirm", json=dict(code="abc")).raise_for_status()
        self.assertEqual(self.c.get(self.path+"/status").json(), {"app":"test"})
        res = self.c.post(self.path+"/1/upload", json={"format":"pdf"}).raise_for_status().json()
        self.assertEqual(res["link"], "https://example.org/old")
        self.assertEqual(res["uploads"][0]["size"],len(data))
        corrupt = True
        self.assertEqual(self.c.post(self.path+"/1/upload", json={"format":"pdf"}).status_code, 502)
        self.assertEqual(self.c.get(self.path).json(),[res])
        self.assertIsNone(res["linkedUpload"])
        updated = self.c.post(self.path+"/1/save",json={"title":"测试","link":"https://example.org/new"}).json()
        self.assertEqual(updated["linkedUpload"], "1234")
        self.c.post(self.path+"/disconnect", json={}).raise_for_status()
        self.assertFalse(self.c.get(self.path+"/status").json()["app"])
        with self.assertRaises(HTTPException):
            netdisk.upload_host(dict(host="example.org"))
