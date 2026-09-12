# Local Data and Presentation Backup

## Recommended Mode

Development and the presentation use the file-backed SQLite database at `.local/data/verideploy.db`. It runs outside Docker and persists across API restarts, container rebuilds, `docker compose down`, Docker image cleanup and Git operations. The `.local/` directory is ignored by Git because it may contain private tenant and evidence data.

PostgreSQL remains available through Compose for integration validation and later row-level-security tests. SQLite does not implement PostgreSQL RLS, so it cannot be the only database used for security verification.

## Check the Database

```bash
.venv/bin/python -m verideploy.db_admin info
```

## Create a Consistent Backup

Stop active write operations, then run:

```bash
.venv/bin/python -m verideploy.db_admin backup
```

The command uses SQLite's online backup API and writes a timestamped copy to `.local/backups/`. To create a named presentation checkpoint:

```bash
.venv/bin/python -m verideploy.db_admin backup \
  --output .local/backups/pre-presentation.db
```

Copy the named backup to an external drive or private cloud folder before the presentation. Do not commit it to Git.

## Restore

Stop the API first. Restoring replaces the current logical database contents:

```bash
.venv/bin/python -m verideploy.db_admin restore \
  .local/backups/pre-presentation.db
```

Immediately run `info`, start the API and verify the main demo records.

## Presentation Safety Checklist

1. Create and verify the final demo tenants and scenarios.
2. Stop writes and create `pre-presentation.db`.
3. Copy the backup outside the laptop repository.
4. Rehearse one restore before presentation day.
5. Keep a JSON evidence/demo fixture as a second recovery path.
6. Do not run Docker volume-pruning or delete `.local/` before the presentation.

## Schema Migrations

Back up before applying a new revision:

```bash
.venv/bin/python -m verideploy.db_admin backup
.venv/bin/alembic current
.venv/bin/alembic upgrade head
```

`upgrade` executes schema changes. `stamp` only records a revision and is safe solely after verifying an existing schema already matches that revision.

Revision `0002_evidence_revision` adds a monotonically increasing evidence version to each release and records that version on each decision. This prevents a retry from creating duplicate decisions and prevents a decision from silently remaining valid after its evidence changes.

Revision `0003_release_idempotency` stores tenant-scoped release request keys and fingerprints. These records are operational data and must remain in backups so a delayed CI retry cannot recreate an old operation after restore.

Revision `0004_background_jobs` stores durable evaluation-job state. A restored database therefore retains completed and failed job history; queued jobs require explicit recovery handling before a future external worker automatically resumes them.
