"""Seed a complete demo company into a running VeriDeploy API.

It creates the fictional organization "Brightpath Commerce" through the public API, exactly as
real people would: a super admin creates the organization, its admin adds members and teams,
and each team's developers register their own services and ship releases. The result:

- 12 members covering every organization role, in 4 teams with maintainers and members
- 10 services (applications, AI agents and MCP servers) with release histories that show
  every outcome: approved, warning, blocked, awaiting evidence, awaiting manual approval,
  promoted, and a canary aborted by bad runtime metrics
- 24 hours of per-minute monitoring history, with a resolved incident on Checkout API and a
  live one on Search Service that has opened alerts recommending a rollback
- the runtime lab (the real API, agent and MCP processes) registered for live scraping
- a legal hold on a blocked release, and a full audit trail from all the above

    .venv/bin/python deploy/scripts/seed_demo_company.py
    .venv/bin/python deploy/scripts/seed_demo_company.py --live   # then keep traffic flowing

Run it against a development API (the default super admin credentials only exist there). If
the organization already exists, --live skips seeding and resumes the live traffic; use --slug
for a second copy. See docs/operations/DEMO-COMPANY.md.
"""

import argparse
import hashlib
import math
import random
import sys
import time
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import httpx

ORG_NAME = "Brightpath Commerce"
ORG_SLUG = "brightpath"
DEMO_PASSWORD = "Brightpath@Demo2026"
EMAIL_DOMAIN = "brightpath.test"
TELEMETRY_SOURCE = "brightpath-telemetry"
ZERO_DIGEST = f"sha256:{'0' * 64}"
# Sessions last an hour; live mode signs in again after 45 minutes.
SESSION_REFRESH_SECONDS = 45 * 60


@dataclass(frozen=True)
class Member:
    key: str
    name: str
    local_part: str
    role: str
    title: str

    def email(self, domain: str) -> str:
        return f"{self.local_part}@{domain}"


# The first member is the organization admin created together with the organization.
MEMBERS = [
    Member("admin", "Maya Chen", "maya.chen", "tenant_admin", "Head of Platform (org admin)"),
    Member("release-mgr", "Jordan Lee", "jordan.lee", "approver", "Release manager"),
    Member("security", "Sam Rivera", "sam.rivera", "approver", "Security lead"),
    Member("pay-lead", "Arjun Mehta", "arjun.mehta", "developer", "Payments tech lead"),
    Member("pay-dev", "Lena Fischer", "lena.fischer", "developer", "Payments engineer"),
    Member("store-lead", "Diego Alvarez", "diego.alvarez", "developer", "Storefront tech lead"),
    Member("store-dev", "Aisha Khan", "aisha.khan", "developer", "Storefront engineer"),
    Member("ai-lead", "Kenji Watanabe", "kenji.watanabe", "developer", "AI platform lead"),
    Member("ai-dev", "Olivia Brown", "olivia.brown", "developer", "AI engineer"),
    Member("sre-lead", "Noah Williams", "noah.williams", "developer", "SRE lead"),
    Member("auditor", "Grace Okafor", "grace.okafor", "viewer", "Compliance auditor"),
    Member("exec", "Ravi Iyer", "ravi.iyer", "viewer", "VP Engineering"),
]


@dataclass(frozen=True)
class Team:
    slug: str
    name: str
    description: str
    maintainers: tuple[str, ...]
    members: tuple[str, ...] = ()


TEAMS = [
    Team(
        "payments",
        "Payments",
        "Checkout, payment processing and fraud.",
        ("pay-lead",),
        ("pay-dev",),
    ),
    Team(
        "storefront",
        "Storefront",
        "Web shop, search and product catalog.",
        ("store-lead",),
        ("store-dev",),
    ),
    Team(
        "ai-platform",
        "AI Platform",
        "Support agents and MCP tool servers.",
        ("ai-lead",),
        ("ai-dev",),
    ),
    Team("platform", "Platform & SRE", "Shared infrastructure and messaging.", ("sre-lead",)),
]


