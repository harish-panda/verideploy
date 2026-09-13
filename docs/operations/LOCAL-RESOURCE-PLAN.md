# Local Resource Plan

The Mac has 18 GB RAM and about 69 GiB available disk. Docker currently uses about 9.2 GB of images, so tools run in profiles rather than permanently.

## Profiles

- **Docs:** no services.
- **Core:** portal, API, worker, PostgreSQL and Redis. Target 3–4 GB RAM, 3–5 GB disk.
- **Security:** Core plus scanners as short-lived jobs. Target peak 5–7 GB RAM; cache 3–6 GB.
- **Delivery:** API/worker/PostgreSQL plus kind, Argo and workloads. Target 8–11 GB RAM, 8–15 GB disk.
- **Progressive delivery:** one Argo Rollouts controller plus two bounded two-replica examples. The application namespace quota is 1 GiB requested memory, 2 GiB memory limit, 1.5 CPU limit and 12 pods so a rollout surge cannot starve the control plane.
- **Observability:** Delivery plus OTel, Prometheus and Grafana. Target 11–14 GB RAM; short retention.
- **Full demo:** controlled 13–16 GB peak; close unrelated containers and start scanners on demand.

## Controls

Container memory/CPU limits, single-node kind, one replica by default, short Prometheus/log retention, bounded evidence fixtures, pinned images, named Compose profiles, documented cleanup and pre-demo disk checks. Keep at least 20 GiB free and avoid simultaneous image rebuilds plus full observability when possible.

## Cloud Position

Local infrastructure is authoritative for the semester demo. Terraform and cloud adapters remain optional extensions, preventing cost and credential risk.
