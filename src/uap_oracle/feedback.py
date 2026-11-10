"""Local, append-only answer ratings; independent of retrieval and generation."""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from .generation import get_answer_provider


FEEDBACK_PATH = Path("data/evaluations/answer_feedback.jsonl")
NonBlank = Annotated[str, StringConstraints(min_length=1, pattern=r"\S")]


class FeedbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: Annotated[NonBlank, Field(max_length=500)]
    answer: Annotated[NonBlank, Field(max_length=65536)]
    feedback: Literal["yes", "partial", "no"]
    cited_evidence_ids: Annotated[
        list[Annotated[NonBlank, Field(max_length=256)]], Field(min_length=1, max_length=50)
    ]


def append_feedback(request: FeedbackRequest) -> None:
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **request.model_dump(),
        # /api/ask has no model field: this is the server configuration at receipt.
        "model": get_answer_provider().model,
        "comment": None,
    }
    FEEDBACK_PATH.parent.mkdir(parents=True, exist_ok=True)
    # Serialize newlines in user text; each submission occupies exactly one line.
    with FEEDBACK_PATH.open("a", encoding="utf-8") as log:
        log.write(json.dumps(entry, ensure_ascii=True) + "\n")