@dataclass(frozen=True)
class Deploy:
    strategy: str = "rolling"  # rolling, canary or blue_green
    healthy: bool = True  # the canary analysis result
    manual: bool = False  # progressive rollouts that wait for an approver
    approve_by: str | None = None  # the approver who promotes it; None leaves it waiting


@dataclass(frozen=True)
class Release:
    version: str
    author: str
    evidence: str = "clean"  # clean, high (warning), critical (blocked) or partial (pending)
    deploy: Deploy | None = None


@dataclass(frozen=True)
class Traffic:
    """The shape of a service's per-minute telemetry."""

    requests_per_minute: int
    p95_ms: float
    error_rate: float
    cpu_percent: float
    memory_mb: float
    # (start, end) in minutes before now, when the service misbehaved.
    incidents: tuple[tuple[int, int], ...] = ()
    slo_p95_ms: int = 500
    slo_error_rate: float = 1.0


@dataclass(frozen=True)
class Service:
    slug: str
    name: str
    team: str
    workload_type: str
    profile: dict
    releases: tuple[Release, ...]
    traffic: Traffic | None = None
    description: str = ""


def app_profile(**overrides) -> dict:
    return {"environment": "production", "service_account": "brightpath-app", **overrides}


def tool(name, purpose, access, scopes, approval=False) -> dict:
    return {
        "name": name,
        "purpose": purpose,
        "access": access,
        "scopes": scopes,
        "requires_human_approval": approval,
    }


SUPPORT_AGENT = {
    "model_provider": "OpenAI-compatible",
    "model_id": "support-reasoning-model",
    "capabilities": ["order-status", "refund-triage", "faq-answers"],
    "tools": [
        tool("lookup_order", "Read an order and its shipping state", "read", ["orders:read"]),
        tool("issue_refund", "Refund a customer order", "write", ["refunds:write"], approval=True),
    ],
    "network_egress": ["llm.brightpath.test"],
    "secret_refs": ["secret://support-agent/model-api-key"],
    "data_classification": "confidential",
    "memory": "session",
    "memory_retention_days": 1,
    "telemetry_enabled": True,
}

ORDER_MCP = {
    "transport": "streamable_http",
    "endpoint": "https://mcp.brightpath.test/orders/mcp",
    "tools": [
        tool("get_order", "Return one order for the signed-in user", "read", ["orders:read"])
    ],
    "resource_scopes": ["orders:read"],
    "secret_refs": ["secret://order-mcp/oauth-client"],
    "auth_method": "oauth2",
    "audience_validation": True,
    "issuer_validation": True,
    "token_passthrough": False,
    "user_consent_required": True,
    "task_context_binding": True,
}

# An older MCP server that forwards callers' tokens and skips audience checks: every release is
# blocked by the MCP workload rules, whatever its scans say.
LEGACY_MCP = {
    **ORDER_MCP,
    "endpoint": "https://mcp.brightpath.test/inventory/mcp",
    "tools": [
        tool("adjust_stock", "Change warehouse stock levels", "write", ["inventory:write"]),
    ],
    "resource_scopes": ["inventory:write"],
    "secret_refs": ["secret://inventory-mcp/oauth-client"],
    "audience_validation": False,
    "token_passthrough": True,
}

