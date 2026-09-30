"""Teams, enforced team ownership, member deactivation and organization suspension (ADR 0025)."""

from dataclasses import dataclass, field

import pytest
from conftest import PLATFORM_HEADERS, upload_supply_chain_evidence

PASSWORD = "Team-Ownership-2026"
VERIFY_CHECKS = [
    {"check_name": "readiness", "status": "pass", "observed_value": "ok", "expected_value": "ok"}
]


def login(client, slug, email, password=PASSWORD):
    response = client.post(
        "/api/v1/auth/login",
        json={"tenant_slug": slug, "email": email, "password": password},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@dataclass
class Org:
    client: object
    slug: str
    id: str
    admin: dict
    users: dict = field(default_factory=dict)
    headers: dict = field(default_factory=dict)
    teams: dict = field(default_factory=dict)

    def add_user(self, name, role="developer"):
        email = f"{name}@{self.slug}.test"
        response = self.client.post(
            "/api/v1/users",
            headers=self.admin,
            json={"email": email, "display_name": name.title(), "password": PASSWORD, "role": role},
        )
        assert response.status_code == 201, response.text
        self.users[name] = response.json()
        self.headers[name] = login(self.client, self.slug, email)
        return self.users[name]

    def add_team(self, slug, name):
        response = self.client.post(
            "/api/v1/teams", headers=self.admin, json={"slug": slug, "name": name}
        )
        assert response.status_code == 201, response.text
        self.teams[slug] = response.json()
        return self.teams[slug]

    def add_member(self, team, user, team_role="member", headers=None):
        return self.client.post(
            f"/api/v1/teams/{self.teams[team]['id']}/members",
            headers=headers or self.admin,
            json={"user_id": self.users[user]["id"], "team_role": team_role},
        )


def create_org(client, slug):
    response = client.post(
        "/api/v1/organizations",
        headers=PLATFORM_HEADERS,
        json={
            "name": f"{slug.title()} Corp",
            "slug": slug,
            "admin_name": "Org Admin",
            "admin_email": f"admin@{slug}.test",
            "admin_password": PASSWORD,
        },
    )
    assert response.status_code == 201, response.text
    return Org(client, slug, response.json()["id"], login(client, slug, f"admin@{slug}.test"))


@pytest.fixture
def org(client):
    """Acme with two teams: Priya on Payments, Sam on Search, plus an approver."""
    acme = create_org(client, "acme")
    acme.add_team("payments", "Payments")
    acme.add_team("search", "Search")
    for name in ("priya", "sam"):
        acme.add_user(name)
    acme.add_user("alex", role="approver")
    assert acme.add_member("payments", "priya").status_code == 200
    assert acme.add_member("search", "sam").status_code == 200
    return acme


def create_project(client, headers, slug, team_id=None):
    return client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "slug": slug,
            "name": slug.title(),
            "repository_url": f"https://example.com/{slug}",
            "team_id": team_id,
        },
    )


def create_workload(client, headers, project_id, name="Checkout API"):
    return client.post(
        "/api/v1/workloads",
        headers=headers,
        json={"project_id": project_id, "name": name, "workload_type": "application"},
    )


def create_release(client, headers, workload_id, seed="a"):
    return client.post(
        "/api/v1/releases",
        headers={**headers, "Idempotency-Key": f"team-release-{seed}-0001"},
        json={
            "workload_id": workload_id,
            "commit_sha": seed * 40,
            "artifact_digest": f"sha256:{seed * 64}",
        },
    )


def payments_release(client, org):
    """Build an approved Payments release as its own team member."""
    project = create_project(client, org.headers["priya"], "checkout", org.teams["payments"]["id"])
    assert project.status_code == 201, project.text
    workload = create_workload(client, org.headers["priya"], project.json()["id"])
    assert workload.status_code == 201, workload.text
    release = create_release(client, org.headers["priya"], workload.json()["id"])
    assert release.status_code == 201, release.text
    return project.json(), workload.json(), release.json()


