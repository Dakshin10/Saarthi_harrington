"""Request/response contracts for cloud vision selection and consent."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

CANDIDATE_ID_PATTERN = r"^[A-Za-z0-9_\-]{1,64}$"
SHA256_PATTERN = r"^[0-9a-f]{64}$"
TOKEN_PART_PATTERN = r"^[A-Za-z0-9._\-]{1,64}$"
REASON_PATTERN = r"^[a-z_]{1,48}$"
MAX_REDACTION_REGIONS = 256

ScreenDecision = Literal[
    "ALLOW_CLOUD", "ALLOW_AFTER_REDACTION", "BLOCK_CLOUD", "LOCAL_ONLY_UNCERTAIN"
]


class VisionCandidateIn(BaseModel):
    """One device-side candidate.

    Geometry stays on the phone; only an id, mark and redacted label travel.
    """

    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=CANDIDATE_ID_PATTERN)
    mark: int = Field(ge=1, le=99, description="Number drawn on the crop next to this candidate")
    kind: Literal["accessibility", "ocr", "visual"]
    label: str | None = Field(
        default=None, max_length=80, description="Already-redacted device label"
    )


class RedactionAttestation(BaseModel):
    """What the phone's on-device redactor reports (redactor v2 provenance).

    Never trusted on its own: the server checks the engine token against its allowlist, binds the
    report to this request (observation id, SHA-256 of the received JPEG) and re-reads every
    declared filled region in the decoded pixels. v2 fields are optional in the schema so an old
    client gets a clear refusal reason instead of a 422.
    """

    model_config = ConfigDict(extra="forbid")

    engine_id: str = Field(max_length=64)
    verified: bool
    ocr_lines_redacted: int = Field(ge=0)
    uncovered_text_ratio: float = Field(ge=0.0, le=1.0)
    redactor_version: str = Field(max_length=32)
    engine_version: str | None = Field(default=None, pattern=TOKEN_PART_PATTERN)
    model_sha256: str | None = Field(default=None, pattern=SHA256_PATTERN)
    mode: Literal["private_values", "all_text"] | None = None
    # Solid-filled regions [left, top, right, bottom) in submitted-image px.
    regions: list[tuple[int, int, int, int]] = Field(
        default_factory=list, max_length=MAX_REDACTION_REGIONS
    )
    image_sha256: str | None = Field(default=None, pattern=SHA256_PATTERN)
    observation_id: str | None = Field(default=None, max_length=128)

    @field_validator("regions")
    @classmethod
    def _regions_well_formed(
        cls, v: list[tuple[int, int, int, int]]
    ) -> list[tuple[int, int, int, int]]:
        for left, top, right, bottom in v:
            if left < 0 or top < 0 or right <= left or bottom <= top:
                raise ValueError("redaction region must be a non-empty box in image px")
        return v

    @property
    def engine_token(self) -> str | None:
        """`engine_id@engine_version#model_sha256`, the exact identity the allowlist names."""
        if not self.engine_version or not self.model_sha256:
            return None
        return f"{self.engine_id}@{self.engine_version}#{self.model_sha256}"


class ScreenPolicy(BaseModel):
    """The phone's screen-level classification of the captured frame (Selective Cloud Vision)."""

    model_config = ConfigDict(extra="forbid")

    policy_version: str = Field(min_length=1, max_length=32)
    decision: ScreenDecision
    reasons: list[str] = Field(default_factory=list, max_length=32)
    private_value_lines: int = Field(ge=0, le=10_000)
    content_lines: int = Field(ge=0, le=10_000)
    kept_label_lines: int = Field(ge=0, le=10_000)

    @field_validator("reasons")
    @classmethod
    def _reason_codes(cls, v: list[str]) -> list[str]:
        if any(re.fullmatch(REASON_PATTERN, r) is None for r in v):
            raise ValueError("reason codes are lowercase identifiers")
        return v


class VisionSelectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    observation_id: str = Field(min_length=1, max_length=128)
    task_key: str = Field(min_length=1, max_length=64, pattern=CANDIDATE_ID_PATTERN)
    goal: str = Field(
        min_length=1, max_length=200, description="Step target text, not the user's speech"
    )
    language: Literal["en", "ta", "hi", "kn", "te", "ml"] = "en"
    candidates: list[VisionCandidateIn] = Field(min_length=1)
    image_jpeg_base64: str = Field(min_length=1)
    image_width: int = Field(ge=1)
    image_height: int = Field(ge=1)
    redaction: RedactionAttestation
    screen_policy: ScreenPolicy | None = None
    sensitive_screen: bool = False
    secure_window: bool = False

    @model_validator(mode="after")
    def _unique_ids_and_marks(self) -> VisionSelectRequest:
        ids = [c.id for c in self.candidates]
        marks = [c.mark for c in self.candidates]
        if len(set(ids)) != len(ids):
            raise ValueError("candidate ids must be unique")
        if len(set(marks)) != len(marks):
            raise ValueError("candidate marks must be unique")
        return self


SelectStatus = Literal["selected", "abstain", "refused"]


class VisionSelectResponse(BaseModel):
    status: SelectStatus
    candidate_id: str | None = None
    selection_confidence: float | None = None
    reason: str
    observation_id: str


class VisionConsentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    granted: bool
    disclosure_version: str = Field(default="", max_length=32)

    @field_validator("disclosure_version")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()


class VisionConsentOut(BaseModel):
    granted: bool
    disclosure_version: str
    granted_at: datetime | None
    revoked_at: datetime | None
    cloud_enabled: bool = Field(
        description="Server master switch; transmission also needs this true"
    )
