import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from . import daily, service
from .main import app


def content(topic="写作"):
    return dict(titles=[topic + suffix for suffix in ["怎么练", "小技巧", "练习题"]],
                body="正文", tags="#学习",
                cards=[dict(heading="步骤", text=str(i)) for i in range(3)])


class DailyTests(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(service, "DB", Path(tmp) / "settings.db"))
        self.invoke = self.enterContext(patch.object(service, "invoke"))
        self.invoke.return_value = json.dumps(content())
        self.client = self.enterContext(TestClient(app))
        self.day = "2026-12-29"

    def post(self, path, **values):
        return self.client.post("/api/daily/" + path, json=values)

    def week(self):
        return self.client.get("/api/daily", params={"start": self.day}).raise_for_status().json()

    def context(self):
        return json.loads(self.invoke.call_args.args[1][1]["content"])

    def test_defaults_and_preferences(self):
        self.post("generate").raise_for_status()
        self.assertEqual(self.context()["topic"], daily.DEFAULTS.topic)
        self.post("settings", audience="  小学家长 ", tone="  ", topic="口算").raise_for_status()
        self.assertEqual(self.week()["settings"]["audience"], "小学家长")
        self.invoke.return_value = json.dumps(content("口算"))
        self.post("generate", day=self.day, focus="进位").raise_for_status()
        data = self.context()
        self.assertEqual(data["tone"], daily.DEFAULTS.tone)
        self.assertEqual(data["topic"], "口算")
        self.assertEqual(data["focus"], "进位")
        self.assertEqual(data["angle"], daily.ANGLES[1])
        self.assertEqual(data["recent"], ["写作怎么练"])
        self.assertNotIn("正文", str(data))
        self.post("settings").raise_for_status()
        self.assertFalse(self.week()["settings"]["topic"])

    def test_multiple_and_edit_conflict(self):
        note = self.post("generate", day=self.day).raise_for_status().json()
        note["draft"].update(published=True, views=100, saves=0, follows=3, selected=2)
        saved = self.post("save", **note).raise_for_status().json()
        self.assertEqual(self.post("save", **note).status_code, 409)
        self.invoke.return_value = json.dumps(content("阅读"))
        second = self.post("generate", day=self.day).raise_for_status().json()
        self.assertEqual(self.context()["recent"], ["写作练习题"])
        self.assertEqual(self.week()["notes"], [second, saved])
        self.assertEqual(self.post("generate", day=self.day, onlyEmpty=True).status_code, 409)
        self.assertEqual(self.invoke.await_count, 2)

    def test_cover_preferences_rotation_and_override(self):
        self.assertEqual(self.week()["settings"]["coverStyle"], "classic")
        self.post("settings", coverStyle="journal").raise_for_status()
        note = self.post("generate", day=self.day).raise_for_status().json()
        self.assertEqual(note["draft"]["coverStyle"], "journal")
        self.assertNotIn("coverStyle", self.context())
        self.post("settings", coverStyle="rotate").raise_for_status()
        week = self.week()
        self.assertEqual(week["notes"][0]["draft"]["coverStyle"], "journal")
        self.assertEqual(len(set(week["rotation"][:7])), 7)
        self.invoke.return_value = json.dumps(content("轮换"))
        other = self.post("generate", day="2026-12-30", onlyEmpty=True).raise_for_status().json()
        self.assertEqual(other["draft"]["coverStyle"], week["rotation"][1])
        self.invoke.return_value = json.dumps(content("指定"))
        override = self.post("generate", day=self.day, coverStyle="chalk").raise_for_status().json()
        self.assertEqual(override["draft"]["coverStyle"], "chalk")
        self.assertEqual(self.post("settings", coverStyle="bad").status_code, 422)

    def test_existing_drafts_have_a_stable_style(self):
        with daily.storage() as db:
            db.execute("INSERT INTO daily_settings VALUES(1, ?)", ('{"topic":"作文"}',))
            db.execute("INSERT INTO daily_notes(day,version,data) VALUES(?,1,?)",
                       (self.day, json.dumps(content())))
        self.assertEqual(self.week()["settings"]["coverStyle"], "classic")
        self.post("settings", coverStyle="ink").raise_for_status()
        note = self.week()["notes"][0]
        self.assertEqual(note["draft"]["coverStyle"], "classic")
        note["draft"]["coverStyle"] = "fox"
        self.post("save", **note).raise_for_status()
        self.assertEqual(self.week()["notes"][0]["draft"]["coverStyle"], "fox")
        self.invoke.assert_not_called()

    def test_bad_reply_does_not_change_notes(self):
        note = self.post("generate", day=self.day).raise_for_status().json()
        for reply in [content(), {}, dict(content("新"), cards=[]), dict(content("新"), titles=["a"]*3)]:
            self.invoke.return_value = json.dumps(reply)
            self.assertEqual(self.post("generate", day=self.day).status_code, 422)
        self.assertEqual(self.week()["notes"], [note])

    def test_offline_calendar_boundaries(self):
        for day in ("2026-12-28", self.day, "2027-01-04", "2027-01-05"):
            self.post("save", day=day, draft=content()).raise_for_status()
        self.assertEqual([n["day"] for n in self.week()["notes"]], ["2027-01-04", self.day])
        self.assertEqual(self.post("save", day=self.day, draft=dict(content(), follows=-1)).status_code, 422)
        self.invoke.assert_not_called()
