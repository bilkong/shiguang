"""Local Xiaohongshu editorial calendar. Publishing stays with the author."""
from contextlib import contextmanager
from datetime import date, timedelta
from typing import Annotated, Literal, get_args

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StringConstraints

from .delivery import database
from .workshop import ask

router = APIRouter(prefix="/api/daily")
ANGLES = ["常见误区", "一步一步做", "对比示范", "随手小练习", "读者问答", "生活场景", "一周清单"]
CoverStyle = Literal["classic", "journal", "editorial", "ink", "fox", "chalk", "meadow", "folio"]


class Preferences(BaseModel, str_strip_whitespace=True):
    audience: str = Field("", max_length=80)
    topic: str = Field("", max_length=120)
    tone: str = Field("", max_length=60)
    extra: str = Field("", max_length=300)
    coverStyle: CoverStyle | Literal["rotate"] = "classic"


DEFAULTS = Preferences(audience="初中生家长", topic="八年级语文阅读与写作", tone="像老师和家长聊天，简洁具体")


def rotating_style(day: date) -> CoverStyle:
    styles = get_args(CoverStyle)
    return styles[day.toordinal() % len(styles)]


def resolve(prefs):
    return {key: value or getattr(DEFAULTS, key)
            for key, value in prefs.model_dump(exclude={"coverStyle"}).items()}


Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=32)]


class Card(BaseModel, str_strip_whitespace=True):
    heading: str = Field(min_length=1, max_length=20)
    text: str = Field(min_length=1, max_length=110)


class Content(BaseModel, str_strip_whitespace=True):
    titles: list[Title] = Field(min_length=3, max_length=3)
    body: str = Field(min_length=1, max_length=1600)
    tags: str = Field(max_length=180)
    cards: list[Card] = Field(min_length=3, max_length=3)


class Draft(Content):
    coverStyle: CoverStyle = "classic"
    selected: int = Field(0, ge=0, le=2)
    published: bool = False
    views: int | None = Field(None, ge=0, le=999999999)
    saves: int | None = Field(None, ge=0, le=999999999)
    follows: int | None = Field(None, ge=0, le=999999999)


class Generate(BaseModel):
    day: date = Field(default_factory=date.today)
    coverStyle: CoverStyle | None = None
    onlyEmpty: bool = False
    focus: str = Field("", max_length=180)


class Edit(BaseModel):
    day: date
    draft: Draft
    id: int = Field(0, ge=0)
    version: int = Field(0, ge=0)


@contextmanager
def storage():
    with database() as db:
        db.execute("CREATE TABLE IF NOT EXISTS daily_settings (id INTEGER PRIMARY KEY, data TEXT)")
        db.execute("""CREATE TABLE IF NOT EXISTS daily_notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT, day TEXT NOT NULL,
            version INTEGER NOT NULL, data TEXT NOT NULL)""")
        db.execute("CREATE INDEX IF NOT EXISTS daily_by_day ON daily_notes(day)")
        yield db


def preferences(db):
    row = db.execute("SELECT data FROM daily_settings WHERE id=1").fetchone()
    return Preferences.model_validate_json(row[0]) if row else Preferences()


def record(row):
    return dict(id=row["id"], day=row["day"], version=row["version"],
                draft=Draft.model_validate_json(row["data"]))


@router.get("")
def calendar(start: date):
    end = date.fromordinal(min(date.max.toordinal(), start.toordinal() + 6))
    with storage() as db:
        rows = db.execute("SELECT * FROM daily_notes WHERE day BETWEEN ? AND ? ORDER BY id DESC",
                          (start.isoformat(), end.isoformat()))
        prefs = preferences(db)
        rotation = [rotating_style(start + timedelta(days=i)) for i in range((end-start).days + 1)]
        return dict(settings=prefs, defaults=DEFAULTS, angles=ANGLES, rotation=rotation,
                    notes=[record(row) for row in rows])


@router.post("/settings")
def configure(prefs: Preferences):
    with storage() as db:
        db.execute("INSERT OR REPLACE INTO daily_settings VALUES(1, ?)", (prefs.model_dump_json(),))
    return prefs


def require_empty(db, day):
    if db.execute("SELECT 1 FROM daily_notes WHERE day=?", (day.isoformat(),)).fetchone():
        raise HTTPException(409, "这一天已有笔记，请刷新查看。")


def save(edit: Edit, only_empty=False):
    with storage() as db:
        db.execute("BEGIN IMMEDIATE")
        if only_empty:
            require_empty(db, edit.day)
        data = edit.draft.model_dump_json()
        day = edit.day.isoformat()
        key = edit.id
        if key:
            changed = db.execute("""UPDATE daily_notes SET data=?, version=version+1
                WHERE id=? AND day=? AND version=?""", (data, key, day, edit.version))
            if not changed.rowcount:
                raise HTTPException(409, "笔记已在别处修改，请复制未保存内容后刷新。")
        else:
            key = db.execute("INSERT INTO daily_notes(day,version,data) VALUES(?,1,?)",
                             (day, data)).lastrowid
        return record(db.execute("SELECT * FROM daily_notes WHERE id=?", (key,)).fetchone())


@router.post("/save")
def update(edit: Edit):
    return save(edit)


PROMPT = """你是教育类小红书编辑。用中文为指定读者写一篇可独立使用的原创图文笔记。
以本次指定的 focus 为优先选题，若为空就结合 topic、发布日与栏目 angle 自选一个具体问题。
结合受众、口吻和补充要求。避开 recent 中已有标题、例子与切入点，不要只是改写标题。
从一个真实可遇到的困惑切入，给出具体做法、原创例子和可立即尝试的小任务，有题目就给答案或示范。
收尾提出与主题相关的具体问题，让读者愿意回来继续学。不要强求关注、点赞、私信或站外引流。
不得虚构亲身经历、身份、学生案例、热度、效果或商品信息。不要使用个人隐私或承诺提分。
只输出以下结构，标题用三种不同角度，均适合同一正文和配图，每个尽量不超过20字。
body 约250至450字，自然分段，不含标题、标签或 Markdown。tags 为3至5个真实相关的话题词，以空格分隔。
cards 必须恰好3张，按问题、示范、练习或清单组织，读图也能学会。每张 heading 不超过14字，text 约40至80字。
{"titles":["问题式","方法式","场景式"],"body":"完整正文","tags":"#话题一 #话题二 #话题三",
"cards":[{"heading":"短标题","text":"具体内容"},{"heading":"短标题","text":"具体内容"},{"heading":"短标题","text":"具体内容"}]}"""


@router.post("/generate")
async def generate(req: Generate):
    with storage() as db:
        if req.onlyEmpty:
            require_empty(db, req.day)
        settings = preferences(db)
        prefs = resolve(settings)
        recent = []
        for row in db.execute("SELECT data FROM daily_notes ORDER BY id DESC LIMIT 20"):
            note = Draft.model_validate_json(row["data"])
            recent.append(note.titles[note.selected])
    context = dict(**prefs, day=req.day.isoformat(), angle=ANGLES[req.day.weekday()],
                   focus=req.focus.strip(), recent=recent)
    content = await ask(PROMPT, context, Content)
    if len(set(content.titles)) != 3 or set(recent).intersection(content.titles):
        raise HTTPException(422, "生成的标题有重复，请换个切入点再试。")
    style = req.coverStyle or settings.coverStyle
    if style == "rotate":
        style = rotating_style(req.day)
    return save(Edit(day=req.day, draft=Draft(**content.model_dump(), coverStyle=style)), req.onlyEmpty)
