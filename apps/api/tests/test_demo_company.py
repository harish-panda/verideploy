import importlib.util
import random
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "deploy" / "scripts" / "seed_demo_company.py"
spec = importlib.util.spec_from_file_location("seed_demo_company", SCRIPT)
seed_demo_company = importlib.util.module_from_spec(spec)
spec.loader.exec_module(seed_demo_company)

SUPER = {"super_email": "admin@verideploy.local", "super_password": "VeriDeploy@Admin2026"}


def run_seed(client):
    return seed_demo_company.seed(
        client,
        **SUPER,
        history_minutes=30,
        runtime_lab=False,
        rng=random.Random(1),
        log=lambda *_: None,
    )


def test_seed_builds_a_complete_company(client):
    result = run_seed(client)
    admin = seed_demo_company.Session(
        client, "brightpath", "maya.chen@brightpath.test", seed_demo_company.DEMO_PASSWORD
    )

    users = admin.get("/users")
    assert {user["role"] for user in users} == {"tenant_admin", "approver", "developer", "viewer"}
    assert len(users) == len(seed_demo_company.MEMBERS)
    teams = admin.get("/teams")
    assert sorted(team["slug"] for team in teams) == [
        "ai-platform",
        "payments",
        "platform",
        "storefront",
    ]
    assert all(team["project_count"] >= 1 for team in teams)

    states = {
        key: admin.get(f"/releases/{release['id']}")["state"]
        for key, release in result.releases.items()
    }
    assert states["checkout-api@1.5.0"] == "approved"
    assert states["payment-gateway@2.4.0"] == "blocked"
    assert states["fraud-scoring@0.9.0"] == "warning"
    assert states["product-catalog@1.0.0"] == "evidence_pending"
    assert states["legacy-inventory-mcp@0.3.0"] == "blocked"
    assert states["support-assistant@2.0.0"] == "approved"

    storefront = admin.get(f"/releases/{result.releases['web-storefront@3.2.0']['id']}")
    assert storefront["rollouts"][0]["state"] == "awaiting_approval"
    checkout = admin.get(f"/releases/{result.releases['checkout-api@1.5.0']['id']}")
    assert checkout["rollouts"][0]["state"] == "promoted"
    assert checkout["rollouts"][0]["approved_by"] == "jordan.lee@brightpath.test"
    search = admin.get(f"/releases/{result.releases['search-service@5.1.0']['id']}")
    assert search["rollouts"][0]["state"] == "aborted"

    # Search Service is degraded right now: alerts are open and blame its newest release.
    alerts = admin.get("/monitoring/alerts", state="open")
    search_alerts = [a for a in alerts if a["workload_name"] == "Search Service"]
    assert search_alerts and all(a["rollback_recommended"] for a in search_alerts)
    assert {a["workload_name"] for a in alerts} == {"Search Service"}
    health = {item["workload"]["name"]: item for item in admin.get("/monitoring/services")}
    assert len(health) == sum(1 for s in seed_demo_company.SERVICES if s.traffic)

    # The auditor can read everything but change nothing.
    auditor = seed_demo_company.Session(
        client, "brightpath", "grace.okafor@brightpath.test", seed_demo_company.DEMO_PASSWORD
    )
    assert auditor.get("/audit-events/verify")["valid"] is True
    denied = client.post(
        "/api/v1/teams", headers=auditor.headers, json={"slug": "rogue", "name": "Rogue"}
    )
    assert denied.status_code == 403


def test_seed_refuses_an_existing_organization(client):
    run_seed(client)
    try:
        run_seed(client)
    except seed_demo_company.AlreadySeeded:
        pass
    else:
        raise AssertionError("a second seed must not duplicate the organization")


class _OneRound(Exception):
    pass


def test_live_mode_pushes_a_minute_for_every_monitored_service(client):
    run_seed(client)
    rounds = []

    def log(message):
        if "pushed" in message:
            rounds.append(message)
            raise _OneRound

    try:
        seed_demo_company.live(
            client,
            slug="brightpath",
            domain="brightpath.test",
            password=seed_demo_company.DEMO_PASSWORD,
            recover=True,
            log=log,
        )
    except _OneRound:
        pass
    monitored = sum(1 for service in seed_demo_company.SERVICES if service.traffic)
    assert rounds and f"pushed {monitored} points" in rounds[0]
