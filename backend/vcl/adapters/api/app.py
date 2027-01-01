"""FastAPI application: /health, /api/v1, and mounted /mcp."""

from __future__ import annotations

import base64
from typing import Any

from fastapi import Depends, FastAPI, File, Form, Header, Query, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from sqlmodel import Session

from vcl.adapters.api.browse import router as browse_router
from vcl.adapters.api.deps import get_principal, get_session, require_same_origin
from vcl.adapters.api.errors import domain_error_handler, request_validation_handler
from vcl.adapters.api.qa import router as qa_router
from vcl.adapters.api.responses import (
    ArtifactOut,
    BuildListOut,
    DevTaskOut,
    InboxOut,
    IssuedKeyOut,
    KeyListOut,
    KeyRevokeOut,
    LogoutOut,
    MemberAddOut,
    MemberListOut,
    MemberRemoveOut,
    PrdItemOut,
    ProjectArchiveOut,
    ProjectListOut,
    RawRequirementOut,
    RegisteredBuildOut,
    ResolveRefOut,
    RevisionDiffOut,
    SearchOut,
    SystemDesignOut,
    TaskContextOut,
    TestCaseOut,
    TraceChainOut,
    TraceLinkOut,
    TraceUnlinkOut,
    UiSpecDetailOut,
    UiSpecImageUploadOut,
    UiSpecOut,
    UserDisableOut,
    UserListOut,
    UserRoleOut,
    returns,
)
from vcl.adapters.api.schemas import (
    ArtifactUpsertRequest,
    BuildRegisterRequest,
    ErrorResponse,
    HealthResponse,
    KeyIssueRequest,
    KeyRevokeRequest,
    LoginRequest,
    LoginResponse,
    McpImageUploadRequest,
    MemberAddRequest,
    MemberRemoveRequest,
    PrincipalOut,
    ProjectArchiveRequest,
    ProjectCreateRequest,
    ProjectOut,
    ResolveRefRequest,
    SearchRequest,
    TraceLinkRequest,
    UserDisableRequest,
    UserRoleRequest,
)
from vcl.adapters.api.web import require_trusted_origin
from vcl.adapters.api.web import router as web_router
from vcl.adapters.mcp.auth import McpAuthMiddleware
from vcl.adapters.mcp.server import mcp
from vcl.domain.enums import EntityKind, RefIntent
from vcl.domain.errors import DomainError
from vcl.services.artifacts import (
    get_artifact,
    upsert_dev_task,
    upsert_prd_item,
    upsert_raw_requirement,
    upsert_system_design,
    upsert_test_case,
    upsert_ui_spec,
)
from vcl.services.auth import authenticate_api_key
from vcl.services.builds import list_builds, register_build
from vcl.services.health import check_health
from vcl.services.images import upload_ui_spec_image
from vcl.services.inbox import my_inbox
from vcl.services.keys import issue_user_key, list_keys, revoke_key
from vcl.services.projects import (
    add_member,
    archive_project,
    create_project,
    disable_user,
    list_members,
    list_projects,
    list_users,
    remove_member,
    set_user_role,
)
from vcl.services.refs import resolve_ref, search_items
from vcl.services.revisions import get_revision_diff
from vcl.services.trace import (
    get_task_context,
    get_trace_chain,
    get_ui_spec,
    link_trace,
    unlink_trace,
)
from vcl.services.web_auth import SESSION_COOKIE, login_with_api_key, logout_session

mcp_app = mcp.http_app(path="/mcp")
mcp_app.add_middleware(McpAuthMiddleware)

app = FastAPI(
    title="VC Link",
    version="0.4.0",
    description=(
        "VC Link API: identity, RBAC, the traceability chain, and the QA loop of "
        "test runs, evidence, feedback, and impact flags."
    ),
    lifespan=mcp_app.lifespan,
    responses={422: {"model": ErrorResponse, "description": "Validation Error"}},
)
app.add_exception_handler(DomainError, domain_error_handler)
app.add_exception_handler(RequestValidationError, request_validation_handler)
app.include_router(browse_router)
app.include_router(qa_router)
app.include_router(web_router)


def _principal(request: Request, session: Session, *, audit_action: str | None = None) -> Any:
    return get_principal(request, session, audit_action=audit_action)


@app.get("/health", response_model=HealthResponse, tags=["health"])
def health(session: Session = Depends(get_session, scope="function")) -> HealthResponse:
    payload = check_health(session)
    return HealthResponse(
        status=str(payload["status"]),
        app=str(payload["app"]),
        database=str(payload["database"]),
    )


