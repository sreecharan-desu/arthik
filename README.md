# arthik

[![CI](https://github.com/sreecharan-desu/arthik/actions/workflows/ci.yml/badge.svg)](https://github.com/sreecharan-desu/arthik/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

I built this FastAPI + LangGraph concierge backend for hotel search, ranking, bookings, and PayU payments.

**Live:** https://arthik-omega.vercel.app

## Run locally

```bash
uv sync                      # or: pip install -r requirements.txt
cp .env.example .env         # fill in the values
make migrate                 # alembic upgrade head
make start                   # uvicorn on :8000
```

`.env.example` lists the required keys (`DATABASE_URL`, PayU, Google OAuth, Redis, etc.).

API reference: [API.md](API.md).

Hugging Face Space card YAML lives in [README.hf.md](README.hf.md) (not in this file), so GitHub stays readable.

## Architecture

```mermaid
flowchart LR
  Client[Web / mobile client] --> API[FastAPI routers]
  API --> Auth[auth]
  API --> Hotels[hotels]
  API --> Booking[booking]
  API --> Payment[payment]
  API --> Agent[LangGraph agent]
  Agent --> DB[(Postgres)]
  Hotels --> DB
  Booking --> DB
  Payment --> DB
  Payment --> PayU[PayU]
  Hotels --> Redis[(Redis cache)]
```

Client hits FastAPI. Routers handle auth, search, bookings, and PayU callbacks. The LangGraph agent on `/agent/chat` calls the same booking/search paths over the internal API key. Postgres holds users, services, and bookings; Redis caches search; PayU handles payment hash + webhooks.

## Stack

Python 3.12 · FastAPI · LangGraph / LangChain · Postgres (Neon) + Alembic · Redis · PayU · Docker · Vercel

## Tests

```bash
make test
# or: pytest tests/
```

## License

MIT — see [LICENSE](LICENSE).
