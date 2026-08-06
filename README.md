# ForgeCart — Containerized Industrial E-Commerce Platform

A production-style e-commerce app built to demonstrate real container orchestration —
not just "an app in a Dockerfile." Six services, each with one job, wired together with
Docker Compose: a reverse proxy, a stateless API tier, a relational database, a cache/broker,
a background worker, and a task monitor.

## Architecture

```
                        ┌─────────────┐
   Browser  ───────────▶│    Nginx    │  reverse proxy, static files, gzip
                        └──────┬──────┘
                               │
                        ┌──────▼──────┐
                        │   FastAPI   │  web app (uvicorn)
                        │   "web"     │
                        └──┬───────┬──┘
                           │       │
              ┌────────────┘       └────────────┐
              ▼                                  ▼
       ┌─────────────┐                    ┌─────────────┐
       │ PostgreSQL  │                    │    Redis    │
       │  products,  │                    │ cart cache, │
       │  orders     │                    │ Celery      │
       └─────────────┘                    │ broker      │
                                           └──────┬──────┘
                                                  │
                                           ┌──────▼──────┐
                                           │   Celery    │  processes orders
                                           │   worker    │  async, in the background
                                           └──────┬──────┘
                                                  │
                                           ┌──────▼──────┐
                                           │   Flower    │  live task monitor
                                           │  :5555      │  (web UI)
                                           └─────────────┘
```

**Services**

| Service  | Role                                                                 |
|----------|------------------------------------------------------------------------|
| `nginx`  | Reverse proxy in front of the app, serves static assets, adds gzip/headers |
| `web`    | FastAPI app — product catalog, cart, checkout, order status API       |
| `worker` | Celery worker — processes orders asynchronously (stock check, confirm) |
| `flower` | Web dashboard for watching Celery tasks run in real time (`:5555`)     |
| `db`     | PostgreSQL — persists products and orders                              |
| `redis`  | Two jobs: session cart storage + Celery broker/result backend          |

## What it actually demonstrates

- **Multi-stage Docker build** — the app image compiles dependencies in one stage and
  copies only the final virtualenv into a slim runtime image, keeping the shipped image small.
- **Service dependencies with health checks** — `docker-compose.yml` uses
  `condition: service_healthy` so the app doesn't start until Postgres and Redis are
  actually ready, not just "started."
- **Cache-aside pattern** — the product catalog is read from Redis first and only
  falls back to Postgres on a cache miss (see `_cached_products()` in `main.py`).
- **Real async processing** — checkout doesn't block on order processing. It hands the
  job to Celery and redirects immediately; the order status page polls a JSON endpoint
  and shows the pipeline (`Received → Processing → Confirmed`) advancing live as the
  worker actually does the work in a separate container.
- **Non-root container user** — the app runs as `appuser`, not root, inside the image.
- **Least-privilege networking** — only Nginx and Flower publish ports to the host;
  Postgres, Redis, and the app itself are only reachable inside the Docker network.

## Running it

```bash
docker compose up --build
```

Then visit:

- **App:** http://localhost:8080
- **Task monitor (Flower):** http://localhost:5555

First boot seeds the catalog automatically (12 products across Hand Tools, Power Tools,
Safety Gear, Storage, and Electrical).

To tear down (including the Postgres volume):

```bash
docker compose down -v
```

## Demo script (for interviews)

1. Open the catalog at `:8080` — filter by category.
2. Add a couple of items to the cart, adjust quantities.
3. Checkout — you're redirected instantly to `/order/<id>` even though nothing is
   confirmed yet.
4. Watch the pipeline visual advance live (`Received → Processing → Confirmed`) as the
   **Celery worker**, running in a completely separate container, picks up the job from
   Redis and updates Postgres.
5. Open Flower (`:5555`) side-by-side and show the same task executing in the worker's
   task list in real time.
6. `docker compose ps` to show all six containers running, each with a distinct role.

## Project structure

```
forgecart-docker/
├── docker-compose.yml
├── .env
├── nginx/
│   └── nginx.conf
└── app/
    ├── Dockerfile          # multi-stage build
    ├── requirements.txt
    ├── main.py             # FastAPI routes
    ├── database.py         # SQLAlchemy engine/session
    ├── models.py           # Product, Order, OrderItem
    ├── cart.py             # Redis-backed cart
    ├── celery_app.py       # Celery config
    ├── tasks.py            # async order processing
    ├── seed_data.py        # catalog seeding
    ├── templates/          # Jinja2 HTML
    └── static/style.css
```

## Extending it further

- Swap the emoji product icons for real uploaded images stored in an S3-compatible bucket (MinIO container).
- Add a Prometheus + Grafana stack for infrastructure metrics on top of the app-level Flower monitoring.
- Add a `docker-compose.override.yml` for a dev mode with live-reload volume mounts (see the
  `-v` flag pattern from earlier in this project's history).
