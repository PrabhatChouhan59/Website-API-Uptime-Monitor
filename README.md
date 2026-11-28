# Website & API Uptime Monitor

A small uptime monitoring application built with **FastAPI, PostgreSQL, SQLAlchemy, APScheduler, httpx, Docker, Nginx, and GitHub Actions**.

The application lets you register websites or API health endpoints, checks them on a schedule, records the result and response time, and shows the current state in a simple dashboard. When a monitor changes between `UP` and `DOWN`, the worker can send an alert to Slack and/or Telegram.

This is a learning and portfolio project. The code is intentionally kept straightforward so a junior developer can follow the API routes, database models, scheduled worker, and deployment flow.

## Features

- Add, list, update, pause, resume, and delete monitors.
- Configure a check interval between 30 seconds and 60 minutes.
- Send asynchronous HTTP requests with `httpx`.
- Treat HTTP status codes below 400 as `UP`; status codes 400 and above or request errors are `DOWN`.
- Save check history, status code, response time, error type, and timestamp in PostgreSQL.
- Show monitor status, latency, recent checks, and 24-hour check-based uptime in the dashboard.
- Send optional Slack and Telegram alerts when a known monitor changes state.
- Run the scheduler in a separate worker container so multiple API processes do not create duplicate schedules.
- Use Alembic for database migrations.
- Run the API as a non-root user in a multi-stage Docker image.
- Put Nginx in front of the API and include a blue-green deployment script for a Linux VPS.
- Run lint checks and tests in GitHub Actions.

## How it works

```text
Browser
   |
   v
 Nginx :80
   |
   v
 FastAPI API  <--------> PostgreSQL
   ^                         ^
   |                         |
 Dashboard/API          Monitor + check history
                             ^
                             |
                       Worker process
                             |
                        httpx requests
                             |
                    Websites and API URLs
                             |
                      Slack / Telegram
                       (optional alerts)
```

The API handles dashboard requests and monitor management. The worker wakes up every few seconds, finds active monitors whose check interval has elapsed, and checks them concurrently. Each result is committed to PostgreSQL. Notifications are sent only when a monitor has already had a known state and then changes state; the first check does not send an alert.

The 24-hour uptime figure is calculated from the checks stored during the last 24 hours. It is a check-based estimate, not a synthetic guarantee of exact availability between checks.

## Tech stack

| Part | Technology | Purpose |
| --- | --- | --- |
| API | FastAPI | REST endpoints and health routes |
| Database | PostgreSQL | Monitor configuration and check history |
| ORM | SQLAlchemy 2.x async | Database access |
| Migrations | Alembic | Versioned database schema |
| HTTP checks | httpx | Async endpoint requests |
| Scheduler | APScheduler 3.x | Periodic worker jobs |
| UI | HTML, CSS, JavaScript | Small browser dashboard |
| Web server | Nginx | Reverse proxy |
| Containers | Docker, Docker Compose | Local and production runtime |
| CI/CD | GitHub Actions | Lint, tests, image build, and VPS deployment |

## Project structure

```text
uptime-monitor/
├── .github/
│   └── workflows/
│       └── ci-cd.yml              # Lint, tests, image publishing, optional VPS deploy
├── alembic/
│   ├── versions/
│   │   └── 0001_create_monitor_tables.py
│   ├── env.py                     # Async PostgreSQL migration setup
│   └── script.py.mako
├── app/
│   ├── api/
│   │   └── routes.py              # Monitor and metrics endpoints
│   ├── core/
│   │   └── config.py              # Environment-based settings
│   ├── services/
│   │   ├── checker.py             # HTTP checks and result persistence
│   │   └── notifications.py       # Slack and Telegram alerts
│   ├── static/
│   │   ├── dashboard.js
│   │   ├── index.html
│   │   └── styles.css
│   ├── db.py                      # Async engine and DB dependency
│   ├── main.py                    # FastAPI app and health endpoints
│   ├── models.py                  # SQLAlchemy models
│   ├── schemas.py                 # Request and response validation
│   └── worker.py                  # APScheduler process entry point
├── nginx/
│   ├── active-upstream.conf       # Current blue/green API target
│   └── default.conf               # Nginx reverse proxy configuration
├── scripts/
│   └── deploy-blue-green.sh       # Switch API traffic after health check
├── tests/
│   ├── conftest.py
│   ├── test_api.py
│   └── test_checker.py
├── .dockerignore
├── .env.example
├── .gitignore
├── alembic.ini
├── Dockerfile
├── docker-compose.yml
├── docker-compose.prod.yml
├── pytest.ini
├── requirements.txt
├── requirements-dev.txt
└── ruff.toml
```