SERVICES = [
    Service(
        "checkout-api",
        "Checkout API",
        "payments",
        "application",
        app_profile(),
        (
            Release("1.4.0", "pay-dev", deploy=Deploy("canary")),
            Release(
                "1.5.0", "pay-dev", deploy=Deploy("canary", manual=True, approve_by="release-mgr")
            ),
        ),
        Traffic(420, 140, 0.002, 34, 380, incidents=((365, 340),)),
        "Cart checkout and order placement.",
    ),
    Service(
        "payment-gateway",
        "Payment Gateway",
        "payments",
        "application",
        app_profile(),
        (
            Release("2.3.0", "pay-lead", deploy=Deploy("rolling")),
            Release("2.4.0", "pay-dev", evidence="critical"),
        ),
        Traffic(260, 210, 0.001, 28, 300, slo_p95_ms=400),
        "Card authorization and capture.",
    ),
    Service(
        "fraud-scoring",
        "Fraud Scoring",
        "payments",
        "application",
        app_profile(),
        (
            Release("0.8.0", "pay-lead", deploy=Deploy("rolling")),
            Release("0.9.0", "pay-lead", evidence="high"),
        ),
        Traffic(180, 320, 0.003, 55, 900, slo_p95_ms=600),
        "Risk scores for every payment.",
    ),
    Service(
        "web-storefront",
        "Web Storefront",
        "storefront",
        "application",
        app_profile(public_access=True),
        (
            Release("3.1.0", "store-lead", deploy=Deploy("rolling")),
            Release("3.2.0", "store-dev", deploy=Deploy("blue_green", manual=True)),
        ),
        Traffic(900, 180, 0.004, 41, 512),
        "The public web shop.",
    ),
    Service(
        "search-service",
        "Search Service",
        "storefront",
        "application",
        app_profile(),
        (
            Release("5.0.0", "store-lead", deploy=Deploy("rolling")),
            Release("5.1.0", "store-dev", deploy=Deploy("canary", healthy=False)),
        ),
        # Deployments cannot be backdated, so the incident starts in the minute of the 5.1.0
        # deploy; --live keeps it going. Earlier bad minutes would predate the deploy.
        Traffic(600, 150, 0.002, 38, 640, incidents=((0, 0),)),
        "Product search and suggestions.",
    ),
    Service(
        "product-catalog",
        "Product Catalog",
        "storefront",
        "application",
        app_profile(),
        (Release("1.0.0", "store-dev", evidence="partial"),),
        None,
        "New service being onboarded; its scans are still arriving.",
    ),
    Service(
        "support-assistant",
        "Support Assistant Agent",
        "ai-platform",
        "ai_agent",
        SUPPORT_AGENT,
        (Release("2.0.0", "ai-dev", deploy=Deploy("canary")),),
        Traffic(40, 1800, 0.005, 22, 700, slo_p95_ms=3000, slo_error_rate=2.0),
        "Customer support agent; refunds need human approval.",
    ),
    Service(
        "order-lookup-mcp",
        "Order Lookup MCP",
        "ai-platform",
        "mcp_server",
        ORDER_MCP,
        (Release("1.2.0", "ai-lead", deploy=Deploy("rolling")),),
        Traffic(120, 90, 0.001, 12, 180),
        "Read-only order tools for agents, with OAuth.",
    ),
    Service(
        "legacy-inventory-mcp",
        "Legacy Inventory MCP",
        "ai-platform",
        "mcp_server",
        LEGACY_MCP,
        (Release("0.3.0", "ai-dev"),),
        None,
        "Old MCP server that passes tokens through; blocked until it is fixed.",
    ),
    Service(
        "notification-service",
        "Notification Service",
        "platform",
        "application",
        app_profile(),
        (Release("4.2.0", "sre-lead", deploy=Deploy("rolling")),),
        Traffic(300, 60, 0.0005, 18, 256, incidents=((850, 838),)),
        "Email, SMS and push notifications.",
    ),
]

COMPONENTS = [
    ("fastapi", "0.115.6"),
    ("pydantic", "2.10.4"),
    ("sqlalchemy", "2.0.36"),
    ("httpx", "0.28.1"),
    ("uvicorn", "0.34.0"),
    ("openssl", "3.0.15"),
    ("zlib", "1.3.1"),
    ("urllib3", "2.3.0"),
    ("certifi", "2024.12.14"),
    ("idna", "3.10"),
    ("anyio", "4.7.0"),
    ("starlette", "0.41.3"),
    ("typing-extensions", "4.12.2"),
    ("h11", "0.14.0"),
]


