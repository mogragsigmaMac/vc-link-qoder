"""Routes the web workbench depends on: typed contract, lists, lineage, history, and files."""

from __future__ import annotations

from typing import Any

import pytest
from tests.helpers import auth_header
from tests.qa_team import QaTeam

from vcl.adapters.api.app import app

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32
FILE_ROUTES = {"/api/v1/evidence/content", "/api/v1/ui-specs/images/content"}


def test_every_json_route_declares_its_response_fields() -> None:
    """An untyped response would reach the web client as `unknown`."""
    untyped = []
    for path, operations in app.openapi()["paths"].items():
        for method, operation in operations.items():
            if path == "/api/v1/web/keys/{key_id}/download":
                assert method == "post"
                assert operation["responses"]["200"]["content"] == {
                    "application/octet-stream": {"schema": {"type": "string", "format": "binary"}}
                }
                continue
            if path in FILE_ROUTES:
                continue
            schema = operation["responses"]["200"]["content"]["application/json"]["schema"]
            if "$ref" not in schema and "oneOf" not in schema:
                untyped.append(f"{method} {path}")
    assert untyped == []


def _codes(nodes: list[dict[str, Any]]) -> list[str]:
    return [str(node["code"]) for node in nodes]


def test_artifact_list_shows_the_chain_and_open_flags(qa_team: QaTeam) -> None:
    codes = qa_team.chain()
    qa_team.revise_prd(codes["prd"])

    listed = qa_team.get("qa", "/artifacts/list", kind="prd_item")["items"]
    assert _codes(listed) == [codes["prd"]]
    assert "body_md" not in listed[0]
    assert listed[0]["version"] == 2
    assert listed[0]["upstream"] == []
    assert _codes(listed[0]["downstream"]) == [codes["design"], codes["task"], codes["case"]]
    assert all(node["open_impact_flags"] for node in listed[0]["downstream"])

    task = qa_team.get("dev", "/artifacts/list", kind="dev_task")["items"][0]
    assert task["assignee"] == "Dev Dan"
    assert _codes(task["upstream"]) == [codes["prd"], codes["design"]]
    assert len(task["open_impact_flags"]) == 1

    spec = qa_team.post("pm", "/ui-specs", title="Key page", prd=codes["prd"])
    assert spec["prd"] == codes["prd"]
    row = qa_team.get("dev", "/artifacts/list", kind="ui_spec")["items"][0]
    assert (row["prd"], row["prd_title"]) == (codes["prd"], "Revoke behavior")

    for kind in ("raw_requirement", "system_design", "test_case"):
        assert "items" in qa_team.get("pm", "/artifacts/list", kind=kind)


