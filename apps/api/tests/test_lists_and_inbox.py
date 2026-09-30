"""Server-side filtering and paging for releases and audit events, and the inbox (phase B)."""

from datetime import timedelta

import pytest
from conftest import upload_supply_chain_evidence
from test_progressive_rollouts import analyze, start_rollout, verified_deployment
from test_teams import create_org, create_project, create_workload
from verideploy.domain.models import now


def make_release(client, headers, workload_id, seed):
    response = client.post(
        "/api/v1/releases",
        headers={**headers, "Idempotency-Key": f"list-release-{seed}-0001"},
        json={
            "workload_id": workload_id,
            "commit_sha": seed * 40,
            "artifact_digest": f"sha256:{seed * 64}",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def evaluate(client, headers, release, **evidence):
    upload_supply_chain_evidence(client, headers, release, **evidence)
    outcome = client.post(f"/api/v1/releases/{release['id']}/evaluate", headers=headers)
    return outcome.json()["outcome"]


@pytest.fixture
def estate(client):
    """Acme: Payments owns Checkout (3 releases), Search owns Index (1), plus a shared tool."""
    acme = create_org(client, "acme")
    acme.add_team("payments", "Payments")
    acme.add_team("search", "Search")
    for name in ("priya", "sam"):
        acme.add_user(name)
    acme.add_user("alex", role="approver")
    acme.add_member("payments", "priya")
    acme.add_member("search", "sam")
    priya, sam = acme.headers["priya"], acme.headers["sam"]
    checkout = create_workload(
        client,
        priya,
        create_project(client, priya, "checkout", acme.teams["payments"]["id"]).json()["id"],
        "Checkout API",
    ).json()
    index = create_workload(
        client,
        sam,
        create_project(client, sam, "index", acme.teams["search"]["id"]).json()["id"],
        "Index Builder",
    ).json()
    tools = create_workload(
        client, acme.admin, create_project(client, acme.admin, "tools").json()["id"], "Tool Box"
    ).json()
    releases = {
        "approved": make_release(client, priya, checkout["id"], "7"),
        "warning": make_release(client, priya, checkout["id"], "b"),
        "blocked": make_release(client, priya, checkout["id"], "c"),
        "index": make_release(client, sam, index["id"], "d"),
        "tools": make_release(client, acme.admin, tools["id"], "e"),
    }
    assert evaluate(client, priya, releases["approved"]) == "approved"
    assert evaluate(client, priya, releases["warning"], high=1) == "warning"
    assert evaluate(client, priya, releases["blocked"], critical=2) == "blocked"
    acme.workloads = {"checkout": checkout, "index": index, "tools": tools}
    acme.releases = releases
    return acme


def listing(client, headers, **params):
    response = client.get("/api/v1/releases", headers=headers, params=params)
    assert response.status_code == 200, response.text
    return response.json(), int(response.headers["X-Total-Count"])


def test_release_list_carries_service_and_team(client, estate):
    items, total = listing(client, estate.admin)
    assert total == 5
    by_id = {item["id"]: item for item in items}
    checkout = by_id[estate.releases["approved"]["id"]]
    assert checkout["workload_name"] == "Checkout API"
    assert checkout["team_name"] == "Payments"
    assert checkout["project_name"] == "Checkout"
    assert by_id[estate.releases["tools"]["id"]]["team_id"] is None


def test_release_list_pages_on_the_server(client, estate):
    first, total = listing(client, estate.admin, limit=2, offset=0)
    second, _ = listing(client, estate.admin, limit=2, offset=2)
    third, _ = listing(client, estate.admin, limit=2, offset=4)
    assert total == 5
    assert [len(first), len(second), len(third)] == [2, 2, 1]
    seen = [item["id"] for item in first + second + third]
    assert len(set(seen)) == 5
    assert client.get("/api/v1/releases?limit=501", headers=estate.admin).status_code == 422
    assert client.get("/api/v1/releases?offset=-1", headers=estate.admin).status_code == 422


def test_release_list_filters(client, estate):
    payments = estate.teams["payments"]["id"]
    ids = lambda items: {item["id"] for item in items}  # noqa: E731
    items, total = listing(client, estate.admin, team_id=payments)
    assert total == 3 and {item["team_name"] for item in items} == {"Payments"}
    items, _ = listing(client, estate.admin, team_id="shared")
    assert ids(items) == {estate.releases["tools"]["id"]}
    items, _ = listing(client, estate.admin, state="blocked")
    assert ids(items) == {estate.releases["blocked"]["id"]}
    items, _ = listing(client, estate.admin, state="pending")
    assert ids(items) == {estate.releases["index"]["id"], estate.releases["tools"]["id"]}
    items, _ = listing(client, estate.admin, workload_id=estate.workloads["index"]["id"])
    assert ids(items) == {estate.releases["index"]["id"]}
    # Search matches service names, digests and authors, case-insensitively.
    assert listing(client, estate.admin, q="INDEX builder")[1] == 1
    assert listing(client, estate.admin, q="sha256:eeee")[1] == 1
    assert listing(client, estate.admin, q="sam@acme")[1] == 1
    # LIKE wildcards are matched literally.
    assert listing(client, estate.admin, q="%")[1] == 0
    assert client.get("/api/v1/releases?state=unknown", headers=estate.admin).status_code == 422


def test_release_list_sorting(client, estate):
    items, _ = listing(client, estate.admin, sort="status")
    assert [item["state"] for item in items][:2] == ["blocked", "warning"]
    newest, _ = listing(client, estate.admin, sort="newest")
    oldest, _ = listing(client, estate.admin, sort="oldest")
    assert [item["id"] for item in newest] == [item["id"] for item in reversed(oldest)]
    by_author, _ = listing(client, estate.admin, sort="author")
    authors = [item["created_by"] for item in by_author]
    assert authors == sorted(authors)


def test_release_stats_follow_the_same_filters(client, estate):
    stats = client.get("/api/v1/releases/stats", headers=estate.admin).json()
    assert stats == {"all": 5, "approved": 1, "warning": 1, "blocked": 1, "pending": 2}
    payments = client.get(
        "/api/v1/releases/stats",
        headers=estate.admin,
        params={"team_id": estate.teams["payments"]["id"]},
    ).json()
    assert payments == {"all": 3, "approved": 1, "warning": 1, "blocked": 1, "pending": 0}
    searched = client.get("/api/v1/releases/stats", headers=estate.admin, params={"q": "tool"})
    assert searched.json()["all"] == 1


def test_lists_never_cross_organizations(client, estate):
    globex = create_org(client, "globex")
    assert listing(client, globex.admin) == ([], 0)
    assert client.get("/api/v1/releases/stats", headers=globex.admin).json()["all"] == 0
    # Filtering by another organization's workload or team finds nothing.
    assert listing(client, globex.admin, workload_id=estate.workloads["checkout"]["id"]) == ([], 0)
    assert listing(client, globex.admin, team_id=estate.teams["payments"]["id"]) == ([], 0)
    events, total = audit(client, globex.admin, q="release")
    assert total == 0 and client.get("/api/v1/inbox", headers=globex.admin).json() == []


def audit(client, headers, **params):
    response = client.get("/api/v1/audit-events", headers=headers, params=params)
    assert response.status_code == 200, response.text
    return response.json(), int(response.headers["X-Total-Count"])


def test_audit_trail_filters_and_pages(client, estate):
    everything, total = audit(client, estate.admin, limit=500)
    assert total == len(everything) > 20
    page, paged_total = audit(client, estate.admin, limit=5, offset=5)
    assert paged_total == total and page == everything[5:10]

    releases, _ = audit(client, estate.admin, action="release", limit=500)
    assert releases and all(event["action"].startswith("release.") for event in releases)
    exact, _ = audit(client, estate.admin, action="release.created", limit=500)
    assert len(exact) == 5
    priya, _ = audit(client, estate.admin, actor="priya@acme.test", limit=500)
    assert priya and {event["actor_id"] for event in priya} == {"priya@acme.test"}
    searched, _ = audit(client, estate.admin, q="TEAM.MEMBER", limit=500)
    assert {event["action"] for event in searched} == {"team.member_added"}
    future, future_total = audit(
        client, estate.admin, since=(now() + timedelta(hours=1)).isoformat()
    )
    assert (future, future_total) == ([], 0)
    oldest, _ = audit(client, estate.admin, order="oldest", limit=500)
    assert oldest == list(reversed(everything))


def test_audit_outcome_filter_and_stats(client, estate):
    # A refused cross-team change is recorded as a failure.
    client.post(
        "/api/v1/workloads",
        headers=estate.headers["sam"],
        json={
            "project_id": estate.workloads["checkout"]["project_id"],
            "name": "Side door",
            "workload_type": "application",
        },
    )
    failures, failure_total = audit(client, estate.admin, outcome="failure")
    assert failure_total >= 1 and {event["outcome"] for event in failures} == {"failure"}
    stats = client.get("/api/v1/audit-events/stats", headers=estate.admin).json()
    assert stats["all"] == stats["success"] + stats["failure"]
    assert stats["failure"] == failure_total
    denied = client.get(
        "/api/v1/audit-events/stats",
        headers=estate.admin,
        params={"action": "project.change_denied"},
    ).json()
    assert denied == {"all": 1, "success": 0, "failure": 1}


def test_inbox_collects_everything_waiting_on_a_person(client, estate):
    priya = estate.headers["priya"]
    approved = estate.releases["approved"]
    deployment = verified_deployment(
        client, priya, approved, strategy="blue_green", environment="production"
    )
    rollout = start_rollout(
        client, priya, deployment, auto_promote=False, requires_manual_approval=True
    )
    assert analyze(client, priya, rollout).json()["state"] == "awaiting_approval"
    # A breach right after the deploy recommends a rollback.
    client.post(
        f"/api/v1/workloads/{approved['workload_id']}/metrics",
        headers=priya,
        json={
            "source": "test",
            "points": [
                {
                    "at": now().isoformat(),
                    "request_count": 300,
                    "error_count": 60,
                    "latency_samples_ms": [2000],
                }
            ],
        },
    )

    items = client.get("/api/v1/inbox", headers=estate.headers["alex"]).json()
    kinds = [item["kind"] for item in items]
    assert kinds.count("rollout_approval") == 1
    assert kinds.count("release_review") == 1
    # Three broken objectives on one service are a single rollback decision.
    assert kinds.count("rollback_recommended") == 1
    assert {"rollout_approval", "release_review", "rollback_recommended"} <= set(kinds)
    approval = next(item for item in items if item["kind"] == "rollout_approval")
    assert approval["id"] == rollout["id"]
    assert approval["workload_name"] == "Checkout API" and approval["team_name"] == "Payments"
    assert approval["environment"] == "production"
    assert approval["can_act"] is True and approval["blocked_reason"] is None
    review = next(item for item in items if item["kind"] == "release_review")
    assert review["release_id"] == estate.releases["warning"]["id"]
    rollback = next(item for item in items if item["kind"] == "rollback_recommended")
    assert rollback["release_id"] == approved["id"]
    assert len(rollback["alert_ids"]) == 3
    assert "3 objectives are broken" in rollback["detail"]
    times = [item["waiting_since"] for item in items]
    assert times == sorted(times)

    # The release creator and plain developers see the item but cannot approve it.
    by_creator = client.get("/api/v1/inbox", headers=priya).json()
    creator_view = next(item for item in by_creator if item["kind"] == "rollout_approval")
    assert creator_view["can_act"] is False
    assert "Only approvers" in creator_view["blocked_reason"]
    estate.add_user("vera", role="viewer")
    viewer_items = client.get("/api/v1/inbox", headers=estate.headers["vera"]).json()
    assert len(viewer_items) == len(items)
    assert all(item["can_act"] is False for item in viewer_items)

    # Once approved, the rollout leaves the inbox.
    promoted = client.post(
        f"/api/v1/rollouts/{rollout['id']}/approve",
        headers=estate.headers["alex"],
        json={"reason": "Production checks reviewed."},
    )
    assert promoted.status_code == 200
    after = client.get("/api/v1/inbox", headers=estate.headers["alex"]).json()
    assert "rollout_approval" not in {item["kind"] for item in after}


def test_approver_who_created_the_release_is_told_why_they_cannot_act(client, estate):
    alex = estate.headers["alex"]
    # Approvers cannot create releases, so an admin creates one and then tries to approve it.
    admin = estate.admin
    release = make_release(client, admin, estate.workloads["tools"]["id"], "f")
    assert evaluate(client, admin, release) == "approved"
    deployment = verified_deployment(client, admin, release, strategy="blue_green")
    rollout = start_rollout(
        client, admin, deployment, auto_promote=False, requires_manual_approval=True
    )
    analyze(client, admin, rollout)
    item = next(
        item
        for item in client.get("/api/v1/inbox", headers=admin).json()
        if item["kind"] == "rollout_approval"
    )
    assert item["can_act"] is False
    assert "someone else must approve" in item["blocked_reason"]
    assert next(
        item
        for item in client.get("/api/v1/inbox", headers=alex).json()
        if item["kind"] == "rollout_approval"
    )["can_act"]