class SeedError(RuntimeError):
    pass


class AlreadySeeded(SeedError):
    pass


def check(response: httpx.Response, action: str) -> dict | list:
    if response.status_code >= 400:
        try:
            detail = response.json().get("detail", response.text)
        except ValueError:
            detail = response.text
        raise SeedError(f"{action} failed with HTTP {response.status_code}: {detail}")
    return response.json() if response.content else {}


class Session:
    """One signed-in person."""

    def __init__(self, client: httpx.Client, org: str, email: str, password: str):
        self.client = client
        self.email = email
        response = client.post(
            "/api/v1/auth/login",
            json={"tenant_slug": org, "email": email, "password": password},
        )
        token = check(response, f"sign-in as {email}")["access_token"]
        self.headers = {"Authorization": f"Bearer {token}"}

    def get(self, path: str, **params):
        return check(
            self.client.get(f"/api/v1{path}", headers=self.headers, params=params), f"GET {path}"
        )

    def post(self, path: str, body: dict | None = None, **headers):
        response = self.client.post(
            f"/api/v1{path}", headers={**self.headers, **headers}, json=body
        )
        return check(response, f"POST {path}")

    def send(self, method: str, path: str, body: dict):
        response = self.client.request(method, f"/api/v1{path}", headers=self.headers, json=body)
        return check(response, f"{method} {path}")


def hex_of(text: str, length: int) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:length]


def upload_evidence(actor: Session, release: dict, kind: str, rng: random.Random) -> None:
    release_id, digest = release["id"], release["artifact_digest"]
    image = f"ghcr.io/brightpath/{release['id'][:8]}"
    components = rng.sample(COMPONENTS, 10)
    actor.post(
        f"/releases/{release_id}/evidence/sbom",
        {
            "subject_digest": digest,
            "report": {
                "bomFormat": "CycloneDX",
                "specVersion": "1.6",
                "metadata": {
                    "tools": {
                        "components": [{"type": "application", "name": "syft", "version": "1.20.0"}]
                    }
                },
                "components": [
                    {"type": "library", "name": name, "version": version}
                    for name, version in components
                ],
            },
        },
    )
    vulnerabilities = []
    if kind in {"critical", "high"}:
        vulnerabilities += [
            {
                "VulnerabilityID": f"CVE-2026-DEMO-{2001 + index}",
                "PkgName": "urllib3",
                "InstalledVersion": "2.3.0",
                "FixedVersion": "2.3.1",
                "Severity": "HIGH",
            }
            for index in range(2)
        ]
    if kind == "critical":
        vulnerabilities.append(
            {
                "VulnerabilityID": "CVE-2026-DEMO-1001",
                "PkgName": "openssl",
                "InstalledVersion": "3.0.15",
                "FixedVersion": "3.0.16",
                "Severity": "CRITICAL",
            }
        )
    actor.post(
        f"/releases/{release_id}/evidence/vulnerabilities",
        {
            "subject_digest": digest,
            "tool_version": "0.69.1",
            "report": {
                "SchemaVersion": 2,
                "ArtifactName": image,
                "ArtifactType": "container_image",
                "Results": [{"Target": image, "Vulnerabilities": vulnerabilities}],
            },
        },
    )
    if kind == "partial":
        return  # secrets, signature and provenance have not arrived yet
    blocked = kind == "critical"
    actor.post(
        f"/releases/{release_id}/evidence/secrets",
        {
            "subject_digest": digest,
            "tool_version": "8.30.0",
            "report": [
                {
                    "RuleID": "stripe-access-token",
                    "Description": "Payment provider key",
                    "File": "config/settings.py",
                    "StartLine": 42,
                }
            ]
            if blocked
            else [],
        },
    )
    actor.post(
        f"/releases/{release_id}/evidence/signature",
        {
            "subject_digest": digest,
            "tool_version": "2.6.1",
            "verified": not blocked,
            "failure_reason": "no_matching_signature" if blocked else None,
            "report": []
            if blocked
            else [
                {
                    "critical": {
                        "identity": {"docker-reference": image},
                        "image": {"docker-manifest-digest": digest},
                        "type": "cosign container image signature",
                    },
                    "optional": {
                        "Issuer": "https://token.actions.githubusercontent.com",
                        "Subject": "https://github.com/brightpath/ci/.github/workflows/"
                        "build.yml@refs/heads/main",
                    },
                }
            ],
        },
    )
    actor.post(
        f"/releases/{release_id}/evidence/provenance",
        {
            "subject_digest": digest,
            "tool_version": "2.6.1",
            "verified": True,
            "report": {
                "_type": "https://in-toto.io/Statement/v1",
                "subject": [{"name": image, "digest": {"sha256": digest[7:]}}],
                "predicateType": "https://slsa.dev/provenance/v1",
                "predicate": {
                    "buildDefinition": {
                        "buildType": "https://actions.github.io/buildtypes/workflow/v1"
                    },
                    "runDetails": {"builder": {"id": "https://github.com/actions/runner"}},
                },
            },
        },
    )