@app.get("/api/v1/auth/whoami", response_model=PrincipalOut, tags=["auth"])
def whoami(
    request: Request,
    session: Session = Depends(get_session, scope="function"),
    authorization: str | None = Header(default=None),
) -> PrincipalOut:
    del authorization
    principal = _principal(request, session, audit_action="auth.whoami")
    return PrincipalOut.model_validate(principal.to_dict())


@app.post("/api/v1/auth/login", response_model=LoginResponse, tags=["auth"])
def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    session: Session = Depends(get_session, scope="function"),
) -> LoginResponse:
    if body.remember_device:
        require_trusted_origin(request)
    result = login_with_api_key(session, body.api_key, remember_device=body.remember_device)
    response.headers["Cache-Control"] = "no-store"
    response.set_cookie(
        SESSION_COOKIE,
        result.token,
        httponly=True,
        secure=request.url.scheme == "https",
        expires=result.expires_at if body.remember_device else None,
        samesite="lax",
        path="/",
    )
    data = result.principal.to_dict()
    return LoginResponse(
        user=data["user"],  # type: ignore[arg-type]
        role=result.principal.role,
        expires_at=result.expires_at.isoformat(),
    )


@app.post("/api/v1/auth/logout", tags=["auth"], **returns(LogoutOut))
def logout(
    request: Request,
    response: Response,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, str]:
    require_same_origin(request)
    logout_session(session, request.cookies.get(SESSION_COOKIE))
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"status": "logged_out"}


@app.get("/api/v1/projects", tags=["projects"], **returns(ProjectListOut))
def api_list_projects(
    request: Request,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, Any]:
    principal = _principal(request, session)
    return {"projects": list_projects(session, principal)}


@app.get("/api/v1/inbox", tags=["inbox"], **returns(InboxOut))
def api_inbox(
    request: Request, session: Session = Depends(get_session, scope="function")
) -> dict[str, Any]:
    return my_inbox(session, _principal(request, session))


@app.post("/api/v1/admin/projects", tags=["admin"], **returns(ProjectOut))
def api_create_project(
    body: ProjectCreateRequest,
    request: Request,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, str]:
    return create_project(session, _principal(request, session), key=body.key, name=body.name)


@app.post("/api/v1/admin/projects/archive", tags=["admin"], **returns(ProjectArchiveOut))
def api_archive_project(
    body: ProjectArchiveRequest,
    request: Request,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, object]:
    return archive_project(
        session,
        _principal(request, session),
        key=body.key,
        dry_run=body.dry_run,
    )


@app.post("/api/v1/admin/members", tags=["admin"], **returns(MemberAddOut))
def api_add_member(
    body: MemberAddRequest,
    request: Request,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, str]:
    return add_member(
        session,
        _principal(request, session),
        project_key=body.project,
        user_name=body.user,
        role=body.role,
    )


@app.get("/api/v1/admin/members", tags=["admin"], **returns(MemberListOut))
def api_list_members(
    request: Request,
    project: str,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, Any]:
    return {"members": list_members(session, _principal(request, session), project_key=project)}


@app.post("/api/v1/admin/members/remove", tags=["admin"], **returns(MemberRemoveOut))
def api_remove_member(
    body: MemberRemoveRequest,
    request: Request,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, Any]:
    return remove_member(
        session, _principal(request, session), project_key=body.project, user_name=body.user
    )


@app.get("/api/v1/admin/users", tags=["admin"], **returns(UserListOut))
def api_list_users(
    request: Request, session: Session = Depends(get_session, scope="function")
) -> dict[str, Any]:
    return {"users": list_users(session, _principal(request, session))}


@app.post("/api/v1/admin/users/role", tags=["admin"], **returns(UserRoleOut))
def api_set_user_role(
    body: UserRoleRequest,
    request: Request,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, Any]:
    return set_user_role(session, _principal(request, session), user_name=body.user, role=body.role)


@app.post("/api/v1/admin/users/disable", tags=["admin"], **returns(UserDisableOut))
def api_disable_user(
    body: UserDisableRequest,
    request: Request,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, str]:
    return disable_user(session, _principal(request, session), user_name=body.user)


