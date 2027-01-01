"""HTTP request and response models. These feed the OpenAPI contract."""

from pydantic import BaseModel, Field

from vcl.domain.enums import EntityKind, UserRole, VerifyResult
from vcl.domain.errors import ErrorCode
from vcl.domain.feedback import FeedbackDraft
from vcl.domain.test_runs import RunDraft


class HealthResponse(BaseModel):
    status: str
    app: str
    database: str


class UserOut(BaseModel):
    id: str
    name: str
    role: UserRole
    status: str


class ProjectOut(BaseModel):
    id: str
    key: str
    name: str
    status: str = "active"


class PrincipalOut(BaseModel):
    user: UserOut
    role: UserRole
    projects: list[ProjectOut]
    key_id: str
    channel: str


class RefItem(BaseModel):
    kind: EntityKind
    code: str
    title: str
    status: str
    updated_at: str


class UnmetCondition(BaseModel):
    condition: str
    code: str
    reason: str


class ErrorBody(BaseModel):
    code: ErrorCode
    message: str
    hint: str | None = None
    current_version: int | None = None
    ref: str | None = None
    candidates: list[RefItem] | None = None
    unmet: list[UnmetCondition] | None = Field(
        default=None, description="Set with GATE_NOT_SATISFIED: every item still blocking."
    )


class ErrorResponse(BaseModel):
    error: ErrorBody = Field(...)


class LoginRequest(BaseModel):
    api_key: str = Field(repr=False)
    remember_device: bool = Field(default=False, strict=True)


class LoginResponse(BaseModel):
    user: UserOut
    role: UserRole
    expires_at: str


class ProjectCreateRequest(BaseModel):
    key: str
    name: str


class MemberAddRequest(BaseModel):
    project: str
    user: str
    role: str


class MemberRemoveRequest(BaseModel):
    project: str
    user: str


class UserDisableRequest(BaseModel):
    user: str


class UserRoleRequest(BaseModel):
    user: str
    role: str


class KeyIssueRequest(BaseModel):
    user: str
    label: str | None = None
    expires_days: int | None = None


class KeyRevokeRequest(BaseModel):
    prefix: str
    dry_run: bool = False


class ProjectArchiveRequest(BaseModel):
    key: str
    dry_run: bool = False


class ArtifactUpsertRequest(BaseModel):
    project: str
    title: str | None = None
    body_md: str | None = None
    ref: str | None = None
    expected_version: int | None = None
    status: str | None = None
    change_note: str | None = None
    source: str | None = None
    acceptance_md: str | None = None
    prd: str | None = None
    design_kind: str | None = None
    assignee: str | None = None
    addresses: str | None = Field(
        default=None, description="Feedback a dev task fixes. Creates the addresses trace link."
    )
    steps_md: str | None = None
    expected_md: str | None = None
    last_result: str | None = None


class TraceLinkRequest(BaseModel):
    project: str
    from_ref: str = Field(alias="from")
    to_ref: str = Field(alias="to")
    rel: str
    from_kind: str | None = None
    to_kind: str | None = None
    dry_run: bool = False

    model_config = {"populate_by_name": True}


class BuildRegisterRequest(BaseModel):
    project: str
    build_ref: str
    env_url: str | None = None
    notes_md: str = ""
    baseline: bool = False


class ResolveRefRequest(BaseModel):
    project: str
    ref: str
    kind: str | None = None
    intent: str = "read"


class SearchRequest(BaseModel):
    project: str
    query: str = ""
    kind: str | None = None
    status: str | None = None


class McpImageUploadRequest(BaseModel):
    project: str
    ref: str
    content_base64: str
    filename: str = "image.bin"
    caption: str = ""


class TestRunSubmitRequest(RunDraft):
    __test__ = False

    project: str


class FeedbackSubmitRequest(FeedbackDraft):
    project: str


class FeedbackRef(BaseModel):
    project: str
    ref: str


class FeedbackRouteRequest(FeedbackRef):
    category: str
    targets: list[str]


class FeedbackTriageRequest(FeedbackRef):
    duplicate_of: str | None = None
    reason: str | None = None
    category: str | None = None
    targets: list[str] | None = None


class FeedbackVerifyRequest(FeedbackRef):
    result: VerifyResult
    build_ref: str
    evidence_ids: list[str] = Field(default_factory=list)


class ImpactAckRequest(BaseModel):
    project: str
    ref: str
    resolution: str
    reason: str | None = None
    task_refs: list[str] | None = None