def deploy(
    actor: Session, release: dict, plan: Deploy, stable_digest: str, approvers: dict[str, Session]
) -> dict:
    deployment = actor.post(
        f"/releases/{release['id']}/deployments",
        {"environment": "production", "strategy": plan.strategy, "replicas": 2},
    )
    actor.post(f"/deployments/{deployment['id']}/sync")
    digest = deployment["desired_digest"]
    actor.post(
        f"/deployments/{deployment['id']}/verify",
        {
            "observed_digest": digest,
            "checks": [
                {
                    "check_name": "rollout_complete",
                    "status": "pass",
                    "observed_value": "2/2",
                    "expected_value": "2/2",
                },
                {
                    "check_name": "readiness",
                    "status": "pass",
                    "observed_value": "ready",
                    "expected_value": "ready",
                },
                {
                    "check_name": "image_digest",
                    "status": "pass",
                    "observed_value": digest,
                    "expected_value": digest,
                },
                {
                    "check_name": "telemetry",
                    "status": "pass",
                    "observed_value": "scrape_ok",
                    "expected_value": "scrape_ok",
                },
            ],
        },
    )
    if plan.strategy == "rolling":
        return deployment
    rollout = actor.post(
        f"/deployments/{deployment['id']}/rollouts",
        {
            "stable_digest": stable_digest,
            "auto_promote": not plan.manual,
            "requires_manual_approval": plan.manual,
            "thresholds": {
                "max_error_rate_percent": 1,
                "max_p95_latency_ms": 500,
                "min_availability_percent": 99,
                "min_sample_count": 100,
            },
        },
    )
    actor.post(
        f"/rollouts/{rollout['id']}/analyses",
        {
            "source": "prometheus",
            "error_rate_percent": 0.2 if plan.healthy else 7.5,
            "p95_latency_ms": 170 if plan.healthy else 1400,
            "availability_percent": 99.95 if plan.healthy else 92.5,
            "sample_count": 600 if plan.healthy else 240,
        },
    )
    if plan.approve_by:
        approvers[plan.approve_by].post(
            f"/rollouts/{rollout['id']}/approve",
            {"reason": "Canary healthy for the full bake time; approved for production."},
        )
    return deployment


def ship(
    actor: Session,
    workload_id: str,
    service: Service,
    spec: Release,
    stable_digest: str,
    approvers: dict[str, Session],
    rng: random.Random,
) -> dict:
    seed = f"{service.slug}@{spec.version}"
    release = actor.post(
        "/releases",
        {
            "workload_id": workload_id,
            "commit_sha": hex_of(f"commit:{seed}", 40),
            "artifact_digest": f"sha256:{hex_of(f'image:{seed}', 64)}",
        },
        **{"Idempotency-Key": str(uuid.uuid4())},
    )
    upload_evidence(actor, release, spec.evidence, rng)
    if spec.evidence != "partial":
        actor.post(f"/releases/{release['id']}/evaluate")
    if spec.deploy is not None:
        deploy(actor, release, spec.deploy, stable_digest, approvers)
    return release