@pytest.mark.parametrize("kind", ["test_run", "nonsense"])
def test_artifact_list_rejects_other_kinds(qa_team: QaTeam, kind: str) -> None:
    response = qa_team.request(
        "qa", "GET", "/artifacts/list", params={"project": "VCL", "kind": kind}
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_lineage_lists_direct_links_including_feedback(qa_team: QaTeam) -> None:
    codes = qa_team.chain()
    feedback = qa_team.feedback(category="code_impl", targets=[codes["design"]])
    qa_team.link(codes["task"], feedback["code"], "addresses")

    lineage = qa_team.get("pm", "/trace/lineage", ref=codes["task"])
    assert lineage["current"]["code"] == codes["task"]
    assert _codes(lineage["upstream"]) == [codes["prd"], codes["design"]]
    assert lineage["downstream"] == []
    assert {
        (link["from"]["code"], link["rel"], link["to"]["code"]) for link in lineage["links"]
    } == {
        (codes["task"], "implements", codes["design"]),
        (codes["task"], "addresses", feedback["code"]),
    }


def test_revision_history_names_authors_newest_first(qa_team: QaTeam) -> None:
    prd = qa_team.prd()
    qa_team.post(
        "pm", "/prd-items", ref=prd, expected_version=1, body_md="v2", change_note="Tighten scope"
    )
    revisions = qa_team.get("dev", "/revisions", ref=prd)["revisions"]
    assert [(item["version"], item["change_note"]) for item in revisions] == [
        (2, "Tighten scope"),
        (1, "created"),
    ]
    assert {item["author"] for item in revisions} == {"Pat PM"}


def test_spec_image_bytes_stay_inside_the_project(qa_team: QaTeam) -> None:
    spec = qa_team.post("pm", "/ui-specs", title="Key page", prd=qa_team.prd())["code"]
    uploaded = qa_team.request(
        "pm",
        "POST",
        "/ui-specs/images",
        data={"project": "VCL", "ref": spec, "caption": "Keys"},
        files={"file": ("keys.png", PNG)},
    )
    assert uploaded.status_code == 200, uploaded.text
    image_id = uploaded.json()["id"]

    def fetch(role: str, project: str) -> Any:
        return qa_team.request(
            role,
            "GET",
            "/ui-specs/images/content",
            params={"project": project, "image_id": image_id},
        )

    image = fetch("dev", "VCL")
    assert image.status_code == 200
    assert image.content == PNG
    assert image.headers["content-type"] == "image/png"
    assert image.headers["content-disposition"].startswith("attachment")
    assert image.headers["x-content-type-options"] == "nosniff"
    assert fetch("other_pm", "VCL").status_code == 403
    assert fetch("other_pm", "OTHER").status_code == 404


def test_unattached_evidence_leaves_the_list_once_used(qa_team: QaTeam) -> None:
    first, second = qa_team.evidence(), qa_team.evidence()
    assert _codes(qa_team.get("qa", "/evidence/unattached")["evidence"]) == [second, first]
    qa_team.feedback(evidence_ids=[first])
    remaining = _codes(qa_team.get("qa", "/evidence/unattached")["evidence"])
    assert first not in remaining
    assert second in remaining


def test_impact_history_is_listed_on_request(qa_team: QaTeam) -> None:
    codes = qa_team.chain()
    qa_team.revise_prd(codes["prd"])
    flag = qa_team.open_flags(codes["prd"])[codes["design"]]
    qa_team.ack("dev", flag)
    assert flag not in _codes(qa_team.get("pm", "/impact-flags")["impact_flags"])
    everything = qa_team.get("pm", "/impact-flags", include_acknowledged=True)["impact_flags"]
    assert _codes(everything)[-1] == flag
    assert everything[-1]["acknowledged"] is True


def test_people_are_visible_to_members_and_users_only_to_admins(qa_team: QaTeam) -> None:
    people = qa_team.get("dev", "/projects/people")["people"]
    assert people == [
        {"name": "Dev Dan", "role": "dev"},
        {"name": "Pat PM", "role": "pm"},
        {"name": "QA Quinn", "role": "qa"},
    ]
    assert qa_team.request("dev", "GET", "/admin/users").status_code == 403
    users = {user["name"]: user for user in qa_team.get("admin", "/admin/users")["users"]}
    assert [project["key"] for project in users["Other PM"]["projects"]] == ["OTHER"]
    assert users["Admin"]["projects"] == []


def test_role_change_applies_to_the_next_request(qa_team: QaTeam) -> None:
    for role in ("pm", "dev", "qa"):
        qa_team.refuse(role, "/admin/users/role", "FORBIDDEN", user="Dev Dan", role="admin")
    assert qa_team.request("dev", "GET", "/admin/users").status_code == 403

    changed = qa_team.post("admin", "/admin/users/role", user="Dev Dan", role="pm")
    assert changed == {"user": "Dev Dan", "role": "pm", "changed": True}
    qa_team.post("dev", "/prd-items", title="Now a PM")
    qa_team.refuse("dev", "/tasks", "FORBIDDEN", title="No longer a dev")
    again = qa_team.post("admin", "/admin/users/role", user="Dev Dan", role="pm")
    assert again["changed"] is False


def test_last_admin_cannot_be_demoted(qa_team: QaTeam) -> None:
    qa_team.refuse("admin", "/admin/users/role", "LAST_ADMIN", user="Admin", role="qa")
    qa_team.post("admin", "/admin/users/role", user="Dev Dan", role="admin")
    qa_team.post("admin", "/admin/users/role", user="Admin", role="qa")


def test_removed_member_loses_the_project(qa_team: QaTeam) -> None:
    qa_team.refuse("pm", "/admin/members/remove", "FORBIDDEN", user="Dev Dan")
    assert qa_team.post("admin", "/admin/members/remove", user="Dev Dan")["changed"] is True
    assert qa_team.post("admin", "/admin/members/remove", user="Dev Dan")["changed"] is False
    whoami = qa_team.http.get("/api/v1/auth/whoami", headers=auth_header(qa_team.keys["dev"]))
    assert whoami.json()["projects"] == []
