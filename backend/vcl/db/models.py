"""SQLModel tables for identity, access, audit, traceability, and the QA feedback loop."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel

from vcl.domain.clock import utcnow


def _utcnow() -> datetime:
    return utcnow()


class Project(SQLModel, table=True):
    __tablename__ = "projects"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'archived')", name="ck_projects_status"),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    key: str = Field(index=True, unique=True, max_length=32)
    name: str = Field(max_length=200)
    status: str = Field(default="active", max_length=16)
    created_at: datetime = Field(
        default_factory=_utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )


class User(SQLModel, table=True):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('admin', 'pm', 'dev', 'qa')", name="ck_users_role"),
        CheckConstraint("status IN ('active', 'disabled')", name="ck_users_status"),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    name: str = Field(index=True, unique=True, max_length=200)
    role: str = Field(max_length=16)
    status: str = Field(default="active", max_length=16)
    created_at: datetime = Field(
        default_factory=_utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )


class ProjectMember(SQLModel, table=True):
    __tablename__ = "project_members"
    __table_args__ = (UniqueConstraint("project_id", "user_id", name="uq_project_members_pair"),)

    project_id: UUID = Field(foreign_key="projects.id", primary_key=True)
    user_id: UUID = Field(foreign_key="users.id", primary_key=True)


class ApiKey(SQLModel, table=True):
    __tablename__ = "api_keys"
    __table_args__ = (
        CheckConstraint(
            "last_channel IS NULL OR last_channel IN ('web', 'mcp', 'cli')",
            name="ck_api_keys_last_channel",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(foreign_key="users.id", index=True)
    label: str = Field(max_length=100)
    prefix: str = Field(index=True, unique=True, max_length=8)
    secret_hash: str = Field(max_length=64)
    encrypted_key: bytes | None = Field(default=None, repr=False)
    expires_at: datetime | None = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), nullable=True),
    )
    last_used_at: datetime | None = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), nullable=True),
    )
    last_channel: str | None = Field(default=None, max_length=8)
    revoked_at: datetime | None = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), nullable=True),
    )
    created_by: UUID | None = Field(default=None, foreign_key="users.id")
    created_at: datetime = Field(
        default_factory=_utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )


class PersonalKeyFile(SQLModel, table=True):
    __tablename__ = "personal_key_files"

    key_id: UUID = Field(foreign_key="api_keys.id", primary_key=True, ondelete="CASCADE")
    value: str = Field(repr=False, exclude=True)


class WebSession(SQLModel, table=True):
    __tablename__ = "web_sessions"

    id_hash: str = Field(primary_key=True, max_length=64)
    user_id: UUID = Field(foreign_key="users.id", index=True)
    api_key_id: UUID = Field(foreign_key="api_keys.id", index=True)
    expires_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
    revoked_at: datetime | None = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), nullable=True),
    )


class AuditEvent(SQLModel, table=True):
    __tablename__ = "audit_events"
    __table_args__ = (
        CheckConstraint(
            "channel IN ('web', 'mcp', 'cli', 'bootstrap', 'reset')",
            name="ck_audit_events_channel",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    project_id: UUID | None = Field(default=None, foreign_key="projects.id")
    actor_user_id: UUID | None = Field(default=None, foreign_key="users.id")
    api_key_id: UUID | None = Field(default=None, foreign_key="api_keys.id")
    channel: str = Field(max_length=16)
    action: str = Field(max_length=64)
    target_kind: str | None = Field(default=None, max_length=64)
    target_id: str | None = Field(default=None, max_length=64)
    summary: str = Field(max_length=2000)
    created_at: datetime = Field(
        default_factory=_utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )


class CodeCounter(SQLModel, table=True):
    __tablename__ = "code_counters"
    __table_args__ = (
        UniqueConstraint("project_id", "entity_kind", name="uq_code_counters_project_kind"),
        CheckConstraint("next_value >= 1", name="ck_code_counters_next_value"),
    )

    project_id: UUID = Field(foreign_key="projects.id", primary_key=True)
    entity_kind: str = Field(primary_key=True, max_length=32)
    next_value: int = Field(default=1)


class RawRequirement(SQLModel, table=True):
    __tablename__ = "raw_requirements"
    __table_args__ = (
        UniqueConstraint("project_id", "code", name="uq_raw_requirements_project_code"),
        CheckConstraint(
            "status IN ('captured', 'accepted', 'rejected', 'superseded')",
            name="ck_raw_requirements_status",
        ),
        CheckConstraint("version >= 1", name="ck_raw_requirements_version"),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    project_id: UUID = Field(foreign_key="projects.id", index=True)
    code: str = Field(max_length=32, index=True)
    title: str = Field(max_length=300)
    source: str = Field(default="", max_length=200)
    status: str = Field(default="captured", max_length=32)
    version: int = Field(default=1)
    created_by: UUID = Field(foreign_key="users.id")
    created_at: datetime = Field(
        default_factory=_utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )
    updated_at: datetime = Field(
        default_factory=_utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )


class PrdItem(SQLModel, table=True):
    __tablename__ = "prd_items"
    __table_args__ = (
        UniqueConstraint("project_id", "code", name="uq_prd_items_project_code"),
        CheckConstraint(
            "status IN ('draft', 'ready', 'needs_revision', 'superseded')",
            name="ck_prd_items_status",
        ),
        CheckConstraint("version >= 1", name="ck_prd_items_version"),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    project_id: UUID = Field(foreign_key="projects.id", index=True)
    code: str = Field(max_length=32, index=True)
    title: str = Field(max_length=300)
    acceptance_md: str = Field(
        default="",
        sa_column=Column(Text, nullable=False, server_default=""),
    )
    status: str = Field(default="draft", max_length=32)
    version: int = Field(default=1)
    created_by: UUID = Field(foreign_key="users.id")
    created_at: datetime = Field(
        default_factory=_utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )
    updated_at: datetime = Field(
        default_factory=_utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )


class UiSpec(SQLModel, table=True):
    __tablename__ = "ui_specs"
    __table_args__ = (
        UniqueConstraint("project_id", "code", name="uq_ui_specs_project_code"),
        CheckConstraint(
            "status IN ('draft', 'ready', 'needs_revision', 'superseded')",
            name="ck_ui_specs_status",
        ),
        CheckConstraint("version >= 1", name="ck_ui_specs_version"),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    project_id: UUID = Field(foreign_key="projects.id", index=True)
    prd_item_id: UUID = Field(foreign_key="prd_items.id", index=True)
    code: str = Field(max_length=32, index=True)
    title: str = Field(max_length=300)
    status: str = Field(default="draft", max_length=32)
    version: int = Field(default=1)
    created_by: UUID = Field(foreign_key="users.id")
    created_at: datetime = Field(
        default_factory=_utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )
    updated_at: datetime = Field(
        default_factory=_utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )


class UiSpecImage(SQLModel, table=True):
    __tablename__ = "ui_spec_images"
    __table_args__ = (CheckConstraint("sort_order >= 0", name="ck_ui_spec_images_sort_order"),)

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    ui_spec_id: UUID = Field(foreign_key="ui_specs.id", index=True)
    path: str = Field(max_length=500)
    sha256: str = Field(max_length=64)
    caption: str = Field(default="", max_length=300)
    sort_order: int = Field(default=0)
    created_at: datetime = Field(
        default_factory=_utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )


class SystemDesign(SQLModel, table=True):
    __tablename__ = "system_designs"
    __table_args__ = (
        UniqueConstraint("project_id", "code", name="uq_system_designs_project_code"),
        CheckConstraint(
            "kind IN ('architecture', 'module', 'api_contract', 'data_model', 'ui_token_mapping')",
            name="ck_system_designs_kind",
        ),
        CheckConstraint(
            "status IN ('draft', 'approved', 'needs_revision', 'superseded')",
            name="ck_system_designs_status",
        ),
        CheckConstraint("version >= 1", name="ck_system_designs_version"),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    project_id: UUID = Field(foreign_key="projects.id", index=True)
    code: str = Field(max_length=32, index=True)
    title: str = Field(max_length=300)
    kind: str = Field(default="module", max_length=32)
    status: str = Field(default="draft", max_length=32)
    version: int = Field(default=1)
    created_by: UUID = Field(foreign_key="users.id")
    created_at: datetime = Field(
        default_factory=_utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )
    updated_at: datetime = Field(
        default_factory=_utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )


class DevTask(SQLModel, table=True):
    __tablename__ = "dev_tasks"
    __table_args__ = (
        UniqueConstraint("project_id", "code", name="uq_dev_tasks_project_code"),
        CheckConstraint("origin IN ('planned', 'feedback')", name="ck_dev_tasks_origin"),
        CheckConstraint(
            "status IN ('todo', 'in_progress', 'blocked', 'in_review', 'done', 'cancelled')",
            name="ck_dev_tasks_status",
        ),
        CheckConstraint(
            "(origin = 'planned' AND source_feedback_id IS NULL) OR "
            "(origin = 'feedback' AND source_feedback_id IS NOT NULL)",
            name="ck_dev_tasks_origin_feedback",
        ),
        CheckConstraint("version >= 1", name="ck_dev_tasks_version"),
        # One generated fix task per feedback, so routing twice cannot create a second.
        Index("uq_dev_tasks_source_feedback", "source_feedback_id", unique=True),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    project_id: UUID = Field(foreign_key="projects.id", index=True)
    code: str = Field(max_length=32, index=True)
    title: str = Field(max_length=300)
    assignee_id: UUID | None = Field(default=None, foreign_key="users.id", index=True)
    origin: str = Field(default="planned", max_length=16)
    source_feedback_id: UUID | None = Field(default=None, foreign_key="test_feedbacks.id")
    status: str = Field(default="todo", max_length=32)
    version: int = Field(default=1)
    created_by: UUID = Field(foreign_key="users.id")
    created_at: datetime = Field(
        default_factory=_utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )
    updated_at: datetime = Field(
        default_factory=_utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )


class TestCase(SQLModel, table=True):
    __test__ = False
    __tablename__ = "test_cases"
    __table_args__ = (
        UniqueConstraint("project_id", "code", name="uq_test_cases_project_code"),
        CheckConstraint(
            "status IN ('draft', 'ready', 'deprecated')",
            name="ck_test_cases_status",
        ),
        CheckConstraint(
            "last_result IN ('untested', 'passed', 'failed', 'blocked')",
            name="ck_test_cases_last_result",
        ),
        CheckConstraint(
            "last_result <> 'passed' OR last_run_id IS NOT NULL",
            name="ck_test_cases_passed_requires_run",
        ),
        CheckConstraint("version >= 1", name="ck_test_cases_version"),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    project_id: UUID = Field(foreign_key="projects.id", index=True)
    code: str = Field(max_length=32, index=True)
    title: str = Field(max_length=300)
    steps_md: str = Field(default="", sa_column=Column(Text, nullable=False, server_default=""))
    expected_md: str = Field(default="", sa_column=Column(Text, nullable=False, server_default=""))
    last_result: str = Field(default="untested", max_length=16)
    last_run_id: UUID | None = Field(default=None, foreign_key="test_runs.id")
    status: str = Field(default="draft", max_length=32)
    version: int = Field(default=1)
    created_by: UUID = Field(foreign_key="users.id")
    created_at: datetime = Field(
        default_factory=_utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )
    updated_at: datetime = Field(
        default_factory=_utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )


class Build(SQLModel, table=True):
    __tablename__ = "builds"
    __table_args__ = (
        UniqueConstraint("project_id", "build_ref", name="uq_builds_project_build_ref"),
        Index(
            "uq_builds_one_baseline_per_project",
            "project_id",
            unique=True,
            postgresql_where=text("is_baseline IS TRUE"),
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    project_id: UUID = Field(foreign_key="projects.id", index=True)
    build_ref: str = Field(max_length=200)
    env_url: str | None = Field(default=None, max_length=500)
    is_baseline: bool = Field(default=False)
    notes_md: str = Field(default="", sa_column=Column(Text, nullable=False, server_default=""))
    registered_by: UUID = Field(foreign_key="users.id")
    created_at: datetime = Field(
        default_factory=_utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )


class Revision(SQLModel, table=True):
    __tablename__ = "revisions"
    __table_args__ = (
        UniqueConstraint("entity_kind", "entity_id", "version", name="uq_revisions_entity_version"),
        CheckConstraint("version >= 1", name="ck_revisions_version"),
        CheckConstraint(
            "entity_kind IN ("
            "'raw_requirement', 'prd_item', 'ui_spec', "
            "'system_design', 'dev_task', 'test_case')",
            name="ck_revisions_entity_kind",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    entity_kind: str = Field(max_length=32, index=True)
    entity_id: UUID = Field(index=True)
    version: int
    title: str = Field(max_length=300)
    body_md: str = Field(default="", sa_column=Column(Text, nullable=False, server_default=""))
    author_id: UUID = Field(foreign_key="users.id")
    change_note: str = Field(default="", max_length=500)
    created_at: datetime = Field(
        default_factory=_utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )


class TraceLink(SQLModel, table=True):
    __tablename__ = "trace_links"
    __table_args__ = (
        UniqueConstraint(
            "from_kind",
            "from_id",
            "to_kind",
            "to_id",
            "rel",
            name="uq_trace_links_edge",
        ),
        CheckConstraint(
            "rel IN ("
            "'derives', 'specifies', 'constrains', 'designs', "
            "'implements', 'verifies', 'reports', 'addresses')",
            name="ck_trace_links_rel",
        ),
        CheckConstraint(
            "from_kind IN ("
            "'raw_requirement', 'prd_item', 'ui_spec', "
            "'system_design', 'dev_task', 'test_case', 'test_run')",
            name="ck_trace_links_from_kind",
        ),
        CheckConstraint(
            "to_kind IN ("
            "'raw_requirement', 'prd_item', 'ui_spec', "
            "'system_design', 'dev_task', 'test_case', 'test_feedback')",
            name="ck_trace_links_to_kind",
        ),
        CheckConstraint(
            "CASE rel "
            "WHEN 'reports' THEN from_kind IN ('test_run', 'test_case') "
            "AND to_kind = 'test_feedback' "
            "WHEN 'addresses' THEN from_kind = 'dev_task' AND to_kind = 'test_feedback' "
            "ELSE from_kind <> 'test_run' AND to_kind <> 'test_feedback' END",
            name="ck_trace_links_rel_ends",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    project_id: UUID = Field(foreign_key="projects.id", index=True)
    from_kind: str = Field(max_length=32)
    from_id: UUID
    to_kind: str = Field(max_length=32)
    to_id: UUID
    rel: str = Field(max_length=32)
    created_by: UUID = Field(foreign_key="users.id")
    created_at: datetime = Field(
        default_factory=_utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )


class TestRun(SQLModel, table=True):
    __test__ = False
    __tablename__ = "test_runs"
    __table_args__ = (
        UniqueConstraint("project_id", "code", name="uq_test_runs_project_code"),
        UniqueConstraint("project_id", "idempotency_key", name="uq_test_runs_idempotency"),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    project_id: UUID = Field(foreign_key="projects.id", index=True)
    code: str = Field(max_length=32)
    build_id: UUID = Field(foreign_key="builds.id")
    baseline_build_id: UUID | None = Field(default=None, foreign_key="builds.id")
    summary_md: str = Field(default="", sa_column=Column(Text, nullable=False, server_default=""))
    submitted_by: UUID = Field(foreign_key="users.id")
    idempotency_key: str | None = Field(default=None, max_length=200)
    created_at: datetime = Field(
        default_factory=_utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )


class TestRunResult(SQLModel, table=True):
    __test__ = False
    __tablename__ = "test_run_results"
    __table_args__ = (
        UniqueConstraint("test_run_id", "test_case_id", name="uq_test_run_results_case"),
        CheckConstraint(
            "result IN ('passed', 'failed', 'blocked')", name="ck_test_run_results_result"
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    test_run_id: UUID = Field(foreign_key="test_runs.id")
    test_case_id: UUID = Field(foreign_key="test_cases.id", index=True)
    result: str = Field(max_length=16)
    note_md: str = Field(default="", sa_column=Column(Text, nullable=False, server_default=""))


class TestFeedback(SQLModel, table=True):
    __test__ = False
    __tablename__ = "test_feedbacks"
    __table_args__ = (
        UniqueConstraint("project_id", "code", name="uq_test_feedbacks_project_code"),
        UniqueConstraint("project_id", "idempotency_key", name="uq_test_feedbacks_idempotency"),
        # Referenced by test_feedback_targets so target kinds always match the category.
        UniqueConstraint("id", "category", name="uq_test_feedbacks_id_category"),
        CheckConstraint(
            "category IN ('unclassified', 'prd_design', 'code_impl')",
            name="ck_test_feedbacks_category",
        ),
        CheckConstraint(
            "CASE status "
            "WHEN 'submitted' THEN category = 'unclassified' "
            "WHEN 'routed_pm' THEN category = 'prd_design' "
            "WHEN 'routed_dev' THEN category = 'code_impl' "
            "WHEN 'fixed' THEN category <> 'unclassified' "
            "WHEN 'verified' THEN category <> 'unclassified' "
            "WHEN 'reopened' THEN category <> 'unclassified' "
            "WHEN 'duplicate' THEN true "
            "WHEN 'rejected' THEN true "
            "ELSE false END",
            name="ck_test_feedbacks_status",
        ),
        CheckConstraint(
            "(status = 'duplicate') = (duplicate_of_id IS NOT NULL)",
            name="ck_test_feedbacks_duplicate",
        ),
        CheckConstraint("duplicate_of_id <> id", name="ck_test_feedbacks_not_own_duplicate"),
        CheckConstraint(
            "(status = 'rejected') = (reject_reason IS NOT NULL) AND btrim(reject_reason) <> ''",
            name="ck_test_feedbacks_rejected",
        ),
        CheckConstraint(
            "status NOT IN ('verified', 'reopened') OR verify_build_id IS NOT NULL",
            name="ck_test_feedbacks_verify_build",
        ),
        CheckConstraint("baseline IN ('new', 'pre_existing')", name="ck_test_feedbacks_baseline"),
        CheckConstraint("severity IN ('high', 'medium', 'low')", name="ck_test_feedbacks_severity"),
        CheckConstraint(
            "jsonb_array_length(repro_steps) > 0 AND btrim(expected) <> '' AND btrim(actual) <> ''",
            name="ck_test_feedbacks_description",
        ),
        CheckConstraint("version >= 1", name="ck_test_feedbacks_version"),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    project_id: UUID = Field(foreign_key="projects.id", index=True)
    code: str = Field(max_length=32)
    title: str = Field(max_length=300)
    category: str = Field(default="unclassified", max_length=16)
    status: str = Field(default="submitted", max_length=16)
    severity: str = Field(max_length=16)
    baseline: str = Field(default="new", max_length=16)
    build_id: UUID = Field(foreign_key="builds.id")
    baseline_build_id: UUID | None = Field(default=None, foreign_key="builds.id")
    verify_build_id: UUID | None = Field(default=None, foreign_key="builds.id")
    repro_steps: list[str] = Field(sa_column=Column(JSONB, nullable=False))
    expected: str = Field(sa_column=Column(Text, nullable=False))
    actual: str = Field(sa_column=Column(Text, nullable=False))
    duplicate_of_id: UUID | None = Field(default=None, foreign_key="test_feedbacks.id")
    reject_reason: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    test_case_id: UUID | None = Field(default=None, foreign_key="test_cases.id")
    test_run_id: UUID | None = Field(default=None, foreign_key="test_runs.id", index=True)
    submitted_by: UUID = Field(foreign_key="users.id")
    idempotency_key: str | None = Field(default=None, max_length=200)
    version: int = Field(default=1)
    created_at: datetime = Field(
        default_factory=_utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )
    updated_at: datetime = Field(
        default_factory=_utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )


class TestFeedbackTarget(SQLModel, table=True):
    __test__ = False
    __tablename__ = "test_feedback_targets"
    __table_args__ = (
        ForeignKeyConstraint(
            ["feedback_id", "category"],
            ["test_feedbacks.id", "test_feedbacks.category"],
            name="fk_test_feedback_targets_feedback_category",
        ),
        CheckConstraint(
            "(category = 'prd_design' AND target_kind IN ('prd_item', 'ui_spec')) OR "
            "(category = 'code_impl' AND target_kind IN ('system_design', 'dev_task'))",
            name="ck_test_feedback_targets_kind",
        ),
        CheckConstraint("routed_version >= 1", name="ck_test_feedback_targets_version"),
    )

    feedback_id: UUID = Field(primary_key=True)
    target_kind: str = Field(primary_key=True, max_length=32)
    target_id: UUID = Field(primary_key=True)
    category: str = Field(max_length=16)
    # Target version when routed or reopened. The landing gate needs a newer one.
    routed_version: int


class Evidence(SQLModel, table=True):
    __tablename__ = "evidences"
    __table_args__ = (
        UniqueConstraint("project_id", "code", name="uq_evidences_project_code"),
        CheckConstraint(
            "num_nonnulls(test_run_id, test_run_result_id, feedback_id) <= 1",
            name="ck_evidences_single_owner",
        ),
        CheckConstraint(
            "kind IN ('screenshot', 'log', 'recording', 'output')", name="ck_evidences_kind"
        ),
        CheckConstraint("size > 0", name="ck_evidences_size"),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    project_id: UUID = Field(foreign_key="projects.id", index=True)
    code: str = Field(max_length=32)
    test_run_id: UUID | None = Field(default=None, foreign_key="test_runs.id", index=True)
    test_run_result_id: UUID | None = Field(
        default=None, foreign_key="test_run_results.id", index=True
    )
    feedback_id: UUID | None = Field(default=None, foreign_key="test_feedbacks.id", index=True)
    kind: str = Field(max_length=16)
    path: str = Field(max_length=500)
    sha256: str = Field(max_length=64)
    size: int = Field(sa_type=BigInteger)
    uploaded_by: UUID = Field(foreign_key="users.id")
    created_at: datetime = Field(
        default_factory=_utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )


class ImpactFlag(SQLModel, table=True):
    __tablename__ = "impact_flags"
    __table_args__ = (
        UniqueConstraint("project_id", "code", name="uq_impact_flags_project_code"),
        UniqueConstraint(
            "source_kind",
            "source_id",
            "source_version",
            "entity_kind",
            "entity_id",
            name="uq_impact_flags_source_entity",
        ),
        CheckConstraint("source_kind IN ('feedback', 'revision')", name="ck_impact_flags_source"),
        CheckConstraint(
            "entity_kind IN ('prd_item', 'ui_spec', 'system_design', 'dev_task', 'test_case')",
            name="ck_impact_flags_entity_kind",
        ),
        CheckConstraint(
            "resolution IN ('no_code_change', 'linked_tasks')", name="ck_impact_flags_resolution"
        ),
        CheckConstraint(
            "(acked_at IS NULL) = (resolution IS NULL)", name="ck_impact_flags_acked_resolution"
        ),
        CheckConstraint(
            "resolution IS DISTINCT FROM 'no_code_change' "
            "OR (resolution_reason IS NOT NULL AND btrim(resolution_reason) <> '')",
            name="ck_impact_flags_reason",
        ),
        Index("ix_impact_flags_entity", "entity_kind", "entity_id"),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    project_id: UUID = Field(foreign_key="projects.id", index=True)
    code: str = Field(max_length=32)
    source_kind: str = Field(max_length=16)
    # TestFeedback id, or the id of the PRD item or UI spec that was revised.
    source_id: UUID
    source_version: int
    entity_kind: str = Field(max_length=32)
    entity_id: UUID
    reason: str = Field(sa_column=Column(Text, nullable=False))
    resolution: str | None = Field(default=None, max_length=16)
    resolution_reason: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    # Null on an acknowledged flag means the service closed it, not a person.
    acked_by: UUID | None = Field(default=None, foreign_key="users.id")
    acked_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    created_at: datetime = Field(
        default_factory=_utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=text("now()")),
    )


class ImpactFlagTask(SQLModel, table=True):
    __tablename__ = "impact_flag_tasks"

    impact_flag_id: UUID = Field(foreign_key="impact_flags.id", primary_key=True)
    dev_task_id: UUID = Field(foreign_key="dev_tasks.id", primary_key=True)
