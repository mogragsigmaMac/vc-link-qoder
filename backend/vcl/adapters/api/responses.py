"""Response models. They give the web client real types and refuse undeclared fields.

A service that returns a field missing here fails its tests instead of silently losing it.
"""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from vcl.adapters.api.schemas import ProjectOut, RefItem
from vcl.domain.enums import (
    DevTaskOrigin,
    DevTaskStatus,
    EntityKind,
    EvidenceKind,
    FeedbackBaseline,
    FeedbackCategory,
    FeedbackStatus,
    ImpactResolution,
    ImpactSource,
    KeyChannel,
    PrdItemStatus,
    ProjectStatus,
    RawRequirementStatus,
    RefMatch,
    RunResult,
    Severity,
    SystemDesignKind,
    SystemDesignStatus,
    TestCaseResult,
    TestCaseStatus,
    TraceRel,
    UiSpecStatus,
    UserRole,
    UserStatus,
)


def returns(model: Any) -> dict[str, Any]:
    """Route options for a typed response that keeps absent keys absent."""
    return {"response_model": model, "response_model_exclude_unset": True}


class _Out(BaseModel):
    model_config = ConfigDict(extra="forbid")


# Identity and administration


class LogoutOut(_Out):
    status: str


class ProjectListOut(_Out):
    projects: list[ProjectOut]


class ProjectArchiveOut(ProjectOut):
    dry_run: bool
    changed: bool


class MemberAddOut(_Out):
    project: str
    user: str
    user_id: str
    role: UserRole
    created_user: str
    added_membership: str


class MemberRemoveOut(_Out):
    project: str
    user: str
    changed: bool


class MemberOut(_Out):
    user_id: str
    name: str
    role: UserRole
    status: UserStatus
    project: str


class MemberListOut(_Out):
    members: list[MemberOut]


class PersonOut(_Out):
    name: str
    role: UserRole


class PersonListOut(_Out):
    people: list[PersonOut]


class UserProjectOut(_Out):
    key: str
    name: str
    status: ProjectStatus


class UserWithProjectsOut(_Out):
    user_id: str
    name: str
    role: UserRole
    status: UserStatus
    projects: list[UserProjectOut]


class UserListOut(_Out):
    users: list[UserWithProjectsOut]


class UserRoleOut(_Out):
    user: str
    role: UserRole
    changed: bool


class UserDisableOut(_Out):
    user: str
    status: UserStatus
    changed: str


class IssuedKeyOut(_Out):
    user: str
    user_id: str
    role: UserRole
    key_id: str
    key_prefix: str
    label: str
    api_key: str = Field(repr=False)
    recoverable: bool
    personal_file: bool
    expires_at: str | None
    note: str


class KeyOut(_Out):
    key_id: str
    prefix: str
    label: str
    user: str
    role: UserRole
    expires_at: str | None
    revoked_at: str | None
    last_used_at: str | None
    last_channel: KeyChannel | None
    recoverable: bool
    personal_file: bool | None = None


class KeyListOut(_Out):
    keys: list[KeyOut]


class WebCapabilitiesOut(_Out):
    trusted: bool
    recovery_enabled: bool


class RevealedKeyOut(_Out):
    api_key: str = Field(repr=False)


class KeyRevokeOut(_Out):
    prefix: str
    user: str | None
    dry_run: bool
    already_revoked: bool
    sessions_to_revoke: int
    changed: bool
    revoked_at: str | None = None


# Refs


class ResolvedOut(_Out):
    ref: str
    code: str
    title: str
    match: RefMatch
    kind: EntityKind
    ui_spec_code: str | None = None


class ResolveRefOut(_Out):
    resolved: ResolvedOut
    item: RefItem


class SearchItemOut(RefItem):
    project: str


class SearchOut(_Out):
    items: list[SearchItemOut]


# Artifacts


class _ArtifactOut(_Out):
    id: str
    project_id: str
    code: str
    title: str
    version: int
    body_md: str
    created_by: str
    updated_at: str
    resolved: ResolvedOut | None = None


class RawRequirementOut(_ArtifactOut):
    kind: Literal[EntityKind.RAW_REQUIREMENT]
    status: RawRequirementStatus
    source: str


class PrdItemOut(_ArtifactOut):
    kind: Literal[EntityKind.PRD_ITEM]
    status: PrdItemStatus
    acceptance_md: str


class UiSpecOut(_ArtifactOut):
    kind: Literal[EntityKind.UI_SPEC]
    status: UiSpecStatus
    prd_item_id: str
    prd: str


class SystemDesignOut(_ArtifactOut):
    kind: Literal[EntityKind.SYSTEM_DESIGN]
    status: SystemDesignStatus
    design_kind: SystemDesignKind


class DevTaskOut(_ArtifactOut):
    kind: Literal[EntityKind.DEV_TASK]
    status: DevTaskStatus
    assignee_id: str | None
    assignee: str | None
    origin: DevTaskOrigin
    source_feedback_id: str | None