@app.post("/api/v1/admin/keys", tags=["admin"], **returns(IssuedKeyOut))
def api_issue_key(
    body: KeyIssueRequest,
    request: Request,
    response: Response,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, str | bool | None]:
    response.headers["Cache-Control"] = "no-store"
    return issue_user_key(
        session,
        _principal(request, session),
        user_name=body.user,
        label=body.label,
        expires_days=body.expires_days,
    )


@app.get("/api/v1/admin/keys", tags=["admin"], **returns(KeyListOut))
def api_list_keys(
    request: Request,
    session: Session = Depends(get_session, scope="function"),
    user: str | None = None,
) -> dict[str, Any]:
    return {"keys": list_keys(session, _principal(request, session), user_name=user)}


@app.post("/api/v1/admin/keys/revoke", tags=["admin"], **returns(KeyRevokeOut))
def api_revoke_key(
    body: KeyRevokeRequest,
    request: Request,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, object]:
    return revoke_key(
        session,
        _principal(request, session),
        prefix=body.prefix,
        dry_run=body.dry_run,
    )


def _upsert_route(
    kind: str,
    body: ArtifactUpsertRequest,
    request: Request,
    session: Session,
) -> dict[str, Any]:
    principal = _principal(request, session)
    fields = body.model_dump()
    mapping = {
        "raw_requirement": upsert_raw_requirement,
        "prd_item": upsert_prd_item,
        "ui_spec": upsert_ui_spec,
        "system_design": upsert_system_design,
        "dev_task": upsert_dev_task,
        "test_case": upsert_test_case,
    }
    payload = mapping[kind](session, principal, **fields)
    return dict(payload)


@app.post("/api/v1/requirements", tags=["artifacts"], **returns(RawRequirementOut))
def api_upsert_requirement(
    body: ArtifactUpsertRequest,
    request: Request,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, Any]:
    return _upsert_route("raw_requirement", body, request, session)


@app.post("/api/v1/prd-items", tags=["artifacts"], **returns(PrdItemOut))
def api_upsert_prd(
    body: ArtifactUpsertRequest,
    request: Request,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, Any]:
    return _upsert_route("prd_item", body, request, session)


@app.post("/api/v1/ui-specs", tags=["artifacts"], **returns(UiSpecOut))
def api_upsert_ui_spec(
    body: ArtifactUpsertRequest,
    request: Request,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, Any]:
    return _upsert_route("ui_spec", body, request, session)


@app.post("/api/v1/system-designs", tags=["artifacts"], **returns(SystemDesignOut))
def api_upsert_design(
    body: ArtifactUpsertRequest,
    request: Request,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, Any]:
    return _upsert_route("system_design", body, request, session)


@app.post("/api/v1/tasks", tags=["artifacts"], **returns(DevTaskOut))
def api_upsert_task(
    body: ArtifactUpsertRequest,
    request: Request,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, Any]:
    return _upsert_route("dev_task", body, request, session)


@app.post("/api/v1/test-cases", tags=["artifacts"], **returns(TestCaseOut))
def api_upsert_test_case(
    body: ArtifactUpsertRequest,
    request: Request,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, Any]:
    return _upsert_route("test_case", body, request, session)


@app.get("/api/v1/artifacts", tags=["artifacts"], **returns(ArtifactOut))
def api_get_artifact(
    request: Request,
    project: str,
    ref: str,
    session: Session = Depends(get_session, scope="function"),
    kind: str | None = None,
) -> dict[str, Any]:
    return get_artifact(
        session,
        _principal(request, session),
        project_key=project,
        ref=ref,
        kind=kind,
    )


@app.post("/api/v1/refs/resolve", tags=["refs"], **returns(ResolveRefOut))
def api_resolve_ref(
    body: ResolveRefRequest,
    request: Request,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, Any]:
    intent = RefIntent.WRITE if body.intent == "write" else RefIntent.READ
    resolved = resolve_ref(
        session,
        _principal(request, session),
        project_key=body.project,
        ref=body.ref,
        kind=body.kind,
        intent=intent,
    )
    return {"resolved": resolved.metadata(), "item": resolved.candidate.as_public()}


@app.post("/api/v1/search", tags=["refs"], **returns(SearchOut))
def api_search(
    body: SearchRequest,
    request: Request,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, Any]:
    return {
        "items": search_items(
            session,
            _principal(request, session),
            project_key=body.project,
            query=body.query,
            kind=body.kind,
            status=body.status,
        )
    }


