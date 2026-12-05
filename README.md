# DevOps CI/CD Platform

An automated pipeline that **tests, analyzes, packages and deploys** a Python web application to a Linux server.

The application shipped by the pipeline is **TaskFlow API**, a FastAPI + PostgreSQL REST API for managing projects and tasks.

## Architecture

```mermaid
flowchart TD
    dev[Developer push / PR] --> gh[GitHub Repository]
    gh --> ci[GitHub Actions — CI]
    ci --> lint[Ruff<br/>lint + format]
    ci --> test[Pytest<br/>+ PostgreSQL service<br/>+ migration check]
    test --> sonar[SonarQube<br/>quality gate]
    lint --> build[Docker build<br/>+ smoke test]
    test --> build
    build -->|main only| ghcr[(GitHub Container Registry)]
    ghcr --> cd[GitHub Actions — Deploy]
    cd -->|SSH| server[Linux server<br/>Docker Compose]
    server --> health{/health/ready}
    health -->|fail| rollback[Automatic rollback<br/>to previous tag]
```

| Stage | What happens | Where |
| --- | --- | --- |
| Supply chain | Actions pinned to full commit SHAs; Python dependencies hash-locked and installed from wheels only | all workflows, `Dockerfile` |
| Lint | `ruff check` + `ruff format --check` | `ci.yml` → `lint` |
| Test | Pytest against a real PostgreSQL service container; Alembic `upgrade → downgrade → upgrade` round-trip; coverage XML + JUnit report | `ci.yml` → `test` |
| Quality | SonarQube scan with coverage, waits for the quality gate | `ci.yml` → `sonarqube` |
| Package | Multi-stage Docker build, smoke test of the real image against PostgreSQL, push to GHCR tagged with the commit SHA and `latest` | `ci.yml` → `docker` |
| Deploy | After a green CI triggered by a push to `main` of this repository (never a fork): copy compose file + script over SSH, pull the image, restart, verify `/health/ready`, roll back on failure | `deploy.yml`, `scripts/deploy.sh` |

## The application

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/health` | Liveness (process up) |
| GET | `/health/ready` | Readiness (database reachable) — `503` otherwise |
| GET / POST | `/api/v1/projects` | List (search, pagination) / create |
| GET / PATCH / DELETE | `/api/v1/projects/{id}` | Read / partial update / delete (cascades to tasks) |
| GET | `/api/v1/projects/{id}/stats` | Tasks per status, overdue count, completion rate |
| GET / POST | `/api/v1/tasks` | List (filter by project, status, priority) / create |
| GET / PATCH / DELETE | `/api/v1/tasks/{id}` | Read / partial update / delete |

Interactive docs: `http://localhost:8010/docs` once the stack is running.

```
app/
  main.py              app factory, router registration
  core/config.py       settings from environment variables (pydantic-settings)
  db/session.py        SQLAlchemy engine, session, Base
  models/              Project, Task (+ status / priority enums)
  schemas/             Pydantic request / response models
  api/routes/          health, projects, tasks
alembic/               database migrations (applied automatically on container start)
tests/                 pytest suite (runs against PostgreSQL)
scripts/
  entrypoint.sh        runs migrations, then starts uvicorn
  deploy.sh            server-side deploy with health check and rollback
.github/workflows/
  ci.yml               lint → test → SonarQube → build / smoke test / push
  deploy.yml           SSH deployment after a successful CI run on main
Dockerfile             multi-stage, non-root user, built-in HEALTHCHECK
docker-compose.yml     local stack (API + PostgreSQL)
docker-compose.prod.yml  production stack (image from GHCR, DB not exposed)
docker-compose.sonar.yml optional self-hosted SonarQube
```

## Run locally

Requirements: Docker, Python 3.12.

```bash
cp .env.example .env             # then set POSTGRES_PASSWORD (and the same value in DATABASE_URL)
docker compose up -d --build     # API on http://localhost:8010, PostgreSQL on localhost:5440
curl localhost:8010/health/ready
```

Run the tests (needs the database container):

```bash
make install
make test        # starts PostgreSQL if needed, runs pytest with coverage
make lint
```

Ports can be changed with `API_PORT` / `POSTGRES_PORT` in `.env`.

### Dependencies

Direct dependencies are declared in `requirements.in` / `requirements-dev.in`. The `.txt` files are generated lock files with a SHA-256 hash for every package; CI, Docker and `make install` install them with `--require-hashes --only-binary :all:`, so a tampered package or a source build script can never run. After editing a `.in` file, run `make lock`.

## Environment variables & secrets

Application settings are read from the environment (see `.env.example`). `DATABASE_URL` has no default, so no credentials exist in the code. `.env` is git-ignored; real values only live on the server and in GitHub secrets. The CI database is a throwaway container with password-less `trust` auth, so the workflows contain no credentials either.

**GitHub repository → Settings → Secrets and variables → Actions**

| Name | Type | Used by | Purpose |
| --- | --- | --- | --- |
| `SONAR_TOKEN` | secret | CI | SonarQube / SonarQube Cloud token. Missing → the analysis is skipped with a notice. |
| `SONAR_HOST_URL` | variable | CI | Defaults to `https://sonarcloud.io`. |
| `SONAR_ORGANIZATION`, `SONAR_PROJECT_KEY` | variables | CI | Required for SonarQube Cloud. |
| `SSH_HOST`, `SSH_USER`, `SSH_PRIVATE_KEY` | secrets | Deploy | Server access. Missing → deployment is skipped with a notice. |
| `SSH_PORT` | secret | Deploy | Optional, defaults to 22. |
| `DEPLOY_DIR` | variable | Deploy | Optional, defaults to `/opt/taskflow`. |
| `PUBLIC_URL` | variable | Deploy | Optional, shown on the GitHub environment. |

`GITHUB_TOKEN` (automatic) is used to push the image to GHCR.

## Server setup (one time)

On an Ubuntu server with Docker installed:

```bash
sudo mkdir -p /opt/taskflow && sudo chown $USER /opt/taskflow
cd /opt/taskflow
nano .env                      # copy .env.example and set strong values
# If the GHCR package is private, log in once with a PAT that has read:packages:
echo <PAT> | docker login ghcr.io -u <github-user> --password-stdin
```

Then add the deploy secrets in GitHub. Every push to `main` that passes CI is deployed automatically; a manual deploy of any tag is available from **Actions → Deploy → Run workflow**.

The API binds to `127.0.0.1:8000` on the server — put Nginx or Caddy in front of it for HTTPS.