class TestCaseOut(_ArtifactOut):
    __test__ = False

    kind: Literal[EntityKind.TEST_CASE]
    status: TestCaseStatus
    steps_md: str
    expected_md: str
    last_result: TestCaseResult
    last_run_id: str | None
    last_run: str | None


ArtifactOut = Annotated[
    RawRequirementOut | PrdItemOut | UiSpecOut | SystemDesignOut | DevTaskOut | TestCaseOut,
    Field(discriminator="kind"),
]


class UiSpecImageOut(_Out):
    id: str
    path: str
    sha256: str
    caption: str
    sort_order: int


class UiSpecDetailOut(UiSpecOut):
    images: list[UiSpecImageOut]


class UiSpecImageUploadOut(UiSpecImageOut):
    ui_spec: str
    resolved: ResolvedOut


class ChainNodeOut(_Out):
    kind: EntityKind
    code: str
    title: str
    status: str | None
    open_impact_flags: list[str]


class ArtifactRowOut(_Out):
    id: str
    kind: EntityKind
    code: str
    title: str
    status: str
    version: int
    updated_at: str
    upstream: list[ChainNodeOut]
    downstream: list[ChainNodeOut]
    open_impact_flags: list[str]
    source: str | None = None
    prd: str | None = None
    prd_title: str | None = None
    design_kind: SystemDesignKind | None = None
    assignee: str | None = None
    origin: DevTaskOrigin | None = None
    last_result: TestCaseResult | None = None
    last_run: str | None = None


class ArtifactListOut(_Out):
    project: str
    kind: EntityKind
    items: list[ArtifactRowOut]


class RevisionOut(_Out):
    version: int
    title: str
    change_note: str
    created_at: str


class AuthoredRevisionOut(RevisionOut):
    author: str


class RevisionListOut(_Out):
    resolved: ResolvedOut
    revisions: list[AuthoredRevisionOut]


class RevisionDiffOut(_Out):
    resolved: ResolvedOut
    code: str
    from_version: int
    to_version: int
    from_title: str
    to_title: str
    change_note: str
    diff: str


# Trace


class TraceLinkOut(_Out):
    id: str
    project: str
    source: ResolvedOut = Field(alias="from")
    target: ResolvedOut = Field(alias="to")
    rel: TraceRel
    created: bool


class TraceUnlinkOut(_Out):
    project: str
    source: ResolvedOut = Field(alias="from")
    target: ResolvedOut = Field(alias="to")
    rel: TraceRel
    dry_run: bool
    changed: bool


class LineageLinkOut(_Out):
    id: str
    rel: TraceRel
    source: ChainNodeOut = Field(alias="from")
    target: ChainNodeOut = Field(alias="to")


class LineageOut(_Out):
    resolved: ResolvedOut
    current: ChainNodeOut
    upstream: list[ChainNodeOut]
    downstream: list[ChainNodeOut]
    links: list[LineageLinkOut]


class TraceRecordOut(_Out):
    id: str
    kind: Literal[EntityKind.TEST_RUN, EntityKind.TEST_FEEDBACK]
    code: str
    title: str
    status: str | None


TraceNodeOut = Annotated[
    RawRequirementOut
    | PrdItemOut
    | UiSpecOut
    | SystemDesignOut
    | DevTaskOut
    | TestCaseOut
    | TraceRecordOut,
    Field(discriminator="kind"),
]


class TraceEdgeOut(_Out):
    from_kind: EntityKind
    from_id: str
    to_kind: EntityKind
    to_id: str
    rel: TraceRel


class TraceChainOut(_Out):
    resolved: ResolvedOut
    nodes: list[TraceNodeOut]
    edges: list[TraceEdgeOut]


# Builds


class BuildOut(_Out):
    id: str
    project: str
    build_ref: str
    env_url: str | None
    is_baseline: bool
    notes_md: str
    registered_by: str
    registered_by_name: str | None
    created_at: str


class BuildResolvedOut(_Out):
    ref: str
    build_ref: str
    match: RefMatch


class RegisteredBuildOut(BuildOut):
    created: bool
    resolved: BuildResolvedOut


class BuildListOut(_Out):
    project: str
    builds: list[BuildOut]
    baseline: BuildOut | None


# QA loop


class EvidenceOwnerOut(_Out):
    kind: Literal["test_run", "test_run_result", "test_feedback"]
    code: str


class EvidenceOut(_Out):
    id: str
    project: str
    code: str
    kind: EvidenceKind
    filename: str
    sha256: str
    size: int
    owner: EvidenceOwnerOut | None
    uploaded_by: str | None
    created_at: str
    content_path: str


class EvidenceUploadOut(EvidenceOut):
    evidence_id: str


class EvidenceDetailOut(EvidenceOut):
    resolved: ResolvedOut


class EvidenceListOut(_Out):
    project: str
    evidence: list[EvidenceOut]