@app.get("/api/v1/revisions/diff", tags=["revisions"], **returns(RevisionDiffOut))
def api_revision_diff(
    request: Request,
    project: str,
    ref: str,
    from_version: int = Query(..., alias="from_version"),
    to_version: int = Query(..., alias="to_version"),
    session: Session = Depends(get_session, scope="function"),
    kind: str | None = None,
) -> dict[str, Any]:
    return get_revision_diff(
        session,
        _principal(request, session),
        project_key=project,
        ref=ref,
        from_version=from_version,
        to_version=to_version,
        kind=kind,
    )


@app.post("/api/v1/trace/link", tags=["trace"], **returns(TraceLinkOut))
def api_link_trace(
    body: TraceLinkRequest,
    request: Request,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, Any]:
    return link_trace(
        session,
        _principal(request, session),
        project_key=body.project,
        from_ref=body.from_ref,
        to_ref=body.to_ref,
        rel=body.rel,
        from_kind=body.from_kind,
        to_kind=body.to_kind,
    )


@app.post("/api/v1/trace/unlink", tags=["trace"], **returns(TraceUnlinkOut))
def api_unlink_trace(
    body: TraceLinkRequest,
    request: Request,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, Any]:
    return unlink_trace(
        session,
        _principal(request, session),
        project_key=body.project,
        from_ref=body.from_ref,
        to_ref=body.to_ref,
        rel=body.rel,
        dry_run=body.dry_run,
        from_kind=body.from_kind,
        to_kind=body.to_kind,
    )


@app.get("/api/v1/trace/chain", tags=["trace"], **returns(TraceChainOut))
def api_trace_chain(
    request: Request,
    project: str,
    ref: str,
    session: Session = Depends(get_session, scope="function"),
    kind: str | None = None,
) -> dict[str, Any]:
    return get_trace_chain(
        session,
        _principal(request, session),
        project_key=project,
        ref=ref,
        kind=kind,
    )


@app.get("/api/v1/ui-specs", tags=["artifacts"], **returns(UiSpecDetailOut))
def api_get_ui_spec(
    request: Request,
    project: str,
    ref: str,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, Any]:
    return get_ui_spec(session, _principal(request, session), project_key=project, ref=ref)


@app.post("/api/v1/ui-specs/images", tags=["artifacts"], **returns(UiSpecImageUploadOut))
async def api_upload_ui_spec_image(
    request: Request,
    session: Session = Depends(get_session, scope="function"),
    project: str = Form(...),
    ref: str = Form(...),
    caption: str = Form(""),
    file: UploadFile = File(...),
) -> dict[str, Any]:
    content = await file.read()
    return upload_ui_spec_image(
        session,
        _principal(request, session),
        project_key=project,
        ref=ref,
        filename=file.filename or "image.bin",
        content=content,
        caption=caption,
        mcp_limit=False,
    )


@app.post("/api/v1/ui-specs/images/mcp", tags=["artifacts"], **returns(UiSpecImageUploadOut))
def api_upload_ui_spec_image_mcp(
    body: McpImageUploadRequest,
    request: Request,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, Any]:
    content = base64.b64decode(body.content_base64)
    return upload_ui_spec_image(
        session,
        _principal(request, session),
        project_key=body.project,
        ref=body.ref,
        filename=body.filename,
        content=content,
        caption=body.caption,
        mcp_limit=True,
    )


@app.get("/api/v1/tasks/context", tags=["artifacts"], **returns(TaskContextOut))
def api_task_context(
    request: Request,
    project: str,
    ref: str,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, Any]:
    return get_task_context(
        session,
        _principal(request, session),
        project_key=project,
        ref=ref,
    )


@app.post("/api/v1/builds", tags=["builds"], **returns(RegisteredBuildOut))
def api_register_build(
    body: BuildRegisterRequest,
    request: Request,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, Any]:
    return register_build(
        session,
        _principal(request, session),
        project_key=body.project,
        build_ref=body.build_ref,
        env_url=body.env_url,
        notes_md=body.notes_md,
        baseline=body.baseline,
    )


@app.get("/api/v1/builds", tags=["builds"], **returns(BuildListOut))
def api_list_builds(
    request: Request,
    project: str,
    session: Session = Depends(get_session, scope="function"),
) -> dict[str, Any]:
    return list_builds(session, _principal(request, session), project_key=project)


# Keep authenticate_api_key imported for tests that patch the API module if needed.
_ = (authenticate_api_key, EntityKind)

app.mount("/", mcp_app)