def assert_denied(response, code):
    assert response.status_code == 403, response.text
    assert response.json()["detail"]["code"] == code


def test_admin_creates_teams_and_everyone_can_list_them(client, org):
    listed = client.get("/api/v1/teams", headers=org.headers["sam"])
    assert listed.status_code == 200
    by_slug = {team["slug"]: team for team in listed.json()}
    assert set(by_slug) == {"payments", "search"}
    assert by_slug["search"]["my_team_role"] == "member"
    assert by_slug["payments"]["my_team_role"] is None
    assert by_slug["payments"]["member_count"] == 1

    duplicate = client.post(
        "/api/v1/teams", headers=org.admin, json={"slug": "payments", "name": "Again"}
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]["code"] == "team_slug_conflict"

    by_developer = client.post(
        "/api/v1/teams", headers=org.headers["priya"], json={"slug": "rogue", "name": "Rogue"}
    )
    assert by_developer.status_code == 403


def test_maintainers_manage_their_own_team_and_members_cannot(client, org):
    org.add_user("maya")
    org.add_user("noah")
    assert org.add_member("payments", "maya", "maintainer").status_code == 200
    maya = org.headers["maya"]

    added = org.add_member("payments", "noah", headers=maya)
    assert added.status_code == 200, added.text
    assert {member["email"] for member in added.json()} == {
        "priya@acme.test",
        "maya@acme.test",
        "noah@acme.test",
    }
    assert org.add_member("payments", "noah", headers=maya).status_code == 409

    # A maintainer of Payments has no say over Search, and a plain member has none at all.
    assert_denied(org.add_member("search", "noah", headers=maya), "team_maintainer_required")
    assert_denied(
        org.add_member("payments", "sam", headers=org.headers["priya"]),
        "team_maintainer_required",
    )

    payments_id = org.teams["payments"]["id"]
    noah_id = org.users["noah"]["id"]
    promoted = client.patch(
        f"/api/v1/teams/{payments_id}/members/{noah_id}",
        headers=maya,
        json={"team_role": "maintainer"},
    )
    assert promoted.status_code == 200
    assert {m["email"]: m["team_role"] for m in promoted.json()}["noah@acme.test"] == "maintainer"

    removed = client.delete(f"/api/v1/teams/{payments_id}/members/{noah_id}", headers=maya)
    assert removed.status_code == 204
    missing = client.delete(f"/api/v1/teams/{payments_id}/members/{noah_id}", headers=maya)
    assert missing.status_code == 404

    actions = [
        event["action"]
        for event in client.get("/api/v1/audit-events", headers=org.admin).json()
        if event["action"].startswith("team.")
    ]
    assert {"team.created", "team.member_added", "team.member_updated", "team.member_removed"} <= (
        set(actions)
    )


def test_team_member_runs_the_full_release_flow_for_their_service(client, org):
    priya = org.headers["priya"]
    _, _, release = payments_release(client, org)
    upload_supply_chain_evidence(client, priya, release)
    job = client.post(f"/api/v1/releases/{release['id']}/evaluation-jobs", headers=priya)
    assert job.status_code == 202, job.text
    assert client.get(f"/api/v1/releases/{release['id']}", headers=priya).json()["state"] == (
        "approved"
    )

    deployment = client.post(
        f"/api/v1/releases/{release['id']}/deployments",
        headers=priya,
        json={"environment": "staging", "strategy": "canary"},
    )
    assert deployment.status_code == 201, deployment.text
    # Team-owned services deploy into a namespace of their own team.
    assert deployment.json()["namespace"] == "vd-acme-payments"
    deployment_id = deployment.json()["id"]
    assert client.post(f"/api/v1/deployments/{deployment_id}/sync", headers=priya).is_success
    verified = client.post(
        f"/api/v1/deployments/{deployment_id}/verify",
        headers=priya,
        json={"observed_digest": release["artifact_digest"], "checks": VERIFY_CHECKS},
    )
    assert verified.status_code == 200, verified.text