# ---------- Telemetry ----------


def minute_point(
    traffic: Traffic,
    at: datetime,
    minutes_ago: int,
    rng: random.Random,
    degraded: bool | None = None,
) -> dict:
    """One minute of telemetry with a daily traffic cycle and the service's incidents."""
    if degraded is None:
        degraded = any(end <= minutes_ago <= start for start, end in traffic.incidents)
    hour = at.hour + at.minute / 60
    daily = 0.6 + 0.4 * math.sin((hour - 9) / 24 * 2 * math.pi)  # busiest mid-afternoon
    requests = max(1, round(traffic.requests_per_minute * daily * rng.uniform(0.9, 1.1)))
    error_rate = 0.07 if degraded else traffic.error_rate
    expected = requests * error_rate
    errors = min(requests, int(expected) + (1 if rng.random() < expected % 1 else 0))
    p95 = traffic.p95_ms * (8 if degraded else 1)
    median = p95 / 1.93  # a log-normal spread with sigma 0.4 puts p95 at about 1.93x median
    samples = [round(rng.lognormvariate(math.log(median), 0.4), 1) for _ in range(30)]
    return {
        "at": at.isoformat(),
        "request_count": requests,
        "error_count": errors,
        "latency_samples_ms": samples,
        "probe_count": 2,
        "probe_failures": 1 if degraded else 0,
        "probe_latency_ms": round(rng.uniform(4, 12) * (20 if degraded else 1), 1),
        "cpu_percent": round(
            traffic.cpu_percent * daily * rng.uniform(0.9, 1.1) * (2.2 if degraded else 1), 1
        ),
        "memory_mb": round(
            traffic.memory_mb * rng.uniform(0.97, 1.03) * (1.3 if degraded else 1), 1
        ),
    }


def backfill(
    admin: Session, workload_id: str, traffic: Traffic, minutes: int, rng: random.Random
) -> list[dict]:
    now = datetime.now(UTC).replace(second=0, microsecond=0)
    points = [
        minute_point(traffic, now - timedelta(minutes=ago), ago, rng)
        for ago in range(minutes - 1, -1, -1)
    ]
    opened: list[dict] = []
    for start in range(0, len(points), 240):
        result = admin.post(
            f"/workloads/{workload_id}/metrics",
            {"source": TELEMETRY_SOURCE, "points": points[start : start + 240]},
        )
        opened += result["opened_alerts"]
    return opened


# ---------- Seeding ----------


@dataclass
class SeedResult:
    slug: str
    domain: str
    password: str
    workloads: dict[str, str] = field(default_factory=dict)  # service slug -> workload id
    releases: dict[str, dict] = field(default_factory=dict)  # "slug@version" -> release
    alerts: list[dict] = field(default_factory=list)


def find_organization(platform: Session, slug: str) -> dict | None:
    return next((org for org in platform.get("/organizations") if org["slug"] == slug), None)


