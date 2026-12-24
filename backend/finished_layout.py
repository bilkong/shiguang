"""Manual changes on a finished copy. Obsolete mode and table hints are ignored."""
from pydantic import BaseModel, Field
from .models import ParagraphEdits


class Layout(BaseModel):
    edits: ParagraphEdits = Field(default_factory=dict)
    standardLayout: bool = False
    templateIds: dict[str, str] | None = Field(None, max_length=500)


class PreviewRequest(BaseModel):
    version: int
    layout: Layout | None = None