def test_developer_cannot_change_another_teams_service(client, org):
    priya, sam = org.headers["priya"], org.headers["sam"]
    project, workload, release = payments_release(client, org)
    rid = release["id"]

    assert_denied(
        create_workload(client, sam, project["id"], "Side door"), "team_membership_required"
    )
    assert_denied(create_release(client, sam, workload["id"], "c"), "team_membership_required")
    assert_denied(
        client.post(
            f"/api/v1/releases/{rid}/evidence/sbom",
            headers=sam,
            json={"subject_digest": release["artifact_digest"], "report": {}},
        ),
        "team_membership_required",
    )
    assert_denied(
        client.post(f"/api/v1/releases/{rid}/evaluate", headers=sam), ("team_membership_required")
    )
    assert_denied(
        client.post(f"/api/v1/releases/{rid}/evaluation-jobs", headers=sam),
        "team_membership_required",
    )

    upload_supply_chain_evidence(client, priya, release)
    assert client.post(f"/api/v1/releases/{rid}/evaluate", headers=priya).is_success
    assert_denied(
        client.post(
            f"/api/v1/releases/{rid}/deployments",
            headers=sam,
            json={"environment": "staging", "strategy": "canary"},
        ),
        "team_membership_required",
    )
    deployment = client.post(
        f"/api/v1/releases/{rid}/deployments",
        headers=priya,
        json={"environment": "staging", "strategy": "canary"},
    ).json()
    assert_denied(
        client.post(f"/api/v1/deployments/{deployment['id']}/sync", headers=sam),
        "team_membership_required",
    )

    # Reading stays organization-wide so that governance keeps full visibility.
    assert client.get(f"/api/v1/releases/{rid}", headers=sam).status_code == 200

    denied = [
        event
        for event in client.get("/api/v1/audit-events", headers=org.admin).json()
        if event["action"] == "project.change_denied"
    ]
    assert denied and all(event["actor_id"] == "sam@acme.test" for event in denied)
    assert denied[0]["outcome"] == "failure"
    assert denied[0]["details"]["team_id"] == org.teams["payments"]["id"]


def test_rollout_actions_are_limited_to_the_owning_team(client, org):
    priya, sam = org.headers["priya"], org.headers["sam"]
    _, _, release = payments_release(client, org)
    upload_supply_chain_evidence(client, priya, release)
    client.post(f"/api/v1/releases/{release['id']}/evaluate", headers=priya)
    deployment = client.post(
        f"/api/v1/releases/{release['id']}/deployments",
        headers=priya,
        json={"environment": "staging", "strategy": "canary"},
    ).json()
    client.post(f"/api/v1/deployments/{deployment['id']}/sync", headers=priya)
    client.post(
        f"/api/v1/deployments/{deployment['id']}/verify",
        headers=priya,
        json={"observed_digest": release["artifact_digest"], "checks": VERIFY_CHECKS},
    )
    rollout_body = {"stable_digest": f"sha256:{'0' * 64}"}
    assert_denied(
        client.post(
            f"/api/v1/deployments/{deployment['id']}/rollouts", headers=sam, json=rollout_body
        ),
        "team_membership_required",
    )
    rollout = client.post(
        f"/api/v1/deployments/{deployment['id']}/rollouts", headers=priya, json=rollout_body
    )
    assert rollout.status_code == 201, rollout.text
    rollout_id = rollout.json()["id"]
    assert_denied(
        client.post(
            f"/api/v1/rollouts/{rollout_id}/actions",
            headers=sam,
            json={"action": "pause", "reason": "Not my service"},
        ),
        "team_membership_required",
    )
    metrics = {
        "source": "prometheus-test",
        "error_rate_percent": 0.1,
        "p95_latency_ms": 100,
        "availability_percent": 99.99,
        "sample_count": 500,
    }
    assert_denied(
        client.post(f"/api/v1/rollouts/{rollout_id}/analyses", headers=sam, json=metrics),
        "team_membership_required",
    )
    assert client.post(
        f"/api/v1/rollouts/{rollout_id}/analyses", headers=priya, json=metrics
    ).is_success


