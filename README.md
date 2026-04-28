# Playto Payout Engine Challenge

This is my submission for the Playto Founding Engineer challenge.

I built a minimal payout engine where merchants can:
- see balance (available, held, total)
- request payouts with idempotency
- track payout status updates

The focus is correctness around money math, concurrency, and state transitions.

## Stack

- Backend: Django + DRF
- Worker: Huey (`django_huey`)
- Database: PostgreSQL (Supabase)
- Frontend: Next.js (React) + Tailwind

## Project Structure

- `backend/` Django project + APIs + worker tasks + tests
- `frontend/` dashboard UI
- `EXPLAINER.md` answers to the 5 design questions

## API Endpoints

- `GET /api/v1/merchants/`
- `GET /api/v1/merchants/:id/balance/`
- `GET /api/v1/merchants/:id/bank-accounts/`
- `POST /api/v1/payouts/`
- `GET /api/v1/payouts/?merchant_id=:id`
- `GET /api/v1/transactions/?merchant_id=:id`

`POST /api/v1/payouts/` expects:
- Header: `Idempotency-Key` (UUID)
- Header: `X-Merchant-ID` (merchant id)
- Body: `amount_paise`, `bank_account_id`

## Local Setup

You will need 3 terminals open: one for the API, one for the worker, one for the frontend.

### 1) Backend (API)

In terminal 1:

```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Open `.env` and put your Postgres URL there. Any Postgres works — Supabase, Neon, or a local one. Format:

```
DATABASE_URL=postgresql://user:password@host:5432/dbname
```

Run migrations and seed the data:

```bash
python manage.py migrate
python manage.py shell < seed.py
```

Start the API:

```bash
python manage.py runserver 127.0.0.1:8000
```

### 2) Backend (Worker)

In terminal 2:

```bash
cd backend
source venv/bin/activate
python manage.py djangohuey --queue default
```

The worker picks up payouts and runs them through the lifecycle (pending → processing → completed/failed/retry).

### 3) Frontend

In terminal 3:

```bash
cd frontend
npm install
cp .env.local.example .env.local
npm run dev
```

Open `http://localhost:3000` in your browser.

## Seeded Data

`seed.py` creates 3 merchants with some payment credits and a mix of payout history. You can run it again any time you want to top up the data (it uses `get_or_create` so it will not duplicate rows):

```bash
cd backend
source venv/bin/activate
python manage.py shell < seed.py
```

## Tests

From `backend/` (with the venv active):

```bash
python manage.py test tests.test_idempotency tests.test_concurrency tests.test_state_machine -v 2
```

What each test does:
- **Idempotency**: same key sent twice does not create a second payout, the second response is the cached one.
- **Concurrency**: two threads try to withdraw at the same time — only one succeeds, the merchant never goes negative. Needs Postgres (skipped on SQLite because SQLite locks the whole DB, not rows).
- **State machine**: illegal moves (`failed → completed`, `completed → pending`, `pending → completed`) are rejected, the retry requeue (`processing → pending`) is allowed.

## What I Optimized For

- Money amounts stored as paise integers (`BigIntegerField`)
- Balance always derived from ledger/payout state (not cached in merchant row)
- DB-level lock for payout race safety (`select_for_update`)
- Idempotency scoped by `(merchant, key)` unique constraint
- Explicit payout state machine (`pending -> processing -> completed/failed`)

## Retry Lifecycle

- Pending payouts picked up by `process_pending_payouts` (every minute) plus an in-task scheduled retry on the 10% hang branch (fires at +30s exactly).
- Stuck `processing` payouts older than 30s are requeued by `retry_stuck_payout` (delayed task) and `reap_stuck_payouts` (periodic backstop).
- Requeue routes through the state machine (`processing → pending`) and stamps `next_retry_at = now + 2**attempts seconds` (exponential backoff: 2s, 4s, 8s).
- After 3 attempts, the payout transitions to `failed` and the held funds release back into the merchant's available balance via the aggregate (no separate refund row).

## Known Tradeoffs

- Merchant identity is passed via `X-Merchant-ID` header (auth intentionally out of scope for challenge).
- Huey storage uses SQLite locally for easy bootstrap; production would use `RedisHuey`.

## Deployment

- Backend + worker: Render (single Web Service running gunicorn and the Huey worker side by side via `start.sh`, so they share the same SQLite queue file)
- Frontend: Vercel
- Database: Supabase (Postgres)
- Backend live URL: `https://playto-gyuz.onrender.com`
- Frontend live URL: `https://playto-nu.vercel.app`

Render service settings used:
- Root directory: `backend`
- Build command: `pip install -r requirements.txt`
- Start command: `bash start.sh`

Render environment variables used:
- `DATABASE_URL` (Supabase Postgres URL)
- `SECRET_KEY` (Django secret)
- `DEBUG=False`
- `ALLOWED_HOSTS=.onrender.com`
- `CORS_ALLOWED_ORIGINS=https://playto-nu.vercel.app,http://localhost:3000,http://127.0.0.1:3000`

Deployment tradeoff:
- For free-tier simplicity, API and worker run in one Render service so both processes share the same local Huey SQLite queue file. In production, this should be split into separate services with a shared queue backend (for example, Redis).

