# InventoryX API

[![InventoryX tests](https://github.com/kirubanandhan016/inventoryx-fastapi/actions/workflows/tests.yml/badge.svg)](https://github.com/kirubanandhan016/inventoryx-fastapi/actions/workflows/tests.yml)

Inventory and order management REST API built with Python and FastAPI.

## Live demo

- **Base URL:** https://inventoryx-api-zzck.onrender.com
- **Swagger UI:** https://inventoryx-api-zzck.onrender.com/docs
- **Health check:** https://inventoryx-api-zzck.onrender.com/health

The service is deployed on Render's free web-service plan. The demo currently uses SQLite on the service filesystem, which is ephemeral and can be reset during restarts or redeployments. Do not use this deployment for important, personal, or production data. A persistent PostgreSQL database is the recommended next step for production-style hosting.


InventoryX demonstrates backend workflows for product and category management, stock adjustments, order placement and cancellation, and inventory transaction history.

## Features

- User registration, login, and authenticated current-user endpoint
- Password hashing with salted PBKDF2-HMAC-SHA256
- Signed JWT bearer access tokens with required subject, issued-at, and expiration claims
- Product and category CRUD
- Inventory adjustment endpoint and transaction history
- Authenticated order placement, retrieval, and cancellation
- Row-level locking for order placement and cancellation to prevent overselling and duplicate stock restoration on PostgreSQL
- Database CHECK constraints for non-negative product prices and stock, valid order states, positive order quantities, and non-negative order totals
- SQLAlchemy ORM and Alembic migrations
- Interactive OpenAPI documentation
- Pytest API tests using isolated SQLite locally and PostgreSQL in GitHub Actions

## Technology stack

Python 3.10+ · FastAPI · SQLAlchemy · Alembic · SQLite · PostgreSQL (psycopg) · python-jose · Pytest

## Architecture

- `app/routers/`: HTTP endpoints and request orchestration
- `app/models/`: SQLAlchemy database models
- `app/schemas/`: Pydantic request and response schemas
- `app/repositories/`: database access functions
- `app/services/`: product, inventory, and order business logic
- `app/core/`: application configuration and security helpers
- `app/database/`: SQLAlchemy engine, session, and declarative base
- `alembic/`: versioned database migrations
- `tests/`: authentication, product, inventory, category, and order tests

## Request flow and architecture

```mermaid
flowchart TD
    C[API client] --> R[FastAPI routers]
    R --> D[Authentication and DB dependencies]
    R --> S[Service layer]
    S --> Q[Repository layer]
    Q --> M[SQLAlchemy models]
    M --> DB[(SQLite / PostgreSQL)]
    A[Alembic migrations] --> DB
    T[Pytest suite] --> R
```

Routers handle HTTP concerns, services coordinate business rules, repositories encapsulate database access, and SQLAlchemy models represent persisted entities. Alembic manages versioned schema changes.

## Run locally

Create and activate a virtual environment, then install dependencies:

```bash
git clone https://github.com/kirubanandhan016/inventoryx-fastapi.git
cd inventoryx-fastapi
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
source .venv/bin/activate
```

Install packages:

```bash
python -m pip install -r requirements.txt
```

## Configure environment

Copy the example file:

```powershell
Copy-Item .env.example .env
```

Generate a unique signing secret:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Set the generated value in `.env`:

```env
SECRET_KEY=<your-unique-generated-secret>
DATABASE_URL=sqlite:///./inventoryx.db
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

The application requires `SECRET_KEY` to be at least 32 characters. There is no fallback signing key; application configuration fails when the key is missing or too short. Never commit `.env`, real credentials, or access tokens.

## Database migrations and startup

Apply the committed Alembic migrations, then start the server:

```bash
alembic upgrade head
uvicorn app.main:app --reload
```

The default local database is SQLite. Set `DATABASE_URL` to a PostgreSQL SQLAlchemy URL (for example, `postgresql+psycopg://user:password@localhost:5432/inventoryx`) to use PostgreSQL. The GitHub Actions workflow runs the API tests against isolated SQLite fixtures and applies the Alembic migrations to a temporary PostgreSQL 16 service. The migration directory is the schema-change source of truth; do not rely on automatic table creation for schema upgrades.

The API is available at `http://127.0.0.1:8000`. Interactive documentation is at `/docs` and `/redoc`.

## Run with Docker Compose

Docker Compose starts PostgreSQL and the API. The API container applies Alembic migrations before starting Uvicorn.

PowerShell:

```powershell
$env:POSTGRES_PASSWORD = "use-a-long-local-password"
$env:SECRET_KEY = python -c "import secrets; print(secrets.token_urlsafe(48))"
docker compose up --build
```

macOS/Linux:

```bash
export POSTGRES_PASSWORD='use-a-long-local-password'
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
docker compose up --build
```

Open `http://localhost:8000/docs`. Stop the containers with `docker compose down`; add `-v` only when you intentionally want to delete the local PostgreSQL volume and its data. Use a URL-safe alphanumeric database password for this Compose example. Never reuse these local credentials in production.

## Authentication flow

1. Register with `POST /auth/register` using email, full name, and password.
2. Log in through `POST /auth/login` using OAuth2 form fields `username` (the email address) and `password`.
3. Copy `access_token` from the response.
4. Send `Authorization: Bearer <access_token>` to protected endpoints.

Passwords are stored as salted PBKDF2-HMAC-SHA256 hashes, not plaintext. Access tokens are signed with HS256 and include `sub`, `iat`, and `exp` claims. Protected requests validate the signature, expiration, and required claim shapes before looking up the active user. Access tokens are stateless; there is no refresh-token or server-side revocation endpoint in this project.

## API overview

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/auth/register` | Register an account |
| POST | `/auth/login` | Obtain an access token |
| GET | `/auth/me` | Read the current account |
| GET | `/categories` | List categories |
| GET | `/products` | List products |
| POST | `/inventory/{product_id}/adjust` | Adjust stock |
| GET | `/inventory/transactions` | Review stock history |
| POST | `/orders` | Place an order |
| GET | `/orders` | List the current user's orders |
| POST | `/orders/{order_id}/cancel` | Cancel an order |
| GET | `/health` | Health check |

Consult the generated OpenAPI schema at `/docs` for request and response models, parameters, and security requirements.

## Run tests

```bash
python -m pytest -v
```

Tests configure a test-only secret and use an isolated in-memory SQLite database locally. GitHub Actions runs the API suite against PostgreSQL 16, applies the Alembic migrations, verifies the recorded revision, and builds the Docker image. PostgreSQL-only concurrency tests exercise competing orders for the final stock unit and simultaneous order cancellations.


## Production deployment template

A VPS deployment template using Docker Compose, PostgreSQL, and Caddy-managed HTTPS is available in [deploy/README.md](deploy/README.md). It keeps PostgreSQL private, runs the API container as a non-root user, applies Alembic migrations at startup, and provides health checks. Copy `.env.production.example` to a private `.env.production` file and configure your own domain and generated secrets. This repository change does not itself create a cloud deployment or public demo URL.

## Known scope and limitations

This is a portfolio and learning project. It is not independently security-audited for production deployment. Review deployment configuration, rate limiting, logging, database backup, operational monitoring, and token revocation requirements before exposing it to public traffic. CI verifies PostgreSQL migrations and concurrent order locking. Full load testing, rate limiting, operational monitoring, token revocation, backups, and an independent security audit remain future deployment work.

## Author

**Kirubanandhan V**

- GitHub: [@kirubanandhan016](https://github.com/kirubanandhan016)
- Portfolio: [kirubanandhan016.github.io](https://kirubanandhan016.github.io/)
- LinkedIn: [Kirubanandhan V](https://www.linkedin.com/in/kirubanandhan-v-98bb83443/)


## Portfolio documentation

- [Architecture diagram](docs/ARCHITECTURE.md)
- [Database ER diagram](docs/ER_DIAGRAM.md)
- [API request examples](docs/API_EXAMPLES.md)
- Swagger/OpenAPI: `/docs`; ReDoc: `/redoc` after starting the API.
- [Environment template](.env.example); copy to `.env`, generate a unique secret, and never commit credentials.
- Tests: `python -m pytest -v`; CI also checks PostgreSQL migrations.

## Screenshots and deployment

A verified public deployment URL and committed screenshots are not available yet. Capture Swagger UI and product, inventory, and order API responses after running locally. Redact tokens and personal data; store approved images under `docs/screenshots/`. Add a live URL only after deployment and health-check verification.