def test_admins_approvers_and_background_jobs_act_across_teams(client, org):
    _, workload, release = payments_release(client, org)
    # Organization admins govern every team.
    assert create_release(client, org.admin, workload["id"], "d").status_code == 201
    upload_supply_chain_evidence(client, org.admin, release)
    # Approvers review across teams; the queued job runs without re-checking ownership.
    job = client.post(
        f"/api/v1/releases/{release['id']}/evaluation-jobs", headers=org.headers["alex"]
    )
    assert job.status_code == 202
    finished = client.get(f"/api/v1/jobs/{job.json()['id']}", headers=org.headers["alex"])
    assert finished.json()["status"] == "succeeded"


def test_developer_can_only_create_projects_for_their_own_teams(client, org):
    priya = org.headers["priya"]
    own = create_project(client, priya, "ledger", org.teams["payments"]["id"])
    assert own.status_code == 201
    assert own.json()["team_id"] == org.teams["payments"]["id"]
    assert_denied(
        create_project(client, priya, "index", org.teams["search"]["id"]),
        "team_membership_required",
    )
    unknown = create_project(client, priya, "ghost", "00000000-0000-0000-0000-000000000000")
    assert unknown.status_code == 404


def test_unassigned_projects_are_shared_until_ownership_is_required(client, org):
    priya = org.headers["priya"]
    shared = create_project(client, org.admin, "shared-tools")
    assert shared.status_code == 201
    assert shared.json()["team_id"] is None
    assert create_workload(client, priya, shared.json()["id"], "Tool A").status_code == 201

    enabled = client.patch(
        "/api/v1/tenant-controls", headers=org.admin, json={"require_team_ownership": True}
    )
    assert enabled.status_code == 200
    assert enabled.json()["require_team_ownership"] is True

    assert_denied(
        create_workload(client, priya, shared.json()["id"], "Tool B"), "team_ownership_required"
    )
    assert_denied(create_project(client, priya, "loose"), "team_ownership_required")
    # Admins may still work on shared projects and assign an owner.
    assert create_workload(client, org.admin, shared.json()["id"], "Tool C").status_code == 201
    assigned = client.patch(
        f"/api/v1/projects/{shared.json()['id']}",
        headers=org.admin,
        json={"team_id": org.teams["payments"]["id"]},
    )
    assert assigned.status_code == 200
    assert create_workload(client, priya, shared.json()["id"], "Tool D").status_code == 201


def test_only_admins_assign_project_owners(client, org):
    project, _, _ = payments_release(client, org)
    url = f"/api/v1/projects/{project['id']}"
    assert client.patch(url, headers=org.headers["priya"], json={"team_id": None}).status_code == (
        403
    )
    cleared = client.patch(url, headers=org.admin, json={"team_id": None})
    assert cleared.status_code == 200
    assert cleared.json()["team_id"] is None
    missing = client.patch(url, headers=org.admin, json={})
    assert missing.status_code == 422
    unknown = client.patch(url, headers=org.admin, json={"team_id": "no-such-team"})
    assert unknown.status_code == 404
    owner_events = [
        event
        for event in client.get("/api/v1/audit-events", headers=org.admin).json()
        if event["action"] == "project.owner_changed"
    ]
    assert owner_events[0]["details"] == {
        "previous_team_id": org.teams["payments"]["id"],
        "team_id": None,
    }


