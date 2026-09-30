# Demo Company: Brightpath Commerce

`deploy/scripts/seed_demo_company.py` fills a development API with a realistic company, so the
portal shows what VeriDeploy looks like in use: many teams, many services, and one central
place that governs them. Everything is created through the public API as real people would do
it, so the audit log, inbox, monitoring and compliance pages are all populated by genuine
actions. Brightpath Commerce is fictional.

## Run it

With the API running in development (`uvicorn … --reload` on port 8000):

```bash
.venv/bin/python -m verideploy.db_admin backup --output .local/backups/pre-demo-company.db
.venv/bin/python deploy/scripts/seed_demo_company.py            # about 6 seconds
.venv/bin/python deploy/scripts/seed_demo_company.py --live     # keep telemetry flowing
```

`--live` also works on its own after seeding. It pushes one minute of telemetry per service
every minute until you press Ctrl+C, signs in again before the one-hour session ends, and
skips a round rather than stopping when the API restarts. Search Service stays degraded;
`--live --recover` lets it recover, so its alerts resolve while you watch. Other options:
`--slug` for a second copy, `--password`, `--history-minutes`, `--no-runtime-lab`, `--base-url`
and `--super-email`/`--super-password` if the super admin's password was changed.

The script refuses to seed an organization that already exists. Restore the backup above to
remove the demo company.

## Sign in

Organization short name `brightpath`; every member's password is `Brightpath@Demo2026`.
These credentials are for local development only.

| Person | Email | Role | Job |
| --- | --- | --- | --- |
| Maya Chen | maya.chen@brightpath.test | tenant_admin | Head of Platform (org admin) |
| Jordan Lee | jordan.lee@brightpath.test | approver | Release manager |
| Sam Rivera | sam.rivera@brightpath.test | approver | Security lead |
| Arjun Mehta | arjun.mehta@brightpath.test | developer | Payments tech lead (maintainer) |
| Lena Fischer | lena.fischer@brightpath.test | developer | Payments engineer |
| Diego Alvarez | diego.alvarez@brightpath.test | developer | Storefront tech lead (maintainer) |
| Aisha Khan | aisha.khan@brightpath.test | developer | Storefront engineer |
| Kenji Watanabe | kenji.watanabe@brightpath.test | developer | AI platform lead (maintainer) |
| Olivia Brown | olivia.brown@brightpath.test | developer | AI engineer |
| Noah Williams | noah.williams@brightpath.test | developer | SRE lead (maintainer) |
| Grace Okafor | grace.okafor@brightpath.test | viewer | Compliance auditor |
| Ravi Iyer | ravi.iyer@brightpath.test | viewer | VP Engineering |

## What is in it

| Team | Service | Type | Story |
| --- | --- | --- | --- |
| Payments | Checkout API | application | 1.4.0 and 1.5.0 promoted by canary; 1.5.0 needed manual approval, given by Jordan Lee (not its author). A latency incident about six hours ago shows in the 24-hour chart |
| Payments | Payment Gateway | application | 2.3.0 running; 2.4.0 **blocked** (critical CVE, leaked payment key, unsigned image) and under **legal hold** |
| Payments | Fraud Scoring | application | 0.8.0 running; 0.9.0 **warning** (two high CVEs), so it cannot deploy |
| Storefront | Web Storefront | application (public) | 3.1.0 running; 3.2.0 blue-green **awaiting approval** in the inbox |
| Storefront | Search Service | application | 5.0.0 running; the 5.1.0 canary was **aborted** by bad metrics, and the service goes **down** right after that deploy, opening alerts that recommend a rollback |
| Storefront | Product Catalog | application | 1.0.0 **waiting for scans** (only SBOM and vulnerability scan uploaded) |
| AI Platform | Support Assistant Agent | ai_agent | 2.0.0 approved and promoted; its refund tool requires human approval |
| AI Platform | Order Lookup MCP | mcp_server | 1.2.0 approved and running; OAuth with audience and issuer checks |
| AI Platform | Legacy Inventory MCP | mcp_server | 0.3.0 **blocked** by the MCP rules: token passthrough, no audience check, unguarded write tool |
| Platform & SRE | Notification Service | application | 4.2.0 running; a short error spike about 14 hours ago |

Every running service has 24 hours of per-minute telemetry (traffic following a daily cycle,
latency, errors, probes, CPU and memory) and its own objectives. The runtime lab (the real
API, agent and MCP processes on ports 8000 to 8002) is registered too, so three services show
live scraped metrics. Monitoring data older than 24 hours cannot be pushed, so no longer history
is shown.

## A tour that shows each role

Every person also gets a guided tour inside the portal (the help button in the top bar),
which lists what their role can and cannot do. Signing in as a few of the people below and taking
it shows how the tour changes with the role.


1. **Maya (admin)**: Overview, Inbox (3 items), Monitoring (Search Service down), Teams,
   Members, Compliance, Audit log (verify the hash chain).
2. **Aisha (Storefront developer)**: she wrote Web Storefront 3.2.0 but cannot promote it; the
   inbox says why. Open Search Service and see the rollback recommendation.
3. **Jordan (approver)**: approve Web Storefront from the inbox; the separation of duties is
   recorded in the audit log.
4. **Arjun (Payments developer)**: open Payment Gateway 2.4.0 and read each failed rule with its
   fix; open a Storefront service and see that another team's services are read-only.
5. **Grace (auditor)**: read everything, export the audit log, download the evidence bundle of
   the held release; she cannot change anything.
6. **Runtime lab**: ask the agent "What needs attention?"; it answers from the same live data.