## Run with Docker Compose (recommended)

### Requirements

- Docker Engine
- Docker Compose v2 (`docker compose` command)

### 1. Configure environment

```bash
cp .env.example .env
```

Open `.env` and change `POSTGRES_PASSWORD` to a local password. A generated hex password such as `openssl rand -hex 24` avoids URL-encoding issues in the Compose database connection string. The example file is for development only; do not use its sample password on a public server.

### 2. Build the application image

```bash
docker compose build
```

### 3. Create or update the database schema

```bash
docker compose run --rm migrate
```

The migration service is in the `tools` profile, so it only runs when you call it explicitly.

### 4. Start the application

```bash
docker compose up -d db api-blue worker nginx
```

Open the dashboard:

- Dashboard: <http://localhost:8080>
- Swagger API docs: <http://localhost:8080/docs>
- Liveness check: <http://localhost:8080/health/live>
- Readiness check: <http://localhost:8080/health/ready>

The worker checks newly added monitors shortly after they are created. Follow its logs with:

```bash
docker compose logs -f worker
```

View all service logs:

```bash
docker compose logs -f
```

Stop the services:

```bash
docker compose down
```

To also remove the PostgreSQL data volume, use `docker compose down -v`. **This deletes the saved monitor and check data.**

## Run directly on your machine (without Docker)

This option is useful when you want to debug the Python code. You need a running PostgreSQL server.

### 1. Create and activate a virtual environment

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

### 2. Install the dependencies

```bash
pip install -r requirements-dev.txt
```

### 3. Configure the database

```bash
cp .env.example .env
```

Set `DATABASE_URL` in `.env` to your local PostgreSQL connection string. Example:

```env
DATABASE_URL=postgresql+asyncpg://monitor:your-password@localhost:5432/uptime_monitor
```

Create the database and user in PostgreSQL before continuing.

### 4. Run migrations

```bash
alembic upgrade head
```

### 5. Start the API

In one terminal:

```bash
uvicorn app.main:app --reload
```

### 6. Start the worker

In a second terminal, with the same virtual environment active:

```bash
python -m app.worker
```

Open <http://localhost:8000> for the dashboard and <http://localhost:8000/docs> for the API docs.

## API endpoints

All monitor and metrics endpoints are prefixed with `/api`.

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/monitors` | List all monitors |
| `POST` | `/api/monitors` | Create a monitor |
| `GET` | `/api/monitors/{id}` | Get one monitor |
| `PATCH` | `/api/monitors/{id}` | Update name, interval, or active state |
| `DELETE` | `/api/monitors/{id}` | Delete a monitor and its history |
| `GET` | `/api/monitors/{id}/checks` | Get recent check history; optional `limit` from 1 to 100 |
| `GET` | `/api/metrics` | Get current monitor counts and 24-hour check metrics |
| `GET` | `/health/live` | Check whether the API process is running |
| `GET` | `/health/ready` | Check whether the API can reach PostgreSQL |

### Example: create a monitor

```bash
curl -X POST http://localhost:8080/api/monitors \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "Example API",
    "url": "https://httpbin.org/status/200",
    "check_interval_seconds": 60
  }'
```

### Example: list monitors

```bash
curl http://localhost:8080/api/monitors
```

### Example: pause a monitor

Replace `1` with the monitor ID returned by the create endpoint.

```bash
curl -X PATCH http://localhost:8080/api/monitors/1 \
  -H 'Content-Type: application/json' \
  -d '{"is_active": false}'
