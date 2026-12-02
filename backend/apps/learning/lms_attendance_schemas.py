"""Typed owned attendance history and explicit staff verification."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from ninja import Field, Schema
from pydantic import ConfigDict, StrictInt


class LmsAttendanceIn(Schema):
    model_config = ConfigDict(extra="forbid")
    expected_version: StrictInt = Field(ge=0)
    expected_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    status: Literal["present", "absent"]
    attended_seconds: StrictInt | None = Field(default=None, ge=0, le=604800)
    completion_override: bool = False
    reason: str = Field(min_length=12, max_length=2000)
    evidence_reference: str = Field(default="", max_length=1000)


class LmsAttendanceHistoryOut(Schema):
    version: int
    changed_at: datetime
    snapshot: dict


class LmsAttendanceRowOut(Schema):
    occurrence_id: str
    session_number: int
    start_at: datetime
    end_at: datetime
    timezone: str
    status: str
    previous_status: str | None
    attended_seconds: int | None
    verification_method: str | None
    verified_at: datetime | None
    stale: bool
    completion_override: bool
    version: int
    can_record: bool
    fingerprint: str
    reason: str
    evidence_reference: str
    history: list[LmsAttendanceHistoryOut]


class LmsAttendancePageOut(Schema):
    access_id: UUID
    learner_name: str
    delivery_kind: str
    items: list[LmsAttendanceRowOut]


class LmsAttendanceSavedOut(Schema):
    id: UUID
    version: int
    status: str
    verified_at: datetime