def test_catalog_and_team_detail_show_ownership_and_latest_release(client, org):
    project, workload, release = payments_release(client, org)
    create_project(client, org.admin, "shared-tools")

    catalog = client.get("/api/v1/projects", headers=org.headers["sam"])
    assert catalog.status_code == 200
    by_slug = {item["slug"]: item for item in catalog.json()}
    assert by_slug["shared-tools"]["team_name"] is None
    checkout = by_slug["checkout"]
    assert checkout["team_name"] == "Payments"
    assert checkout["workloads"][0]["release_count"] == 1
    assert checkout["workloads"][0]["latest_release"]["id"] == release["id"]
    assert checkout["workloads"][0]["latest_release"]["state"] == "evidence_pending"

    detail = client.get(f"/api/v1/teams/{org.teams['payments']['id']}", headers=org.admin)
    assert detail.status_code == 200
    body = detail.json()
    assert body["project_count"] == 1
    assert [item["id"] for item in body["projects"]] == [project["id"]]
    assert [member["email"] for member in body["members"]] == ["priya@acme.test"]
    assert body["members"][0]["role"] == "developer"


def test_deactivated_member_loses_access_immediately(client, org):
    priya = org.headers["priya"]
    user_id = org.users["priya"]["id"]
    deactivated = client.patch(
        f"/api/v1/users/{user_id}", headers=org.admin, json={"is_active": False}
    )
    assert deactivated.status_code == 200
    assert deactivated.json()["is_active"] is False

    # The token issued before deactivation stops working at once.
    assert client.get("/api/v1/releases", headers=priya).status_code == 401
    login_attempt = client.post(
        "/api/v1/auth/login",
        json={"tenant_slug": "acme", "email": "priya@acme.test", "password": PASSWORD},
    )
    assert login_attempt.status_code == 403
    assert login_attempt.json()["detail"]["code"] == "account_deactivated"
    # A wrong password still returns the generic answer, so status is not revealed.
    wrong = client.post(
        "/api/v1/auth/login",
        json={"tenant_slug": "acme", "email": "priya@acme.test", "password": "wrong-password"},
    )
    assert wrong.status_code == 401

    # Deactivated members keep their team row but hold no team rights and cannot be added.
    team = client.get(f"/api/v1/teams/{org.teams['payments']['id']}", headers=org.admin).json()
    assert team["members"][0]["is_active"] is False
    org.add_user("ivy")
    client.patch(
        f"/api/v1/users/{org.users['ivy']['id']}", headers=org.admin, json={"is_active": False}
    )
    assert org.add_member("payments", "ivy").status_code == 409

    reactivated = client.patch(
        f"/api/v1/users/{user_id}", headers=org.admin, json={"is_active": True}
    )
    assert reactivated.status_code == 200
    assert client.get("/api/v1/releases", headers=priya).status_code == 200
    actions = {
        event["action"] for event in client.get("/api/v1/audit-events", headers=org.admin).json()
    }
    assert {"user.deactivated", "user.reactivated", "auth.login_denied"} <= actions


def test_admin_changes_roles_but_not_their_own_or_a_super_admins(client, org):
    promoted = client.patch(
        f"/api/v1/users/{org.users['priya']['id']}", headers=org.admin, json={"role": "approver"}
    )
    assert promoted.status_code == 200
    assert promoted.json()["role"] == "approver"

    admin_id = next(
        user["id"]
        for user in client.get("/api/v1/users", headers=org.admin).json()
        if user["email"] == "admin@acme.test"
    )
    own = client.patch(f"/api/v1/users/{admin_id}", headers=org.admin, json={"is_active": False})
    assert own.status_code == 409
    assert own.json()["detail"]["code"] == "cannot_change_own_account"

    platform = client.patch(
        f"/api/v1/users/{org.users['sam']['id']}",
        headers=org.admin,
        json={"role": "platform_admin"},
    )
    assert platform.status_code == 422
    by_developer = client.patch(
        f"/api/v1/users/{org.users['sam']['id']}",
        headers=org.headers["sam"],
        json={"role": "viewer"},
    )
    assert by_developer.status_code == 403