def seed(
    client: httpx.Client,
    *,
    super_email: str,
    super_password: str,
    slug: str = ORG_SLUG,
    name: str = ORG_NAME,
    password: str = DEMO_PASSWORD,
    history_minutes: int = 1440,
    runtime_lab: bool = True,
    rng: random.Random | None = None,
    log=print,
) -> SeedResult:
    rng = rng or random.Random(2026)
    domain = EMAIL_DOMAIN if slug == ORG_SLUG else f"{slug}.test"
    result = SeedResult(slug, domain, password)

    platform = Session(client, "verideploy", super_email, super_password)
    if find_organization(platform, slug) is not None:
        raise AlreadySeeded(f"Organization '{slug}' already exists.")
    admin_member = MEMBERS[0]
    platform.post(
        "/organizations",
        {
            "name": name,
            "slug": slug,
            "admin_name": admin_member.name,
            "admin_email": admin_member.email(domain),
            "admin_password": password,
        },
    )
    log(f"Created organization {name} ({slug})")

    admin = Session(client, slug, admin_member.email(domain), password)
    user_ids = {}
    for member in MEMBERS[1:]:
        user = admin.post(
            "/users",
            {
                "email": member.email(domain),
                "display_name": member.name,
                "password": password,
                "role": member.role,
            },
        )
        user_ids[member.key] = user["id"]
    log(f"Added {len(MEMBERS)} members")

    team_ids = {}
    for team in TEAMS:
        created = admin.post(
            "/teams", {"slug": team.slug, "name": team.name, "description": team.description}
        )
        team_ids[team.slug] = created["id"]
        for key in team.maintainers + team.members:
            admin.post(
                f"/teams/{created['id']}/members",
                {
                    "user_id": user_ids[key],
                    "team_role": "maintainer" if key in team.maintainers else "member",
                },
            )
    log(f"Created {len(TEAMS)} teams")

    by_key = {member.key: member for member in MEMBERS}
    sessions = {"admin": admin}

    def session_for(key: str) -> Session:
        if key not in sessions:
            sessions[key] = Session(client, slug, by_key[key].email(domain), password)
        return sessions[key]

    approvers = {key: session_for(key) for key in ("release-mgr", "security")}
    for service in SERVICES:
        team = next(team for team in TEAMS if team.slug == service.team)
        lead = session_for(team.maintainers[0])
        project = lead.post(
            "/projects",
            {
                "slug": service.slug,
                "name": service.name,
                "team_id": team_ids[service.team],
                "repository_url": f"https://git.brightpath.test/{service.team}/{service.slug}",
            },
        )
        workload = lead.post(
            "/workloads",
            {
                "project_id": project["id"],
                "name": service.name,
                "workload_type": service.workload_type,
                "profile": service.profile,
            },
        )
        result.workloads[service.slug] = workload["id"]
        stable = ZERO_DIGEST
        for spec in service.releases:
            release = ship(
                session_for(spec.author), workload["id"], service, spec, stable, approvers, rng
            )
            result.releases[f"{service.slug}@{spec.version}"] = release
            if spec.deploy is not None and spec.deploy.healthy:
                stable = release["artifact_digest"]
        log(f"  {team.name:<15} {service.name:<24} {len(service.releases)} release(s)")

    blocked = result.releases["payment-gateway@2.4.0"]
    admin.send(
        "PUT",
        f"/releases/{blocked['id']}/legal-hold",
        {"hold": True, "reason": "Leaked payment key under security review SEC-2026-114."},
    )

    for service in SERVICES:
        if service.traffic is None:
            continue
        workload_id = result.workloads[service.slug]
        admin.send(
            "PUT",
            f"/workloads/{workload_id}/monitor",
            {
                "health_url": None,
                "metrics_url": None,
                "enabled": True,
                "slo_availability_percent": 99.5,
                "slo_p95_latency_ms": service.traffic.slo_p95_ms,
                "slo_error_rate_percent": service.traffic.slo_error_rate,
            },
        )
        result.alerts += backfill(admin, workload_id, service.traffic, history_minutes, rng)
    log(f"Pushed {history_minutes} minutes of telemetry; {len(result.alerts)} alert(s) open")

    if runtime_lab:
        try:
            admin.post("/monitoring/runtime-lab")
            log("Registered the runtime lab (real API, agent and MCP processes)")
        except SeedError as error:
            log(f"Runtime lab not registered: {error}")
    return result