class RunCountsOut(_Out):
    passed: int
    failed: int
    blocked: int


class TestRunSummaryOut(_Out):
    __test__ = False

    id: str
    kind: Literal[EntityKind.TEST_RUN]
    project: str | None
    code: str
    build_ref: str | None
    baseline_ref: str | None
    summary_md: str
    counts: RunCountsOut
    submitted_by: str | None
    created_at: str


class TestRunListOut(_Out):
    __test__ = False

    project: str
    test_runs: list[TestRunSummaryOut]


class CaseResultOut(_Out):
    test_case: str
    title: str
    result: RunResult
    note_md: str
    evidence: list[EvidenceOut]


class RunFeedbackOut(_Out):
    code: str
    title: str
    status: FeedbackStatus
    category: FeedbackCategory
    severity: Severity


class TestRunOut(TestRunSummaryOut):
    results: list[CaseResultOut]
    evidence: list[EvidenceOut]
    feedback: list[RunFeedbackOut]
    resolved: ResolvedOut
    created: bool | None = None


class FeedbackTargetOut(_Out):
    kind: EntityKind
    code: str
    title: str
    status: str
    version: int
    routed_version: int


class FeedbackSummaryOut(_Out):
    id: str
    kind: Literal[EntityKind.TEST_FEEDBACK]
    project: str | None
    code: str
    title: str
    category: FeedbackCategory
    status: FeedbackStatus
    severity: Severity
    baseline: FeedbackBaseline
    handler_role: UserRole | None
    next_action: Literal["route", "resolve", "verify"] | None
    targets: list[FeedbackTargetOut]
    build_ref: str | None
    version: int
    submitted_by: str | None
    created_at: str
    updated_at: str


class FeedbackListOut(_Out):
    project: str
    feedback: list[FeedbackSummaryOut]


class ImpactSourceOut(_Out):
    kind: ImpactSource
    code: str
    title: str
    from_version: int | None = None
    to_version: int | None = None


class ImpactEntityOut(_Out):
    kind: EntityKind
    code: str
    title: str
    status: str


class ImpactFlagOut(_Out):
    id: str
    project: str | None
    code: str
    source: ImpactSourceOut
    entity: ImpactEntityOut
    owner_role: UserRole
    assignee: str | None
    reason: str
    acknowledged: bool
    resolution: ImpactResolution | None
    resolution_reason: str | None
    tasks: list[str]
    acked_by: str | None
    acked_at: str | None
    closed_automatically: bool
    created_at: str


class ImpactAckOut(ImpactFlagOut):
    changed: bool
    resolved: ResolvedOut


class ImpactListOut(_Out):
    project: str
    impact_flags: list[ImpactFlagOut]


class FeedbackTaskOut(_Out):
    code: str
    title: str
    status: DevTaskStatus
    origin: DevTaskOrigin
    assignee: str | None
    version: int


class FeedbackOut(FeedbackSummaryOut):
    baseline_ref: str | None
    verify_build_ref: str | None
    repro_steps: list[str]
    expected: str
    actual: str
    duplicate_of: str | None
    reject_reason: str | None
    test_run: str | None
    test_case: str | None
    evidence: list[EvidenceOut]
    impact_flags: list[ImpactFlagOut]
    tasks: list[FeedbackTaskOut]
    resolved: ResolvedOut
    created: bool | None = None
    changed: bool | None = None


class CaseLatestResultOut(_Out):
    test_case: str
    test_run: str
    build_ref: str | None
    result: RunResult
    note_md: str
    evidence: list[str]
    created_at: str


class TaskContextOut(_Out):
    resolved: ResolvedOut
    task: DevTaskOut
    raw_requirements: list[RawRequirementOut]
    prd_items: list[PrdItemOut]
    ui_specs: list[UiSpecOut]
    system_designs: list[SystemDesignOut]
    test_cases: list[TestCaseOut]
    open_feedback: list[FeedbackSummaryOut]
    impact_flags: list[ImpactFlagOut]
    latest_test_runs: list[CaseLatestResultOut]
    recent_revisions: list[RevisionOut]
    edges: list[TraceEdgeOut]


class InboxItemsOut(_Out):
    feedback: list[FeedbackSummaryOut]
    impact_flags: list[ImpactFlagOut]
    dev_tasks: list[DevTaskOut]


class InboxByRoleOut(_Out):
    pm: InboxItemsOut
    dev: InboxItemsOut
    qa: InboxItemsOut


class InboxProjectOut(_Out):
    """An admin gets `by_role`; everyone else gets their own three lists."""

    project: str
    by_role: InboxByRoleOut | None = None
    feedback: list[FeedbackSummaryOut] | None = None
    impact_flags: list[ImpactFlagOut] | None = None
    dev_tasks: list[DevTaskOut] | None = None


class InboxOut(_Out):
    user: str
    role: UserRole
    projects: list[InboxProjectOut]