def test_platform_admin_suspends_and_reactivates_an_organization(client, org):
    platform = login(client, "verideploy", "admin@verideploy.local", "VeriDeploy@Admin2026")
    url = f"/api/v1/organizations/{org.id}"
    suspended = client.patch(url, headers=platform, json={"status": "suspended"})
    assert suspended.status_code == 200
    assert suspended.json()["status"] == "suspended"

    blocked = client.get("/api/v1/releases", headers=org.admin)
    assert blocked.status_code == 403
    assert blocked.json()["detail"]["code"] == "organization_suspended"
    login_attempt = client.post(
        "/api/v1/auth/login",
        json={"tenant_slug": "acme", "email": "admin@acme.test", "password": PASSWORD},
    )
    assert login_attempt.status_code == 403
    assert login_attempt.json()["detail"]["code"] == "organization_suspended"

    listed = client.get("/api/v1/organizations", headers=platform).json()
    assert {item["slug"]: item["status"] for item in listed}["acme"] == "suspended"

    assert client.patch(url, headers=platform, json={"status": "active"}).status_code == 200
    assert client.get("/api/v1/releases", headers=org.admin).status_code == 200
    # The affected organization can see who suspended it.
    own_trail = client.get("/api/v1/audit-events", headers=org.admin).json()
    suspension = next(event for event in own_trail if event["action"] == "organization.suspended")
    assert suspension["actor_id"] == "admin@verideploy.local"

    own_org = client.get("/api/v1/auth/me", headers=platform).json()["tenant_id"]
    refused = client.patch(
        f"/api/v1/organizations/{own_org}", headers=platform, json={"status": "suspended"}
    )
    assert refused.status_code == 409
    assert client.patch(url, headers=org.admin, json={"status": "suspended"}).status_code == 403
    assert (
        client.patch(
            "/api/v1/organizations/unknown", headers=platform, json={"status": "suspended"}
        ).status_code
        == 404
    )


def test_teams_are_isolated_between_organizations(client, org):
    other = create_org(client, "globex")
    other.add_user("gina")
    foreign_team = other.add_team("payments", "Globex Payments")

    assert client.get(f"/api/v1/teams/{foreign_team['id']}", headers=org.admin).status_code == 404
    assert create_project(client, org.admin, "steal", foreign_team["id"]).status_code == 404
    foreign_user = client.post(
        f"/api/v1/teams/{org.teams['payments']['id']}/members",
        headers=org.admin,
        json={"user_id": other.users["gina"]["id"]},
    )
    assert foreign_user.status_code == 404
    assert (
        client.patch(
            f"/api/v1/users/{other.users['gina']['id']}",
            headers=org.admin,
            json={"is_active": False},
        ).status_code
        == 404
    )
    assert {team["slug"] for team in client.get("/api/v1/teams", headers=other.admin).json()} == {
        "payments"
    }
    assert client.get("/api/v1/projects", headers=other.admin).json() == []


def test_super_admin_accounts_are_protected_from_member_management(client):
    platform = login(client, "verideploy", "admin@verideploy.local", "VeriDeploy@Admin2026")
    users = client.get("/api/v1/users", headers=platform).json()
    super_admin_id = users[0]["id"]
    client.post(
        "/api/v1/users",
        headers=platform,
        json={
            "email": "ops@verideploy.local",
            "display_name": "Ops",
            "password": PASSWORD,
            "role": "tenant_admin",
        },
    )
    ops = login(client, "verideploy", "ops@verideploy.local")
    refused = client.patch(f"/api/v1/users/{super_admin_id}", headers=ops, json={"role": "viewer"})
    assert refused.status_code == 409
    assert refused.json()["detail"]["code"] == "platform_admin_protected"
    # An empty change is a no-op rather than an error.
    unchanged = client.patch(f"/api/v1/users/{super_admin_id}", headers=ops, json={})
    assert unchanged.status_code == 200
    assert unchanged.json()["role"] == "platform_admin"


def test_member_directory_is_readable_by_everyone_without_admin_fields(client, org):
    directory = client.get("/api/v1/users/directory", headers=org.headers["sam"])
    assert directory.status_code == 200
    entry = next(user for user in directory.json() if user["email"] == "priya@acme.test")
    assert set(entry) == {"id", "email", "display_name", "role", "is_active"}
    assert client.get("/api/v1/users", headers=org.headers["sam"]).status_code == 403