def live(
    client: httpx.Client,
    *,
    slug: str,
    domain: str,
    password: str,
    recover: bool,
    interval: float = 60.0,
    rng: random.Random | None = None,
    log=print,
) -> None:
    """Push one minute of telemetry per service every interval, until interrupted.

    Sessions last an hour, so it signs in again well before expiry, and a failed round (the API
    restarting, say) is logged and retried on the next interval instead of ending the loop.
    """
    rng = rng or random.Random()
    email = MEMBERS[0].email(domain)
    admin = Session(client, slug, email, password)
    signed_in = time.monotonic()
    workloads = {item["name"]: item["id"] for item in admin.get("/workloads")}
    targets = [(s, workloads[s.name]) for s in SERVICES if s.traffic and s.name in workloads]
    log(f"Live traffic for {len(targets)} services every {interval:.0f}s (Ctrl+C to stop)")
    while True:
        at = datetime.now(UTC).replace(microsecond=0)
        try:
            if time.monotonic() - signed_in > SESSION_REFRESH_SECONDS:
                admin = Session(client, slug, email, password)
                signed_in = time.monotonic()
            opened = 0
            for service, workload_id in targets:
                degraded = service.slug == "search-service" and not recover
                point = minute_point(service.traffic, at, 0, rng, degraded=degraded)
                response = admin.post(
                    f"/workloads/{workload_id}/metrics",
                    {"source": TELEMETRY_SOURCE, "points": [point]},
                )
                opened += len(response["opened_alerts"])
            state = "healthy" if recover else "degraded"
            log(
                f"{at:%H:%M:%S} pushed {len(targets)} points; search {state}; {opened} new alert(s)"
            )
        except (SeedError, httpx.HTTPError) as error:
            log(f"{at:%H:%M:%S} round skipped: {error}")
            signed_in = float("-inf")  # sign in again next round, in case the session expired
        time.sleep(interval)


def print_credentials(result: SeedResult, portal: str) -> None:
    print(
        f"\nOrganization: {ORG_NAME if result.slug == ORG_SLUG else result.slug}"
        f"   short name: {result.slug}   password for everyone: {result.password}\n"
    )
    print(f"{'Name':<16} {'Email':<32} {'Role':<13} Job")
    for member in MEMBERS:
        print(
            f"{member.name:<16} {member.email(result.domain):<32} {member.role:<13} {member.title}"
        )
    print(f"\nSign in at {portal} with the short name, an email and the password.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--portal-url", default="http://localhost:5173")
    parser.add_argument("--super-email", default="admin@verideploy.local")
    parser.add_argument("--super-password", default="VeriDeploy@Admin2026")
    parser.add_argument("--slug", default=ORG_SLUG, help="organization short name")
    parser.add_argument("--password", default=DEMO_PASSWORD, help="password for every member")
    parser.add_argument(
        "--history-minutes",
        type=int,
        default=1440,
        help="minutes of telemetry history, at most 1440",
    )
    parser.add_argument(
        "--no-runtime-lab",
        action="store_true",
        help="do not register the real API, agent and MCP processes",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="after seeding, keep pushing one minute of telemetry per minute",
    )
    parser.add_argument(
        "--recover",
        action="store_true",
        help="in --live mode, let Search Service recover so its alerts resolve",
    )
    args = parser.parse_args()
    domain = EMAIL_DOMAIN if args.slug == ORG_SLUG else f"{args.slug}.test"

    with httpx.Client(base_url=args.base_url, timeout=60) as client:
        try:
            result = seed(
                client,
                super_email=args.super_email,
                super_password=args.super_password,
                slug=args.slug,
                password=args.password,
                history_minutes=min(max(args.history_minutes, 1), 1440),
                runtime_lab=not args.no_runtime_lab,
            )
            print_credentials(result, args.portal_url)
        except AlreadySeeded as error:
            if not args.live:
                print(f"{error} Use --live to resume its traffic, or --slug for another copy.")
                return 1
            print(f"{error} Resuming live traffic.")
        except (SeedError, httpx.HTTPError) as error:
            print(f"Seeding stopped: {error}", file=sys.stderr)
            return 1
        if args.live:
            try:
                live(
                    client,
                    slug=args.slug,
                    domain=domain,
                    password=args.password,
                    recover=args.recover,
                )
            except KeyboardInterrupt:
                print("\nStopped live traffic.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
