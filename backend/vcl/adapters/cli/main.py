"""Typer entry for the vcl HTTP CLI."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Annotated, Any

import typer
from typer.exceptions import TyperException

from vcl.adapters.cli.client import CliError, read_text_file
from vcl.adapters.cli.common import (
    JsonFlag,
    call,
    command_group,
    fail,
    fail_usage,
    require,
)
from vcl.adapters.cli.qa import (
    evidence_app,
    feedback_app,
    feedback_line,
    impact_app,
    impact_line,
    test_run_app,
)

app = typer.Typer(
    name="vcl",
    help=(
        "VC Link CLI. Talks to /api/v1 over HTTP and never opens the database.\n\n"
        "Examples:\n\n"
        "\b\n"
        "  vcl --help\n"
        "  vcl auth whoami\n"
        "  VCL_API_KEY=vcl_xxxxxxxx_... vcl auth whoami --json"
    ),
    no_args_is_help=True,
    add_completion=False,
    rich_markup_mode=None,
    context_settings={"help_option_names": ["-h", "--help"]},
)


auth_app = command_group("Authentication commands.", ["vcl auth whoami", "vcl auth whoami --json"])
project_app = command_group("Project listing.", ["vcl project list --json"])
admin_app = command_group(
    "Admin project, member, and key commands.",
    [
        'vcl admin project create --key VCL --name "VC Link" --json',
        'vcl admin member add --project VCL --user "Li Na" --role pm --json',
    ],
)
admin_project_app = command_group(
    "Admin project commands.",
    ['vcl admin project create --key VCL --name "VC Link" --json'],
)
admin_member_app = command_group(
    "Admin member commands.",
    ['vcl admin member add --project VCL --user "Li Na" --role pm --json'],
)
admin_key_app = command_group(
    "Admin key commands.",
    [
        'vcl admin key issue --user "Li Na" --label codex-mac --json',
        "vcl admin key revoke --prefix a1b2c3d4 --json",
    ],
)
admin_user_app = command_group(
    "Admin user commands.", ['vcl admin user disable --user "Li Na" --json']
)
ref_app = command_group("Resolve artifact refs.", ['vcl ref resolve "login" --project VCL --json'])
requirement_app = command_group(
    "Raw requirement commands.",
    ['vcl requirement upsert --project VCL --title "Login" --json'],
)
prd_app = command_group(
    "PRD item commands.", ['vcl prd upsert --project VCL --title "Login page" --json']
)
ui_spec_app = command_group(
    "UI spec commands.",
    ['vcl ui-spec upsert --project VCL --prd PRD-001 --title "Login UI" --json'],
)
ui_spec_image_app = command_group(
    "UI spec image commands.",
    ["vcl ui-spec image upload UIS-001 --project VCL --file mockup.png --json"],
)
design_app = command_group(
    "System design commands.",
    ['vcl design upsert --project VCL --title "Auth module" --json'],
)
task_app = command_group(
    "Development task commands.",
    ['vcl task upsert --project VCL --title "Build login" --assignee Dev --json'],
)
test_case_app = command_group(
    "Test case commands.",
    ['vcl test-case upsert --project VCL --title "Login works" --json'],
)
trace_app = command_group(
    "Trace link commands.",
    ["vcl trace link --project VCL --from PRD-001 --to DES-001 --rel specifies --json"],
)
revision_app = command_group(
    "Revision commands.",
    ["vcl revision diff PRD-001 --project VCL --from-version 1 --to-version 2 --json"],
)
build_app = command_group(
    "Build commands.",
    ["vcl build register --project VCL --build-ref git:abc123 --json"],
)

app.add_typer(auth_app, name="auth")
app.add_typer(project_app, name="project")
app.add_typer(admin_app, name="admin")
admin_app.add_typer(admin_project_app, name="project")
admin_app.add_typer(admin_member_app, name="member")
admin_app.add_typer(admin_key_app, name="key")
admin_app.add_typer(admin_user_app, name="user")
app.add_typer(ref_app, name="ref")
app.add_typer(requirement_app, name="requirement")
app.add_typer(prd_app, name="prd")
app.add_typer(ui_spec_app, name="ui-spec")
ui_spec_app.add_typer(ui_spec_image_app, name="image")
app.add_typer(design_app, name="design")
app.add_typer(task_app, name="task")
app.add_typer(test_case_app, name="test-case")
app.add_typer(trace_app, name="trace")
app.add_typer(revision_app, name="revision")
app.add_typer(build_app, name="build")
app.add_typer(evidence_app, name="evidence")
app.add_typer(test_run_app, name="test-run")
app.add_typer(feedback_app, name="feedback")
app.add_typer(impact_app, name="impact")


def _print_artifact(payload: dict[str, Any], *, json_output: bool) -> None:
    if json_output:
        return
    typer.echo(f"code: {payload.get('code')}")
    typer.echo(f"title: {payload.get('title')}")
    typer.echo(f"status: {payload.get('status')}")
    typer.echo(f"version: {payload.get('version')}")
    resolved = payload.get("resolved") or {}
    if resolved:
        typer.echo(f"match: {resolved.get('match')}")


def _body_from_flags(body: str | None, body_file: str | None) -> str | None:
    if body_file:
        return read_text_file(body_file)
    return body


@app.callback()
def _root() -> None:
    """VC Link command-line client.

    Examples:

    \b
      vcl --help
      vcl auth whoami
      VCL_API_KEY=vcl_xxxxxxxx_... vcl auth whoami --json
    """


@auth_app.callback()
def _auth() -> None:
    """Inspect the current API key.

    Examples:

    \b
      vcl auth --help
      vcl auth whoami
      vcl auth whoami --json
    """


@auth_app.command("whoami")
def whoami(json_output: JsonFlag = False) -> None:
    """Return the Principal for VCL_API_KEY or ~/.config/vcl/credentials.

    Examples:

    \b
      vcl auth whoami
      vcl auth whoami --json
      VCL_API_KEY=vcl_xxxxxxxx_... vcl auth whoami --json
    """
    payload = call("GET", "/api/v1/auth/whoami", json_output=json_output)
    if json_output:
        return
    user = payload.get("user", {})
    typer.echo(f"user: {user.get('name')} ({payload.get('role')})")
    typer.echo(f"user_id: {user.get('id')}")
    typer.echo(f"role: {payload.get('role')}")
    typer.echo(f"key_id: {payload.get('key_id')}")
    typer.echo(f"channel: {payload.get('channel')}")
    projects = payload.get("projects") or []
    typer.echo(f"projects: {len(projects)}")
    for project in projects:
        typer.echo(f"  - {project.get('key')}: {project.get('name')}")


@project_app.command("list")
def project_list(json_output: JsonFlag = False) -> None:
    """List accessible projects.

    Examples:

    \b
      vcl project list
      vcl project list --json
    """
    payload = call("GET", "/api/v1/projects", json_output=json_output)
    if json_output:
        return
    for project in payload.get("projects") or []:
        typer.echo(f"{project.get('key')}: {project.get('name')} ({project.get('status')})")


@app.command("inbox")
def inbox(json_output: JsonFlag = False) -> None:
    """Show what you must act on next: feedback, impact flags, and dev tasks.

    Examples:

    \b
      vcl inbox
      vcl inbox --json
    """
    payload = call("GET", "/api/v1/inbox", json_output=json_output)
    if json_output:
        return
    if not payload["projects"]:
        typer.echo("Nothing to do.")
    for group in payload["projects"]:
        typer.echo(f"{group['project']}:")
        for role, items in (group.get("by_role") or {payload["role"]: group}).items():
            for feedback in items["feedback"]:
                typer.echo(f"  [{role}] {feedback_line(feedback)}")
            for flag in items["impact_flags"]:
                typer.echo(f"  [{role}] {impact_line(flag)}")
            for task in items["dev_tasks"]:
                typer.echo(f"  [{role}] {task['code']}: {task['title']} ({task['status']})")


@app.command("search")
def search(
    query: Annotated[str, typer.Argument(help="Title substring.")],
    project: Annotated[str | None, typer.Option("--project")] = None,
    kind: Annotated[str | None, typer.Option("--kind")] = None,
    json_output: JsonFlag = False,
) -> None:
    """Search items by title substring.

    Examples:

    \b
      vcl search "login" --project VCL --json
    """
    project_key = require(
        project,
        "--project",
        'vcl search "login" --project VCL',
        json_output=json_output,
    )
    payload = call(
        "POST",
        "/api/v1/search",
        json_output=json_output,
        json_body={"project": project_key, "query": query, "kind": kind},
    )
    if json_output:
        return
    for item in payload.get("items") or []:
        typer.echo(f"{item.get('code')}: {item.get('title')}")


@admin_project_app.command("create")
def admin_project_create(
    key: Annotated[str | None, typer.Option("--key")] = None,
    name: Annotated[str | None, typer.Option("--name")] = None,
    json_output: JsonFlag = False,
) -> None:
    """Create a project.

    Examples:

    \b
      vcl admin project create --key VCL --name "VC Link" --json
    """
    project_key = require(
        key, "--key", 'vcl admin project create --key VCL --name "VC Link"', json_output=json_output
    )
    project_name = require(
        name,
        "--name",
        'vcl admin project create --key VCL --name "VC Link"',
        json_output=json_output,
    )
    payload = call(
        "POST",
        "/api/v1/admin/projects",
        json_output=json_output,
        json_body={"key": project_key, "name": project_name},
    )
    if not json_output:
        typer.echo(f"created: {payload.get('key')}")


@admin_project_app.command("list")
def admin_project_list(json_output: JsonFlag = False) -> None:
    """List projects visible to the admin.

    Examples:

    \b
      vcl admin project list --json
    """
    project_list(json_output=json_output)


@admin_project_app.command("archive")
def admin_project_archive(
    key: Annotated[str | None, typer.Option("--key")] = None,
    dry_run: Annotated[bool, typer.Option("--dry-run")] = False,
    json_output: JsonFlag = False,
) -> None:
    """Archive a project.

    Examples:

    \b
      vcl admin project archive --key VCL --dry-run --json
      vcl admin project archive --key VCL --json
    """
    project_key = require(
        key,
        "--key",
        "vcl admin project archive --key VCL",
        json_output=json_output,
    )
    call(
        "POST",
        "/api/v1/admin/projects/archive",
        json_output=json_output,
        json_body={"key": project_key, "dry_run": dry_run},
    )


@admin_member_app.command("add")
def admin_member_add(
    project: Annotated[str | None, typer.Option("--project")] = None,
    user: Annotated[str | None, typer.Option("--user")] = None,
    role: Annotated[str | None, typer.Option("--role")] = None,
    json_output: JsonFlag = False,
) -> None:
    """Add a project member, creating the user when needed.

    Examples:

    \b
      vcl admin member add --project VCL --user "Li Na" --role pm --json
    """
    example = 'vcl admin member add --project VCL --user "Li Na" --role pm'
    payload = call(
        "POST",
        "/api/v1/admin/members",
        json_output=json_output,
        json_body={
            "project": require(project, "--project", example, json_output=json_output),
            "user": require(user, "--user", example, json_output=json_output),
            "role": require(role, "--role", example, json_output=json_output),
        },
    )
    if not json_output:
        typer.echo(f"member: {payload.get('user')} ({payload.get('role')})")


@admin_member_app.command("list")
def admin_member_list(
    project: Annotated[str | None, typer.Option("--project")] = None,
    json_output: JsonFlag = False,
) -> None:
    """List members of a project.

    Examples:

    \b
      vcl admin member list --project VCL --json
    """
    project_key = require(
        project, "--project", "vcl admin member list --project VCL", json_output=json_output
    )
    call("GET", "/api/v1/admin/members", json_output=json_output, params={"project": project_key})


@admin_user_app.command("disable")
def admin_user_disable(
    user: Annotated[str | None, typer.Option("--user")] = None,
    json_output: JsonFlag = False,
) -> None:
    """Disable a user. Refuses to disable the last active admin.

    Examples:

    \b
      vcl admin user disable --user "Li Na" --json
    """
    user_name = require(
        user,
        "--user",
        'vcl admin user disable --user "Li Na"',
        json_output=json_output,
    )
    call(
        "POST",
        "/api/v1/admin/users/disable",
        json_output=json_output,
        json_body={"user": user_name},
    )


@admin_key_app.command("issue")
def admin_key_issue(
    user: Annotated[str | None, typer.Option("--user")] = None,
    label: Annotated[str | None, typer.Option("--label")] = None,
    expires_days: Annotated[int | None, typer.Option("--expires-days")] = None,
    json_output: JsonFlag = False,
) -> None:
    """Issue an API key. The plaintext is printed once.

    Examples:

    \b
      vcl admin key issue --user "Li Na" --label codex-mac --json
    """
    user_name = require(
        user, "--user", 'vcl admin key issue --user "Li Na"', json_output=json_output
    )
    payload = call(
        "POST",
        "/api/v1/admin/keys",
        json_output=json_output,
        json_body={"user": user_name, "label": label, "expires_days": expires_days},
    )
    if not json_output:
        typer.echo(f"key_prefix: {payload.get('key_prefix')}")
        typer.echo(f"api_key: {payload.get('api_key')}")
        typer.echo(f"note: {payload['note']}")


@admin_key_app.command("list")
def admin_key_list(
    user: Annotated[str | None, typer.Option("--user")] = None,
    json_output: JsonFlag = False,
) -> None:
    """List API keys without plaintext secrets.

    Examples:

    \b
      vcl admin key list --json
    """
    params = {"user": user} if user else None
    call("GET", "/api/v1/admin/keys", json_output=json_output, params=params)


@admin_key_app.command("revoke")
def admin_key_revoke(
    prefix: Annotated[str | None, typer.Option("--prefix")] = None,
    dry_run: Annotated[bool, typer.Option("--dry-run")] = False,
    json_output: JsonFlag = False,
) -> None:
    """Revoke an API key and its web sessions.

    Examples:

    \b
      vcl admin key revoke --prefix a1b2c3d4 --dry-run --json
      vcl admin key revoke --prefix a1b2c3d4 --json
    """
    key_prefix = require(
        prefix, "--prefix", "vcl admin key revoke --prefix a1b2c3d4", json_output=json_output
    )
    call(
        "POST",
        "/api/v1/admin/keys/revoke",
        json_output=json_output,
        json_body={"prefix": key_prefix, "dry_run": dry_run},
    )


@ref_app.command("resolve")
def ref_resolve(
    ref: Annotated[str, typer.Argument()],
    project: Annotated[str | None, typer.Option("--project")] = None,
    kind: Annotated[str | None, typer.Option("--kind")] = None,
    write: Annotated[bool, typer.Option("--write")] = False,
    json_output: JsonFlag = False,
) -> None:
    """Resolve a code or title.

    Examples:

    \b
      vcl ref resolve "login" --project VCL --kind prd --json
    """
    project_key = require(
        project, "--project", "vcl ref resolve PRD-001 --project VCL", json_output=json_output
    )
    payload = call(
        "POST",
        "/api/v1/refs/resolve",
        json_output=json_output,
        json_body={
            "project": project_key,
            "ref": ref,
            "kind": kind,
            "intent": "write" if write else "read",
        },
    )
    if not json_output:
        resolved = payload.get("resolved") or {}
        typer.echo(f"{resolved.get('code')}: {resolved.get('title')} ({resolved.get('match')})")


def _upsert_command(
    path: str,
    *,
    project: str | None,
    title: str | None,
    ref: str | None,
    expected_version: int | None,
    body: str | None,
    body_file: str | None,
    json_output: bool,
    extra: dict[str, Any],
    example: str,
) -> None:
    project_key = require(project, "--project", example, json_output=json_output)
    payload_body: dict[str, Any] = {"project": project_key, **extra}
    if title:
        payload_body["title"] = title
    if ref:
        payload_body["ref"] = ref
    if expected_version is not None:
        payload_body["expected_version"] = expected_version
    text = _body_from_flags(body, body_file)
    if text is not None:
        payload_body["body_md"] = text
    if not ref and not title:
        fail(
            CliError(
                "--title is required when creating.",
                exit_code=2,
                hint=f"Example: {example}",
                code="VALIDATION_ERROR",
            ),
            json_output=json_output,
        )
    payload = call("POST", path, json_output=json_output, json_body=payload_body)
    _print_artifact(payload, json_output=json_output)


@requirement_app.command("upsert")
def requirement_upsert(
    project: Annotated[str | None, typer.Option("--project")] = None,
    title: Annotated[str | None, typer.Option("--title")] = None,
    ref: Annotated[str | None, typer.Option("--ref")] = None,
    expected_version: Annotated[int | None, typer.Option("--expected-version")] = None,
    source: Annotated[str | None, typer.Option("--source")] = None,
    status: Annotated[str | None, typer.Option("--status")] = None,
    body: Annotated[str | None, typer.Option("--body")] = None,
    body_file: Annotated[str | None, typer.Option("--body-file")] = None,
    json_output: JsonFlag = False,
) -> None:
    """Create or update a raw requirement.

    Examples:

    \b
      vcl requirement upsert --project VCL --title "Login" --body-file req.md --json
    """
    _upsert_command(
        "/api/v1/requirements",
        project=project,
        title=title,
        ref=ref,
        expected_version=expected_version,
        body=body,
        body_file=body_file,
        json_output=json_output,
        extra={"source": source, "status": status},
        example='vcl requirement upsert --project VCL --title "Login"',
    )


@prd_app.command("upsert")
def prd_upsert(
    project: Annotated[str | None, typer.Option("--project")] = None,
    title: Annotated[str | None, typer.Option("--title")] = None,
    ref: Annotated[str | None, typer.Option("--ref")] = None,
    expected_version: Annotated[int | None, typer.Option("--expected-version")] = None,
    acceptance_md: Annotated[str | None, typer.Option("--acceptance-md")] = None,
    status: Annotated[str | None, typer.Option("--status")] = None,
    body: Annotated[str | None, typer.Option("--body")] = None,
    body_file: Annotated[str | None, typer.Option("--body-file")] = None,
    json_output: JsonFlag = False,
) -> None:
    """Create or update a PRD item.

    Examples:

    \b
      vcl prd upsert --project VCL --title "Login page" --json
      vcl prd upsert --project VCL --ref PRD-001 --expected-version 1 --status ready --json
    """
    _upsert_command(
        "/api/v1/prd-items",
        project=project,
        title=title,
        ref=ref,
        expected_version=expected_version,
        body=body,
        body_file=body_file,
        json_output=json_output,
        extra={"acceptance_md": acceptance_md, "status": status},
        example='vcl prd upsert --project VCL --title "Login page"',
    )


@ui_spec_app.command("upsert")
def ui_spec_upsert(
    project: Annotated[str | None, typer.Option("--project")] = None,
    title: Annotated[str | None, typer.Option("--title")] = None,
    prd: Annotated[str | None, typer.Option("--prd")] = None,
    ref: Annotated[str | None, typer.Option("--ref")] = None,
    expected_version: Annotated[int | None, typer.Option("--expected-version")] = None,
    status: Annotated[str | None, typer.Option("--status")] = None,
    body: Annotated[str | None, typer.Option("--body")] = None,
    body_file: Annotated[str | None, typer.Option("--body-file")] = None,
    json_output: JsonFlag = False,
) -> None:
    """Create or update a UI spec.

    Examples:

    \b
      vcl ui-spec upsert --project VCL --prd PRD-001 --title "Login UI" --json
    """
    _upsert_command(
        "/api/v1/ui-specs",
        project=project,
        title=title,
        ref=ref,
        expected_version=expected_version,
        body=body,
        body_file=body_file,
        json_output=json_output,
        extra={"prd": prd, "status": status},
        example='vcl ui-spec upsert --project VCL --prd PRD-001 --title "Login UI"',
    )


@ui_spec_app.command("get")
def ui_spec_get(
    ref: Annotated[str | None, typer.Argument(help="UI spec or parent PRD ref.")] = None,
    project: Annotated[str | None, typer.Option("--project")] = None,
    ref_option: Annotated[
        str | None, typer.Option("--ref", help="Same as the positional ref.")
    ] = None,
    json_output: JsonFlag = False,
) -> None:
    """Get a UI spec by UI spec ref or parent PRD ref.

    Examples:

    \b
      vcl ui-spec get UIS-001 --project VCL --json
      vcl ui-spec get --project VCL --ref UIS-001 --json
    """
    example = "vcl ui-spec get UIS-001 --project VCL"
    if ref is not None and ref_option is not None and ref != ref_option:
        fail_usage(
            f'pass one ref, not both "{ref}" and "{ref_option}".', example, json_output=json_output
        )
    payload = call(
        "GET",
        "/api/v1/ui-specs",
        json_output=json_output,
        params={
            "project": require(project, "--project", example, json_output=json_output),
            "ref": require(ref or ref_option, "a UI spec ref", example, json_output=json_output),
        },
    )
    _print_artifact(payload, json_output=json_output)


@ui_spec_image_app.command("upload")
def ui_spec_image_upload(
    ref: Annotated[str, typer.Argument()],
    project: Annotated[str | None, typer.Option("--project")] = None,
    file: Annotated[str | None, typer.Option("--file")] = None,
    caption: Annotated[str, typer.Option("--caption")] = "",
    json_output: JsonFlag = False,
) -> None:
    """Upload a UI spec image with multipart HTTP.

    Examples:

    \b
      vcl ui-spec image upload UIS-001 --project VCL --file mockup.png --json
    """
    example = "vcl ui-spec image upload UIS-001 --project VCL --file mockup.png"
    project_key = require(project, "--project", example, json_output=json_output)
    file_path = require(file, "--file", example, json_output=json_output)
    path = Path(file_path)
    if not path.is_file():
        fail(
            CliError(
                f"file not found: {file_path}",
                exit_code=2,
                hint=f"Example: {example}",
                code="VALIDATION_ERROR",
            ),
            json_output=json_output,
        )
    payload = call(
        "POST",
        "/api/v1/ui-specs/images",
        json_output=json_output,
        data={"project": project_key, "ref": ref, "caption": caption},
        files={"file": (path.name, path.read_bytes())},
    )
    if not json_output:
        typer.echo(f"image: {payload.get('id')} {payload.get('sha256')}")


@design_app.command("upsert")
def design_upsert(
    project: Annotated[str | None, typer.Option("--project")] = None,
    title: Annotated[str | None, typer.Option("--title")] = None,
    ref: Annotated[str | None, typer.Option("--ref")] = None,
    expected_version: Annotated[int | None, typer.Option("--expected-version")] = None,
    kind: Annotated[str | None, typer.Option("--kind")] = None,
    status: Annotated[str | None, typer.Option("--status")] = None,
    body: Annotated[str | None, typer.Option("--body")] = None,
    body_file: Annotated[str | None, typer.Option("--body-file")] = None,
    json_output: JsonFlag = False,
) -> None:
    """Create or update a system design.

    Examples:

    \b
      vcl design upsert --project VCL --title "Auth module" --kind module --json
    """
    _upsert_command(
        "/api/v1/system-designs",
        project=project,
        title=title,
        ref=ref,
        expected_version=expected_version,
        body=body,
        body_file=body_file,
        json_output=json_output,
        extra={"design_kind": kind, "status": status},
        example='vcl design upsert --project VCL --title "Auth module"',
    )


@task_app.command("upsert")
def task_upsert(
    project: Annotated[str | None, typer.Option("--project")] = None,
    title: Annotated[str | None, typer.Option("--title")] = None,
    ref: Annotated[str | None, typer.Option("--ref")] = None,
    expected_version: Annotated[int | None, typer.Option("--expected-version")] = None,
    assignee: Annotated[str | None, typer.Option("--assignee")] = None,
    status: Annotated[str | None, typer.Option("--status")] = None,
    addresses: Annotated[
        str | None, typer.Option("--addresses", help="Feedback this task fixes.")
    ] = None,
    body: Annotated[str | None, typer.Option("--body")] = None,
    body_file: Annotated[str | None, typer.Option("--body-file")] = None,
    json_output: JsonFlag = False,
) -> None:
    """Create or update a development task.

    Examples:

    \b
      vcl task upsert --project VCL --title "Build login" --assignee Dev --json
      vcl task upsert --project VCL --title "Add revoke check" --addresses FB-014 --json
    """
    _upsert_command(
        "/api/v1/tasks",
        project=project,
        title=title,
        ref=ref,
        expected_version=expected_version,
        body=body,
        body_file=body_file,
        json_output=json_output,
        extra={"assignee": assignee, "status": status, "addresses": addresses},
        example='vcl task upsert --project VCL --title "Build login"',
    )


@task_app.command("context")
def task_context(
    ref: Annotated[str, typer.Argument()],
    project: Annotated[str | None, typer.Option("--project")] = None,
    json_output: JsonFlag = False,
) -> None:
    """Return a task and its upstream/downstream context.

    Examples:

    \b
      vcl task context TASK-001 --project VCL --json
      vcl task context "Build login" --project VCL --json
    """
    project_key = require(
        project, "--project", "vcl task context TASK-001 --project VCL", json_output=json_output
    )
    payload = call(
        "GET",
        "/api/v1/tasks/context",
        json_output=json_output,
        params={"project": project_key, "ref": ref},
    )
    if not json_output:
        resolved = payload.get("resolved") or {}
        typer.echo(f"task: {resolved.get('code')} match={resolved.get('match')}")


@test_case_app.command("upsert")
def test_case_upsert(
    project: Annotated[str | None, typer.Option("--project")] = None,
    title: Annotated[str | None, typer.Option("--title")] = None,
    ref: Annotated[str | None, typer.Option("--ref")] = None,
    expected_version: Annotated[int | None, typer.Option("--expected-version")] = None,
    steps_md: Annotated[str | None, typer.Option("--steps-md")] = None,
    expected_md: Annotated[str | None, typer.Option("--expected-md")] = None,
    status: Annotated[str | None, typer.Option("--status")] = None,
    last_result: Annotated[str | None, typer.Option("--last-result")] = None,
    body: Annotated[str | None, typer.Option("--body")] = None,
    body_file: Annotated[str | None, typer.Option("--body-file")] = None,
    json_output: JsonFlag = False,
) -> None:
    """Create or update a test case. Direct passed is rejected.

    Examples:

    \b
      vcl test-case upsert --project VCL --title "Login works" --json
    """
    _upsert_command(
        "/api/v1/test-cases",
        project=project,
        title=title,
        ref=ref,
        expected_version=expected_version,
        body=body,
        body_file=body_file,
        json_output=json_output,
        extra={
            "steps_md": steps_md,
            "expected_md": expected_md,
            "status": status,
            "last_result": last_result,
        },
        example='vcl test-case upsert --project VCL --title "Login works"',
    )


@trace_app.command("link")
def trace_link(
    project: Annotated[str | None, typer.Option("--project")] = None,
    from_ref: Annotated[str | None, typer.Option("--from")] = None,
    to_ref: Annotated[str | None, typer.Option("--to")] = None,
    rel: Annotated[str | None, typer.Option("--rel")] = None,
    json_output: JsonFlag = False,
) -> None:
    """Create a trace link.

    Examples:

    \b
      vcl trace link --project VCL --from PRD-001 --to DES-001 --rel specifies --json
    """
    example = "vcl trace link --project VCL --from PRD-001 --to DES-001 --rel specifies"
    call(
        "POST",
        "/api/v1/trace/link",
        json_output=json_output,
        json_body={
            "project": require(project, "--project", example, json_output=json_output),
            "from": require(from_ref, "--from", example, json_output=json_output),
            "to": require(to_ref, "--to", example, json_output=json_output),
            "rel": require(rel, "--rel", example, json_output=json_output),
        },
    )


@trace_app.command("unlink")
def trace_unlink(
    project: Annotated[str | None, typer.Option("--project")] = None,
    from_ref: Annotated[str | None, typer.Option("--from")] = None,
    to_ref: Annotated[str | None, typer.Option("--to")] = None,
    rel: Annotated[str | None, typer.Option("--rel")] = None,
    dry_run: Annotated[bool, typer.Option("--dry-run")] = False,
    json_output: JsonFlag = False,
) -> None:
    """Delete a trace link.

    Examples:

    \b
      vcl trace unlink --project VCL --from PRD-001 --to DES-001 --rel specifies --dry-run
    """
    example = "vcl trace unlink --project VCL --from PRD-001 --to DES-001 --rel specifies"
    call(
        "POST",
        "/api/v1/trace/unlink",
        json_output=json_output,
        json_body={
            "project": require(project, "--project", example, json_output=json_output),
            "from": require(from_ref, "--from", example, json_output=json_output),
            "to": require(to_ref, "--to", example, json_output=json_output),
            "rel": require(rel, "--rel", example, json_output=json_output),
            "dry_run": dry_run,
        },
    )


@trace_app.command("chain")
def trace_chain(
    ref: Annotated[str, typer.Argument()],
    project: Annotated[str | None, typer.Option("--project")] = None,
    kind: Annotated[str | None, typer.Option("--kind")] = None,
    json_output: JsonFlag = False,
) -> None:
    """Show the trace graph for any artifact ref.

    Examples:

    \b
      vcl trace chain TASK-001 --project VCL --json
    """
    project_key = require(
        project, "--project", "vcl trace chain TASK-001 --project VCL", json_output=json_output
    )
    call(
        "GET",
        "/api/v1/trace/chain",
        json_output=json_output,
        params={"project": project_key, "ref": ref, "kind": kind},
    )


@revision_app.command("diff")
def revision_diff(
    ref: Annotated[str, typer.Argument()],
    project: Annotated[str | None, typer.Option("--project")] = None,
    from_version: Annotated[int | None, typer.Option("--from-version")] = None,
    to_version: Annotated[int | None, typer.Option("--to-version")] = None,
    kind: Annotated[str | None, typer.Option("--kind")] = None,
    json_output: JsonFlag = False,
) -> None:
    """Show a unified Markdown diff between two versions.

    Examples:

    \b
      vcl revision diff PRD-001 --project VCL --from-version 1 --to-version 2 --json
    """
    example = "vcl revision diff PRD-001 --project VCL --from-version 1 --to-version 2"
    if from_version is None or to_version is None:
        fail(
            CliError(
                "--from-version and --to-version are required.",
                exit_code=2,
                hint=f"Example: {example}",
                code="VALIDATION_ERROR",
            ),
            json_output=json_output,
        )
    payload = call(
        "GET",
        "/api/v1/revisions/diff",
        json_output=json_output,
        params={
            "project": require(project, "--project", example, json_output=json_output),
            "ref": ref,
            "from_version": from_version,
            "to_version": to_version,
            "kind": kind,
        },
    )
    if not json_output:
        typer.echo(payload.get("diff") or "")
        typer.echo(f"change_note: {payload.get('change_note')}")


@build_app.command("register")
def build_register(
    project: Annotated[str | None, typer.Option("--project")] = None,
    build_ref: Annotated[str | None, typer.Option("--build-ref")] = None,
    env_url: Annotated[str | None, typer.Option("--env-url")] = None,
    notes_md: Annotated[str | None, typer.Option("--notes-md")] = None,
    baseline: Annotated[bool, typer.Option("--baseline")] = False,
    json_output: JsonFlag = False,
) -> None:
    """Register a testable build.

    Examples:

    \b
      vcl build register --project VCL --build-ref git:3f9a1c2 --json
      vcl build register --project VCL --build-ref release:v0.3.0 --baseline --json
    """
    example = "vcl build register --project VCL --build-ref git:3f9a1c2"
    call(
        "POST",
        "/api/v1/builds",
        json_output=json_output,
        json_body={
            "project": require(project, "--project", example, json_output=json_output),
            "build_ref": require(build_ref, "--build-ref", example, json_output=json_output),
            "env_url": env_url,
            "notes_md": notes_md or "",
            "baseline": baseline,
        },
    )


@build_app.command("list")
def build_list(
    project: Annotated[str | None, typer.Option("--project")] = None,
    json_output: JsonFlag = False,
) -> None:
    """List builds for a project.

    Examples:

    \b
      vcl build list --project VCL --json
    """
    project_key = require(
        project, "--project", "vcl build list --project VCL", json_output=json_output
    )
    call("GET", "/api/v1/builds", json_output=json_output, params={"project": project_key})


def run() -> None:
    """Entry point. With --json, usage errors and bad files are reported as JSON too."""
    json_output = "--json" in sys.argv[1:]
    try:
        # Standalone mode prints its own usage errors, as text, and always exits.
        code = app(standalone_mode=not json_output)
    except CliError as exc:
        error = exc
    except TyperException as exc:
        context = getattr(exc, "ctx", None)
        command = context.command_path if context is not None else "vcl"
        error = CliError(
            exc.format_message(),
            exit_code=exc.exit_code,
            hint=f"Run {command} --help for usage and examples.",
            code="VALIDATION_ERROR",
        )
    else:
        sys.exit(code if isinstance(code, int) else 0)
    try:
        fail(error, json_output=json_output)
    except typer.Exit as exc:
        sys.exit(exc.exit_code)
