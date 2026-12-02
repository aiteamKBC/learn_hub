"""Typed local answers and source-derived monthly assignment presentation."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from ninja import Field, Schema
from pydantic import ConfigDict


class LmsWorkStrict(Schema):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class LmsWorkTimeEntry(LmsWorkStrict):
    topic: str = Field(default="", max_length=500)
    date: str = Field(default="", max_length=10)
    hours: float = Field(default=0, ge=0, le=8)


class LmsWorkClaim(LmsWorkStrict):
    code: str = Field(max_length=80)
    explanation: str = Field(default="", max_length=20000)
    evidenceIds: list[str] = Field(default_factory=list, max_length=100)


class LmsWorkEvidenceLink(LmsWorkStrict):
    id: str = Field(max_length=160)
    url: str = Field(default="", max_length=2000)
    points: str = Field(default="", max_length=500)


class LmsWorkSelectedFile(LmsWorkStrict):
    id: str = Field(default="", max_length=128)
    name: str = Field(default="", max_length=255)


class LmsWorkSlide(LmsWorkStrict):
    title: str = Field(default="", max_length=500)
    body: str = Field(default="", max_length=12000)


class LmsMonthlyAnswers(LmsWorkStrict):
    month: str = Field(default="", max_length=7)
    understood: str = Field(default="", max_length=20000)
    gainedSkills: str = Field(default="", max_length=20000)
    lmsReflection: str = Field(default="", max_length=20000)
    integratedReflection: str = Field(default="", max_length=20000)
    careerImpact: str = Field(default="", max_length=20000)
    jobImpact: str = Field(default="", max_length=20000)
    employerImpact: str = Field(default="", max_length=20000)
    actionPlan: str = Field(default="", max_length=20000)
    epaPreparedness: str = Field(default="", max_length=20000)
    plannedReviewed: bool = False
    newKnowledge: bool = False
    newSkills: bool = False
    sharingConsent: bool = False
    employerBenefit: bool = False
    presentationReviewed: bool = False
    meetingKey: str = Field(default="", max_length=128)
    presentationToken: str = Field(default="", max_length=1000)
    timeEntries: list[LmsWorkTimeEntry] = Field(default_factory=list, max_length=366)
    evidence: list[LmsWorkEvidenceLink] = Field(default_factory=list, max_length=100)
    claims: list[LmsWorkClaim] = Field(default_factory=list, max_length=1000)
    slides: list[LmsWorkSlide] = Field(default_factory=list, max_length=200)
    answerFile: LmsWorkSelectedFile = Field(default_factory=LmsWorkSelectedFile)
    uploadedPresentation: LmsWorkSelectedFile = Field(default_factory=LmsWorkSelectedFile)


class LmsReflectionClaim(LmsWorkStrict):
    code: str = Field(max_length=80)
    explanation: str = Field(default="", max_length=20000)
    before: int | None = Field(default=None, ge=1, le=5)
    after: int | None = Field(default=None, ge=1, le=5)


class LmsReflectionAnswers(LmsWorkStrict):
    learningReflection: str = Field(default="", max_length=50000)
    claims: list[LmsReflectionClaim] = Field(default_factory=list, max_length=1000)
    applicationType: Literal["", "already", "plan", "unsure"] = ""
    applicationText: str = Field(default="", max_length=20000)
    evidence: list[str] = Field(default_factory=list, max_length=100)
    evidenceConsent: bool = False
    selectedBenefits: list[str] = Field(default_factory=list, max_length=12)
    benefitExplanation: str = Field(default="", max_length=20000)
    actualTimeHours: float | None = Field(default=None, ge=0, le=3000)
    dateCompleted: str = Field(default="", max_length=10)
    paidHours: Literal["", "yes", "no"] = "yes"
    otjhConfirmed: bool = False
    signedDeclaration: bool = False


class LmsWorkAnswers(LmsWorkStrict):
    assignmentAnswer: str = Field(default="", max_length=50000)
    whatYouLearned: str = Field(default="", max_length=20000)
    businessImpact: str = Field(default="", max_length=20000)
    actualTimeHours: float = Field(default=0, ge=0, le=3000)
    monthlyAssignment: LmsMonthlyAnswers = Field(default_factory=LmsMonthlyAnswers)
    reflection: LmsReflectionAnswers | None = None


class LmsWorkSaveIn(LmsWorkStrict):
    expected_version: int = Field(ge=0)
    source_revision: str = Field(max_length=128)
    answers: LmsWorkAnswers


class LmsWorkVersionIn(LmsWorkStrict):
    expected_version: int = Field(ge=1)


class LmsWorkCheckOut(Schema):
    key: str
    label: str
    passed: bool


class LmsWorkFileOut(Schema):
    id: UUID
    filename: str
    purpose: str
    mime_type: str
    size_bytes: int
    status: str


class LmsWorkResourceOut(Schema):
    id: str
    name: str


class LmsWorkTopicOut(Schema):
    id: str
    name: str
    question: str
    instructions: str
    resources: list[LmsWorkResourceOut]


class LmsWorkKsbOut(Schema):
    code: str
    title: str
    description: str


class LmsWorkHolidayOut(Schema):
    date: str
    title: str


class LmsWorkCalendarOut(Schema):
    today: str
    coveredYears: list[int]
    bankHolidays: list[LmsWorkHolidayOut]


class LmsWorkHistoryOut(Schema):
    version: int
    status: str
    feedback: str
    changed_at: datetime


class LmsWorkDocumentOut(Schema):
    id: UUID | None
    topic_id: str
    version: int
    status: str
    answers: LmsWorkAnswers
    checks: list[LmsWorkCheckOut]
    feedback: str
    submitted_at: datetime | None
    reviewed_at: datetime | None
    source_changed: bool
    history: list[LmsWorkHistoryOut]


class LmsWorkPageOut(Schema):
    source_revision: str
    engine: str
    title: str
    expected_hours: float
    topics: list[LmsWorkTopicOut]
    ksbs: list[LmsWorkKsbOut]
    calendar: LmsWorkCalendarOut
    documents: list[LmsWorkDocumentOut]
    files: list[LmsWorkFileOut]


class LmsReflectionSaveIn(LmsWorkStrict):
    expected_version: int = Field(ge=0)
    source_revision: str = Field(max_length=128)
    answers: LmsReflectionAnswers


class LmsReflectionPageOut(Schema):
    source_revision: str
    engine: str
    title: str
    kind: str
    prompt: str
    expected_hours: float
    ksbs: list[LmsWorkKsbOut]
    benefits: list[str]
    evidence_required: bool
    calendar: LmsWorkCalendarOut
    document: LmsWorkDocumentOut
    files: list[LmsWorkFileOut]


class LmsWorkReviewIn(LmsWorkVersionIn):
    decision: Literal["accepted", "returned", "partial"]
    feedback: str = Field(min_length=8, max_length=20000)


class LmsWorkReviewRowOut(Schema):
    id: UUID
    access_id: UUID
    source_id: UUID
    component_id: str
    topic_id: str
    title: str
    learner_name: str
    status: str
    version: int
    submitted_at: datetime | None


class LmsWorkReviewListOut(Schema):
    items: list[LmsWorkReviewRowOut]
    next_cursor: str | None


class LmsWorkSourceContextOut(Schema):
    workflow: str = "monthly"
    kind: str = "assignment"
    source_revision: str
    engine: str
    title: str
    topic_id: str
    topic_name: str
    question: str
    instructions: str
    expected_hours: float


class LmsWorkReviewDetailOut(Schema):
    row: LmsWorkReviewRowOut
    document: LmsWorkDocumentOut
    files: list[LmsWorkFileOut]
    source_context: LmsWorkSourceContextOut


class LmsWorkPresentationOut(Schema):
    filename: str
    content_type: str
    content_base64: str
    presentation_token: str


class LmsWorkUploadIn(LmsWorkStrict):
    filename: str = Field(min_length=1, max_length=255)
    purpose: Literal["answer", "evidence", "presentation"]
    size_bytes: int = Field(gt=0, le=50 * 1024 * 1024)


class LmsWorkUploadOut(Schema):
    file: LmsWorkFileOut


class LmsWorkDownloadOut(Schema):
    url: str
    expires_in: int


class LmsCoachingSlotIn(LmsWorkStrict):
    coach_id: UUID
    starts_at: datetime
    ends_at: datetime
    join_url: str = Field(default="", max_length=2000)


class LmsCoachingSlotOut(Schema):
    id: UUID
    coach_name: str
    starts_at: datetime
    ends_at: datetime


class LmsCoachingBookIn(LmsWorkStrict):
    slot_id: UUID
    month: str = Field(pattern=r"^\d{4}-\d{2}$")


class LmsCoachingBookingOut(Schema):
    id: UUID
    slot_id: UUID
    status: str
    coach_name: str
    starts_at: datetime
    ends_at: datetime
    join_url: str


class LmsCoachingBookingsOut(Schema):
    items: list[LmsCoachingBookingOut]


class LmsCoachingSlotsOut(Schema):
    items: list[LmsCoachingSlotOut]
    next_cursor: str | None = None


class LmsCoachChoiceOut(Schema):
    id: UUID
    name: str


class LmsCoachChoicesOut(Schema):
    items: list[LmsCoachChoiceOut]
