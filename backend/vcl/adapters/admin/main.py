"""Local admin CLI. Connects directly to PostgreSQL."""

from __future__ import annotations

import json
from typing import Annotated

import typer
from sqlalchemy.exc import SQLAlchemyError

from vcl.db.session import session_scope
from vcl.domain.errors import DomainError, ErrorCode
from vcl.services.admin import IssuedAdminKey, bootstrap_admin, reset_admin_key

app = typer.Typer(
    name="vcl-admin",
    help=(
        "Local VC Link administration. Run on the server; talks directly to PostgreSQL.\n\n"
        "Examples:\n\n"
        "\b\n"
        "  vcl-admin --help\n"
        '  vcl-admin bootstrap --name "Admin"\n'
        '  vcl-admin reset-key --name "Admin"'
    ),
    no_args_is_help=True,
    add_completion=False,
    rich_markup_mode=None,
    context_settings={"help_option_names": ["-h", "--help"]},
)

_EXIT = {
    ErrorCode.VALIDATION_ERROR: 2,
    ErrorCode.UNAUTHENTICATED: 3,
    ErrorCode.FORBIDDEN: 4,
    ErrorCode.NOT_FOUND: 6,
    ErrorCode.BOOTSTRAP_REFUSED: 7,
    ErrorCode.USER_DISABLED: 7,
    ErrorCode.CONFLICT: 7,
}


def _print_issued(result: IssuedAdminKey, *, json_output: bool, key_field: str) -> None:
    payload = {
        "admin_user": result.user_name,
        "admin_user_id": result.user_id,
        "role": result.role,
        "key_id": result.key_id,
        "key_prefix": result.key_prefix,
        "label": result.label,
        key_field: result.plaintext,
        "note": "Save this key securely. This command does not retrieve existing keys.",
    }
    if json_output:
        typer.echo(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    typer.echo(f"admin_user: {result.user_name} ({result.role})")
    typer.echo(f"admin_user_id: {result.user_id}")
    typer.echo(f"key_id: {result.key_id}")
    typer.echo(f"key_prefix: {result.key_prefix}")
    typer.echo(f"{key_field}: {result.plaintext}")
    typer.echo(f"note: {payload['note']}")


def _emit_error(
    *,
    json_output: bool,
    code: str,
    message: str,
    hint: str | None,
    exit_code: int,
) -> None:
    if json_output:
        typer.echo(
            json.dumps(
                {"error": {"code": code, "message": message, "hint": hint}},
                ensure_ascii=False,
            )
        )
        raise typer.Exit(exit_code)
    typer.echo(f"Error: {message}", err=True)
    if hint:
        typer.echo(hint, err=True)
    raise typer.Exit(exit_code)


def _handle_domain(error: DomainError, *, json_output: bool) -> None:
    _emit_error(
        json_output=json_output,
        code=error.code.value,
        message=error.message,
        hint=error.hint,
        exit_code=_EXIT.get(error.code, 1),
    )


@app.callback()
def _root() -> None:
    """Local administration for empty-database bootstrap and key recovery.

    Examples:

    \b
      vcl-admin --help
      vcl-admin bootstrap --name "Admin"
      vcl-admin reset-key --name "Admin"
    """


@app.command("bootstrap")
def bootstrap(
    name: Annotated[
        str | None,
        typer.Option("--name", help="Display name of the first admin user."),
    ] = None,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print machine-readable JSON, including the plaintext key."),
    ] = False,
) -> None:
    """Create the first admin user and initial API key on an empty database.

    Examples:

    \b
      vcl-admin bootstrap --name "Admin"
      vcl-admin bootstrap --name "Admin" --json
      DATABASE_URL=postgresql+psycopg://vcl:vcl@127.0.0.1:5432/vcl \\
        vcl-admin bootstrap --name "Admin"
    """
    if name is None or not name.strip():
        _emit_error(
            json_output=json_output,
            code="VALIDATION_ERROR",
            message="--name is required.",
            hint='Example: vcl-admin bootstrap --name "Admin"',
            exit_code=2,
        )
    try:
        with session_scope() as session:
            result = bootstrap_admin(session, name or "")
    except DomainError as exc:
        _handle_domain(exc, json_output=json_output)
        return
    except SQLAlchemyError as exc:
        _emit_error(
            json_output=json_output,
            code="DATABASE_UNAVAILABLE",
            message=f"cannot connect to the database: {exc}",
            hint=(
                "start PostgreSQL and set DATABASE_URL, then rerun "
                'vcl-admin bootstrap --name "Admin"'
            ),
            exit_code=1,
        )
        return
    _print_issued(result, json_output=json_output, key_field="initial_key")


@app.command("reset-key")
def reset_key(
    name: Annotated[
        str | None,
        typer.Option("--name", help="Name of an existing active admin user."),
    ] = None,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print machine-readable JSON, including the plaintext key."),
    ] = False,
) -> None:
    """Issue a new API key for an existing active admin without revoking other keys.

    Examples:

    \b
      vcl-admin reset-key --name "Admin"
      vcl-admin reset-key --name "Admin" --json
      DATABASE_URL=postgresql+psycopg://vcl:vcl@127.0.0.1:5432/vcl \\
        vcl-admin reset-key --name "Admin"
    """
    if name is None or not name.strip():
        _emit_error(
            json_output=json_output,
            code="VALIDATION_ERROR",
            message="--name is required.",
            hint='Example: vcl-admin reset-key --name "Admin"',
            exit_code=2,
        )
    try:
        with session_scope() as session:
            result = reset_admin_key(session, name or "")
    except DomainError as exc:
        _handle_domain(exc, json_output=json_output)
        return
    except SQLAlchemyError as exc:
        _emit_error(
            json_output=json_output,
            code="DATABASE_UNAVAILABLE",
            message=f"cannot connect to the database: {exc}",
            hint=(
                "start PostgreSQL and set DATABASE_URL, then rerun "
                'vcl-admin reset-key --name "Admin"'
            ),
            exit_code=1,
        )
        return
    _print_issued(result, json_output=json_output, key_field="new_key")


def run() -> None:
    app()