```

### Example: view check history

```bash
curl 'http://localhost:8080/api/monitors/1/checks?limit=10'
```

## Slack and Telegram alerts

Alerts are optional. If no credentials are set, the application continues without sending notifications.

### Slack

1. Create an incoming webhook for your Slack workspace.
2. Copy the webhook URL.
3. Add it to `.env`:

```env
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/your/webhook/value
```

### Telegram

1. Create a bot using BotFather and copy its token.
2. Obtain the chat ID for the chat where alerts should be sent.
3. Add both values to `.env`:

```env
TELEGRAM_BOT_TOKEN=your-bot-token
TELEGRAM_CHAT_ID=your-chat-id
```

Restart the worker after changing the environment:

```bash
docker compose up -d --force-recreate worker
```

Keep webhook URLs and bot tokens private. Do not commit them to Git.

## Run tests and lint

The tests use an in-memory SQLite database and mocked HTTP responses, so they do not need a live PostgreSQL server or public website access.

```bash
pip install -r requirements-dev.txt
ruff check app tests
python -m pytest -q
```

The test suite covers monitor creation, listing, updating, deletion, URL validation, duplicate URLs, empty metrics, successful HTTP checks, failed HTTP responses, and connection errors.

## Docker and deployment notes

### Container design

- The Dockerfile uses a dependency-building stage and a smaller runtime stage.
- The final API/worker image runs as the unprivileged `app` user.
- PostgreSQL data is stored in a named Docker volume.
- The API container has a readiness health check.
- The worker is a separate service and does not expose a public port.
- Nginx is the only service that publishes an HTTP port.

### Blue-green deployment to a Linux VPS

The repository includes `scripts/deploy-blue-green.sh`. It prepares the inactive API service, waits for its `/health/ready` check to pass, changes the Nginx upstream, gracefully reloads Nginx, and then stops the previous API container after a short drain period.

This design avoids the normal API-container replacement gap on a single VPS. It is not an absolute availability guarantee: host failures, network issues, incompatible database changes, or long-running requests can still affect traffic. Database migrations should be backward-compatible while both API versions may be running.

#### First-time server setup

1. Install Docker Engine and the Docker Compose plugin on the VPS.
2. Clone this repository to a stable directory, for example `/opt/uptime-monitor`.
3. Copy `.env.example` to `.env.production`.
4. Set a strong hex `POSTGRES_PASSWORD` (for example, generate one with `openssl rand -hex 24`), set `HTTP_PORT=80`, and set `APP_IMAGE` to your GHCR image, for example `ghcr.io/your-account/uptime-monitor:latest`.
5. Configure any notification secrets that you want to use.
6. Log in to GHCR on the VPS if the package is private.

Run these commands from the project directory:

```bash
docker compose --env-file .env.production \
  -f docker-compose.yml -f docker-compose.prod.yml \
  pull api-blue worker migrate

docker compose --env-file .env.production \
  -f docker-compose.yml -f docker-compose.prod.yml \
  run --rm migrate

docker compose --env-file .env.production \
  -f docker-compose.yml -f docker-compose.prod.yml \
  up -d db api-blue worker nginx
```

The initial Nginx upstream points to `api-blue`. Allow inbound HTTP traffic to port 80 in your VPS firewall. Configure HTTPS using a TLS-terminating load balancer or a certificate-managed Nginx setup before handling real user data.

#### GitHub Actions deployment setup

The workflow runs lint and tests for pushes and pull requests to `main`. A push to `main` builds and publishes the image to GitHub Container Registry. The deploy step runs only when the required repository secrets exist.

Add these repository secrets in **Settings → Secrets and variables → Actions**:

| Secret | Value |
| --- | --- |
| `VPS_HOST` | VPS IP address or hostname |
| `VPS_USER` | SSH user with permission to run Docker |
| `VPS_SSH_KEY` | Private SSH key for that user |
| `VPS_APP_PATH` | Absolute path of the cloned repository on the VPS |
| `GHCR_USERNAME` | GitHub username or machine account |
| `GHCR_TOKEN` | Token with permission to pull the package (`read:packages`) |

The VPS repository checkout must have `origin` configured so the workflow can run `git pull --ff-only origin main`. The VPS account also needs permission to run Docker commands. Keep `.env.production` on the server; it is intentionally excluded from Git.

For a manual rollout after pulling the latest repository files and logging in to GHCR, run:

```bash
APP_IMAGE=ghcr.io/your-account/uptime-monitor:latest ./scripts/deploy-blue-green.sh
```

The script alternates between `api-blue` and `api-green`. It stores the active slot in the local `active-slot` file.

## Important security note before public hosting

This is a portfolio starter and does **not** include user authentication or role-based access control. Anyone who can reach the API can currently add, pause, or delete monitors. Also, a monitor URL is fetched by the worker, so exposing the service to untrusted users can create a server-side request forgery (SSRF) risk. Before making it publicly available, add authentication, rate limits, ownership checks, and URL/IP validation that blocks loopback, private, link-local, and cloud metadata addresses (including DNS-rebinding protections).

## Possible next improvements

- Add authentication and separate users' monitors.
- Add per-monitor notification preferences.
- Add response-time charts and configurable alert thresholds.
- Add retention cleanup for old check records.
- Add TLS and automated certificate renewal to the VPS deployment.
- Add metrics export for Prometheus.

## License

This project is provided for learning and portfolio use. Add a license file if you plan to distribute or reuse it publicly.
