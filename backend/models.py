from typing import Annotated, Literal
from pydantic import BaseModel, Field, ConfigDict, model_validator

SchoolMode = Literal["智能出卷", "备课资料", "复习资料"]


Mode = SchoolMode | Literal["幼儿早教"]
SectionStyle = Literal["smart", "table", "text"]


class EarlyRequest(BaseModel):
    mode: Literal["幼儿早教"]
    age: Literal["2–3 岁", "3–4 岁", "4–5 岁", "5–6 岁"]
    area: Literal[
        "英语启蒙", "思维训练", "数感启蒙", "语言表达", "科学探索", "情绪与社交"
    ]
    kind: Literal["亲子游戏", "互动故事", "一周计划"]
    minutes: Literal[5, 10, 15, 20]
    scope: str = Field(min_length=1, max_length=500)
    extra: str = Field("", max_length=3000)
    online: bool = False


class ExamPart(BaseModel):
    heading: str = Field(min_length=1, max_length=32)
    count: int = Field(ge=1, le=80)
    points: int = Field(ge=1, le=500)

    def scores(self):
        base, extra = divmod(self.points, self.count)
        return [base] * (self.count - extra) + [base + 1] * extra


class RequestData(BaseModel):
    plan: list[ExamPart] | None = Field(None, min_length=1, max_length=12)
    mode: SchoolMode
    grade: str
    subject: str
    region: str = ""
    edition: str
    volume: str
    scope: str = Field(min_length=1, max_length=500)
    kind: str
    score: int = Field(ge=1, le=500)
    difficulty: str
    extra: str = Field(max_length=3000)
    online: bool


class Figure(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    type: Literal["polygon", "function"]
    points: list[tuple[float, float]] = Field(default_factory=list, max_length=12)
    coefficients: tuple[float, float, float] = (0, 1, 0)

    @model_validator(mode="after")
    def valid(self):
        if self.type == "polygon" and len(set(self.points)) < 3:
            raise ValueError("多边形需要三个不同的点")
        if any(
            abs(x) > 10000
            for x in (*self.coefficients, *(v for p in self.points for v in p))
        ):
            raise ValueError("坐标超出范围")
        return self


class Block(BaseModel):
    cells: list[str] = Field(default_factory=list, max_length=3)
    options: list[str] = Field(default_factory=list, max_length=8)
    text: str = Field(min_length=1, max_length=6000)
    score: int = Field(0, ge=0)
    answer: str = ""
    explanation: str = ""
    figure: Figure | None = None


class RuleUse(BaseModel):
    revision: int
    subject: str = ''
    grade: str = ''
    topic: str = ''
    scene: str = ''
    ids: list[str]


class ReadingLayout(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    id: str = Field('reading', pattern=r'^[a-z0-9_-]{1,64}$')
    name: str = Field('语文阅读排版', min_length=1, max_length=48)
    enabled: bool = True
    subject: str = Field('语文', max_length=24)
    grade: str = Field('', max_length=16)
    kind: str = Field('阅读理解', max_length=40)
    area: Literal['line','blank','dashed','grid','tian','mi','pinyin','essay','english','axis','vertical'] = 'line'
    font: Literal['默认','宋体','黑体','楷体','Arial','Times New Roman'] = '默认'
    size: int = Field(11, ge=9, le=20)
    leading: int = Field(175, ge=110, le=250)
    align: Literal['left','center','right','justify'] = 'left'
    gap: int = Field(9, ge=0, le=40)
    paragraphGap: int = Field(0, ge=0, le=36)
    questionNumbers: bool = True
    sectionNumbers: bool = True
    optionStyle: Literal['letter','bracket','pause'] = 'letter'
    columns: Literal[1,2] = 1
    newPage: bool = False
    perPage: int = Field(0, ge=0, le=60)
    cells: int = Field(16, ge=4, le=32)
    indent: int = Field(2, ge=0, le=4)
    paragraphs: Literal['auto', 'numbered', 'none'] = 'auto'
    lines: bool = True
    simple: int = Field(1, ge=1, le=24)
    analysis: int = Field(2, ge=1, le=24)
    maximum: int = Field(3, ge=1, le=24)
    spacing: int = Field(23, ge=16, le=40)
    numbering: Literal['full', 'half', 'circle', 'none'] = 'full'

    @model_validator(mode='after')
    def check_lines(self):
        if max(self.simple, self.analysis) > self.maximum:
            raise ValueError('行数不能超过最大行数')
        return self


class Section(BaseModel):
    readingKey: bool = False
    ruleUse: RuleUse | None = None
    reviewStyle: SectionStyle = "smart"
    columns: list[str] = Field(default_factory=list, max_length=4)
    caption: str = Field("", max_length=100)
    pictures: list[str] = Field(default_factory=list, max_length=6)
    layout: Literal["场景", "图卡"] = "图卡"
    english: bool = False
    reading: Literal["", "prose", "other"] = ""
    passage: str = Field("", max_length=10000)
    heading: str
    items: list[Block] = Field(min_length=1)

    @model_validator(mode="after")
    def check_columns(self):
        if self.columns and (len(self.columns) < 2 or any(not c.strip() for c in self.columns)):
            raise ValueError("表格需要 2 至 4 个列名")
        if any(len(i.cells) != max(0, len(self.columns) - 1) for i in self.items):
            raise ValueError("表格每行须由 text 和其余各列 cells 组成")
        return self


class Material(BaseModel):
    title: str
    sections: list[Section] = Field(min_length=1)

    def check_size(self, mode: Mode):
        if mode != "复习资料" and (
            len(self.sections) > 30 or any(len(section.items) > 80 for section in self.sections)
        ):
            raise ValueError("资料小节或条目过多")


class MaterialRequest(BaseModel):
    standardLayout: bool = False
    material: Material
    mode: Mode

    @model_validator(mode="after")
    def check_size(self):
        self.material.check_size(self.mode)
        return self


class ParagraphEdit(BaseModel):
    model_config = ConfigDict(extra='forbid')
    text: str | None = Field(None, max_length=10000)
    align: Literal['left', 'center', 'right'] | None = None
    bold: bool | None = None
    deleted: bool = False


ParagraphKey = Annotated[str, Field(pattern=r'^(title|[1-9]\d{0,5}\.(heading|[pqae][1-9]\d{0,5}))$')]
ParagraphEdits = Annotated[dict[ParagraphKey, ParagraphEdit], Field(max_length=5000)]


MaterialKind = Literal["document", "exercise", "mono", "answers", "tracker", "award"]


class Render(MaterialRequest):
    materialKind: MaterialKind = "document"
    edits: ParagraphEdits = Field(default_factory=dict)
    templateIds: dict[str, str] = Field(default_factory=dict, max_length=500)
    layouts: dict[str, ReadingLayout] = Field(default_factory=dict, max_length=500)
    readingLayout: ReadingLayout = Field(default_factory=ReadingLayout)
    color: bool
    teacher: bool
    output: Literal["pdf", "docx", "zip", "png"]
    page: int = Field(1, ge=1)
    paper: Literal["A4", "A3", "8K"] = "A4"
    seal: bool = False
    binding: bool = False
    numbering: bool = True
    space: Literal["none", "normal", "large"] = "normal"

    @property
    def handout(self):
        return self.mode == '复习资料' and self.materialKind == 'document'

    def has_item_edits(self, section: int):
        return any(key.startswith((f'{section}.q', f'{section}.a', f'{section}.e')) for key in self.edits)
