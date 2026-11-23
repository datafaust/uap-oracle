"""Non-streaming POST /api/ask contract.

Evidence is assembled by the application from retrieved source passages. Providers
may return answer text and evidence IDs only; source metadata never comes from a
model. Validation checks citation membership, not whether a claim is supported.
"""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


NonBlank = Annotated[str, StringConstraints(min_length=1, pattern=r"\S")]


class AskSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AskRequest(AskSchema):
    question: Annotated[NonBlank, Field(max_length=500)]
    collection_id: NonBlank | None = None
    collection_ids: list[NonBlank] | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def unambiguous_selection(self) -> Self:
        if self.collection_ids is not None:
            if self.collection_id is not None:
                raise ValueError("Use collection_id or collection_ids, not both")
            self.collection_ids = list(dict.fromkeys(self.collection_ids))
        return self


class EvidenceSource(AskSchema):
    """Existing retrieval source fields, including the original local PDF route."""

    system: NonBlank
    collection_id: NonBlank
    collection_url: str | None
    document_url: str | None  # Verified direct URL only; null remains valid.
    original_filename: NonBlank
    sha256: NonBlank
    asset_url: Annotated[str, Field(pattern=r"^/api/assets/[^/?#\s]+(?:\?collection_id=nara-597821-ocr-pilot)?$")]


class Evidence(AskSchema):
    """Trusted retrieved evidence supplied to the model, with unchanged IDs/text."""

    evidence_id: NonBlank = Field(description="Application-assigned ID within this response/context")
    document_id: NonBlank
    chunk_id: NonBlank
    title: str | None
    passage: NonBlank
    page_start: int = Field(ge=1, strict=True, description="1-based PDF page index, inclusive")
    page_end: int = Field(ge=1, strict=True, description="1-based PDF page index, inclusive")
    score: float = Field(allow_inf_nan=False)
    extraction_ok: bool | None
    source: EvidenceSource
    # Existing retrieval provenance, preserved verbatim for model and client.
    asset_type: Literal["derived_pdf"] | None = Field(default=None, exclude_if=lambda value: value is None)
    source_pages: list[dict] = Field(default_factory=list, exclude_if=lambda value: not value)

    @model_validator(mode="after")
    def ordered_pages(self) -> Self:
        if self.page_end < self.page_start:
            raise ValueError("page_end must be at least page_start")
        return self


class Citation(AskSchema):
    """Resolve document/page/asset details through evidence, never model metadata."""

    evidence_id: NonBlank


class Answer(AskSchema):
    text: NonBlank
    citations: list[Citation] = Field(min_length=1)


class AskError(AskSchema):
    code: Literal["retrieval_unavailable", "provider_unavailable", "provider_timeout", "invalid_model_output"]
    message: NonBlank = Field(description="Safe client-facing detail, without raw provider output")


class LibraryResult(AskSchema):
    collection_id: NonBlank
    status: Literal["available", "unavailable"]
    retrieved_count: int = Field(ge=0)
    evidence_count: int = Field(ge=0)


class AskResponse(AskSchema):
    question: NonBlank
    status: Literal["answered", "insufficient_evidence", "error"]
    answer: Answer | None = None
    evidence: list[Evidence] = Field(default_factory=list)
    libraries: list[LibraryResult] = Field(default_factory=list)
    insufficient_evidence_reason: NonBlank | None = None
    error: AskError | None = None

    @model_validator(mode="after")
    def consistent_response(self) -> Self:
        ids = [item.evidence_id for item in self.evidence]
        if len(ids) != len(set(ids)):
            raise ValueError("evidence IDs must be unique")
        if self.status == "answered":
            if self.answer is None or self.error is not None or self.insufficient_evidence_reason is not None:
                raise ValueError("answered requires an answer and no error or insufficiency reason")
            if any(c.evidence_id not in ids for c in self.answer.citations):
                raise ValueError("citations must reference supplied evidence IDs")
        elif self.status == "insufficient_evidence":
            if self.answer is not None or self.error is not None or self.insufficient_evidence_reason is None:
                raise ValueError("insufficient_evidence requires a reason and no answer or error")
        elif self.error is None or self.answer is not None or self.insufficient_evidence_reason is not None:
            raise ValueError("error requires error details and no answer or insufficiency reason")
        return self
