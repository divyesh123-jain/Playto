# EXPLAINER

## 1) The Ledger

I kept credits and payouts in two separate tables.

- `ledger.Payment` is for incoming credits. Just an append-only log.
- `payouts.Payout` is for outgoing withdrawals. This one has a status, attempts, retry timer, etc.

Why split them? Credits don't really do anything except sit there. Payouts have a whole lifecycle. Mixing both into one table just means every read has to filter by direction, and the columns for "this is a credit" vs "this is a payout" don't overlap much. So keeping them apart felt cleaner.

The other big call: I do **not** store the balance on the `Merchant` table. There's no `balance_paise` column. I compute it from the ledger every time someone asks. Reason: if you cache the balance, then any place that forgets to update it gets out of sync. With derived balance, that bug can't happen. At big scale you would cache this with proper invalidation, but for this scope deriving it from the ledger is the safer default.

Here's the actual query inside `Merchant.get_balance()`:

```python
total_credits = Payment.objects.filter(merchant=self).aggregate(
    total=Coalesce(Sum("amount_paise"), Value(0), output_field=BigIntegerField())
)["total"]

payout_buckets = Payout.objects.filter(merchant=self).aggregate(
    settled=Coalesce(
        Sum(
            Case(
                When(status=Payout.STATUS_COMPLETED, then="amount_paise"),
                default=Value(0),
                output_field=BigIntegerField(),
            )
        ),
        Value(0),
        output_field=BigIntegerField(),
    ),
    held=Coalesce(
        Sum(
            Case(
                When(
                    status__in=[Payout.STATUS_PENDING, Payout.STATUS_PROCESSING],
                    then="amount_paise",
                ),
                default=Value(0),
                output_field=BigIntegerField(),
            )
        ),
        Value(0),
        output_field=BigIntegerField(),
    ),
)
```

What this is doing in plain words:

- First query: add up every credit row for this merchant. That's the total money that ever came in.
- Second query: one trip to the DB, two sums:
  - `settled` = sum of payouts that are `completed`. This money is gone, paid out.
  - `held` = sum of payouts that are `pending` or `processing`. This money is in flight, can't be spent again.
  - Failed payouts are not in either bucket. That is on purpose.
- `Coalesce` is just to handle the case when there are zero rows. SQL `SUM` on an empty table returns `NULL`, and I want `0` paise instead so I don't get math errors.

Then in Python, two simple subtractions:

```
total = total_credits - settled
available = total - held
```

The neat thing about this setup is how refunds work. When a payout goes from `processing` to `failed`, I don't insert a refund row. I don't update any balance column. The aggregate just stops counting the failed amount as held, and that money shows up in `available` again automatically. Less code, fewer ways to be wrong.

```mermaid
flowchart LR
    P[Payments<br/>credits in] --> C{Sum credits}
    PO[Payouts] --> S[completed → settled]
    PO --> H[pending or processing → held]
    PO --> F[failed → ignored]
    C --> T[total = credits − settled]
    S --> T
    T --> A[available = total − held]
    H --> A
```

## 2) The Lock

Classic check-then-deduct race: merchant has 100 rupees, two requests for 60 rupees each come in at the same time. Both read "balance is 100", both think it's fine, both insert payouts. Now merchant is 20 rupees in the red. This is the bug they're literally testing for.

Here's how I stopped it:

```python
with transaction.atomic():
    locked_merchant = Merchant.objects.select_for_update().get(id=merchant.id)
    balance = locked_merchant.get_balance()
    if balance["available_paise"] < amount_paise:
        idempotency_record.delete()
        return Response(
            {"detail": "Insufficient balance."},
            status=status.HTTP_402_PAYMENT_REQUIRED,
        )

    payout = Payout.objects.create(
        merchant=locked_merchant,
        bank_account=bank_account,
        amount_paise=amount_paise,
        status=Payout.STATUS_PENDING,
        idempotency_record=idempotency_record,
    )
```

Three things going on, in order:

1. `transaction.atomic()` opens a Postgres transaction. Everything inside either commits together or rolls back together.
2. `select_for_update()` is the important one. It runs `SELECT ... FOR UPDATE` which grabs a row-level lock on that merchant row. Anyone else who tries to lock the same row has to wait their turn.
3. The balance check and the payout insert both happen **inside** that locked window. So the second request, when it finally gets the lock, will see the first request's pending payout already in the `held` bucket. Its balance read is no longer stale.

Database primitive: PostgreSQL row-level lock via `SELECT ... FOR UPDATE`.

One thing I want to call out — I didn't use a Python lock like `threading.Lock`. Looks tempting but it only works inside one Python process. The moment you have two gunicorn workers or two replicas, the race is back. The DB row lock is the only thing that works across processes.

I wrote a test for this in `tests/test_concurrency.py`. Two threads, each posting a 6000 paise payout against a 10000 paise balance. Result: one returns 201, one returns 402, exactly one payout row in the DB. Test passes against Postgres (skipped on sqlite — sqlite locks the whole database, not rows, so the behaviour I want to test does not really apply there).

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Postgres (merchant row)
    A->>DB: BEGIN + SELECT FOR UPDATE
    DB-->>A: lock acquired (10000 available)
    B->>DB: BEGIN + SELECT FOR UPDATE
    Note over B,DB: blocked - waits for A
    A->>DB: INSERT Payout (pending, 6000)
    A->>DB: COMMIT (lock released)
    DB-->>B: lock acquired (4000 available, 6000 held)
    B->>B: 4000 < 6000 → 402
    B->>DB: COMMIT (no payout)
```

## 3) The Idempotency

The merchant sends an `Idempotency-Key` header (UUID). Same key, same response, no matter how many times they retry. That is the whole job.

I store these in a separate `IdempotencyRecord` table. Two important things:

- Unique constraint on `(merchant, key)`. This is what makes it race-safe. The DB rejects the duplicate, not Python.
- 24h expiry via `expires_at`.

Here's the core flow:

```python
try:
    with transaction.atomic():
        record = IdempotencyRecord.objects.create(...)
    return record, None
except IntegrityError:
    existing = IdempotencyRecord.objects.get(merchant=merchant, key=key)
    if existing.is_expired():
        existing.delete()
        ...
    if existing.response_body is None:
        return existing, Response({"status": "processing"}, status=409)
    return existing, Response(existing.response_body, status=existing.response_status_code or 200)
```

Walking through it:

- First request: insert succeeds. `response_body` starts as `NULL`. The view does its work, creates the payout, then writes the actual response back into the same row.
- Second request with the same key: the insert tries to run, hits the unique constraint, raises `IntegrityError`. Now I know there's already a record. I fetch it and decide what to do based on its state.
  - If it's older than 24 hours, I delete it and treat the new request as fresh.
  - If `response_body` is still `NULL`, that means the first request is **still in flight**. I return `409 {"status": "processing"}` and the client should wait, not retry harder.
  - If `response_body` is filled in, I just send back the same response that the first request got. Same payout id, same status code, same everything.

Why use the DB unique constraint instead of doing `if exists: return cached else create` in Python? Because that "if exists" check is a race. Two requests can both check at the same time, both see "doesn't exist", both insert. The unique constraint is the only thing that's actually atomic.

The `NULL` body trick is what handles the in-flight case. The first request creates the row immediately when it starts processing, but only fills in `response_body` once it's done. So the absence of a body is the signal "first request hasn't finished yet".

```mermaid
flowchart TD
    R[Request with key] --> I{Insert into table}
    I -->|Success| F[First request: process payout, fill response_body]
    I -->|IntegrityError<br/>duplicate key| E{Existing row?}
    E -->|Expired| D[Delete, treat as new]
    E -->|response_body NULL| C[409 - first request still processing]
    E -->|response_body set| P[Replay cached response]
```

## 4) The State Machine

All transitions live in one file: `payouts/state_machine.py`. Just a dict.

```python
VALID_TRANSITIONS = {
    "pending": ["processing"],
    "processing": ["completed", "failed", "pending"],
    "completed": [],
    "failed": [],
}
```

`processing → pending` is allowed on purpose. That is the retry path — when a payout gets stuck or hangs, the worker puts it back to pending with a backoff timer. I added it explicitly so it is clear this is a planned move, not something that slipped in by accident.

`completed` and `failed` map to empty lists. That empty list is what blocks every illegal transition. Any new status will fail `not in []`, which is always `True`, so the check raises.

The check itself:

```python
def transition(payout, new_status):
    allowed = VALID_TRANSITIONS.get(payout.status, [])
    if new_status not in allowed:
        raise InvalidTransition(
            f"Cannot transition from {payout.status!r} to {new_status!r}."
        )
    payout.status = new_status
    payout.save(update_fields=["status", "updated_at"])
```

So `failed → completed` blows up here. `VALID_TRANSITIONS["failed"]` is `[]`, and `"completed" not in []` is `True`, so it raises `InvalidTransition`. Same logic for `completed → pending` or any other backward move.

Every place in `payouts/tasks.py` that changes a status calls `transition()`. There is no raw `payout.status = X; payout.save()` left anywhere — that was actually a bug I caught from the AI, see section 5.

I added tests in `tests/test_state_machine.py`:
- `failed → completed` should raise. It does.
- `completed → pending` should raise. It does.
- `pending → completed` should raise. It does.
- `processing → pending` should be allowed. It is.

The retry/refund logic itself sits in `_requeue_or_fail()`:

- If we've already tried 3 times, transition the payout to `failed`. Stamp a reason. The held money releases back to available because the aggregate stops counting it as held (this is the implicit refund I mentioned in section 1).
- Otherwise, set `next_retry_at = now + 2**attempts` seconds and transition back to `pending`. The pending picker query filters by `next_retry_at <= now`, so the backoff is enforced in SQL, not by Python sleeping somewhere.

```mermaid
stateDiagram-v2
    [*] --> pending: POST /payouts (funds held)
    pending --> processing: worker picks up
    processing --> completed: 70% (final)
    processing --> failed: 20% (funds released)
    processing --> pending: 10% hang or worker timeout<br/>next_retry_at = now + 2^attempts
    pending --> failed: attempts ≥ 3
    completed --> [*]
    failed --> [*]
```

## 5) The AI Audit

Two real bugs the AI gave me.

### a) State machine bypass in retry watcher (backend)

The first version of the retry watcher the AI wrote was this:

```python
if payout.attempts >= 3:
    payout.status = Payout.STATUS_FAILED
    payout.save(update_fields=["status", "updated_at"])
    continue
payout.status = Payout.STATUS_PENDING
payout.save(update_fields=["status", "updated_at"])
```

Two things wrong with it:

1. It just sets the status field directly. Skips `transition()` entirely. The whole point of putting the rules in one place is that you can't sneak around them, but the AI happily sneaked around. If we ever changed a rule, this code wouldn't notice.
2. No backoff. The watcher runs every minute. A stuck payout would flip back to `pending` instantly, get re-picked the next minute, roll the random again, and burn through all 3 attempts in under 4 minutes. That is not "exponential backoff", that is a tight loop with extra steps.

Fix: I rewrote it as `_requeue_or_fail()`:
- Goes through `transition()` so the state move is real and validated.
- Before transitioning back to pending, it sets `next_retry_at = now + 2**attempts` seconds. So the 1st retry waits 2s, 2nd waits 4s, 3rd waits 8s.
- The query that picks up pending payouts filters by `next_retry_at <= now`. So the wait is enforced at the DB, not via `time.sleep` or scheduling tricks.

I also explicitly added `processing → pending` to `VALID_TRANSITIONS` with a comment, so the requeue is intentional and visible — not silently allowed because someone bypassed the check.

### b) usePolling stale callback (frontend)

This one was on the frontend. AI gave me:

```ts
usePolling(() => { void fetchMerchantData(); }, 5000)
```

Looks fine, but the inline arrow function is a brand new function reference on every render. `usePolling` puts the callback in a `useEffect` dependency array, so the effect re-runs on every render — clears the old interval, sets a new one — over and over. The result was the dashboard hammering the API and the screen flickering.

Fix: pass the stable `useCallback`-wrapped function directly: `usePolling(fetchMerchantData, 5000)`. I also added an `inFlightRef` so if a tick fires while a previous request is still pending, we just skip that tick instead of stacking requests.

## Extra Notes

- Money is `BigIntegerField` paise everywhere. No floats, no decimals. `1.50` rupees never shows up in the DB.
- Worker simulation: 70% complete, 20% fail, 10% hang in processing.
- Hangs get caught two ways:
  - When the worker hits the 10% branch, it schedules a `retry_stuck_payout` task with `delay=30`. This fires at exactly +30s.
  - There's also a periodic `reap_stuck_payouts` task that runs every minute as a backstop, in case the worker dies before the scheduled retry runs.
- Retry policy: max 3 attempts, exponential backoff (2s / 4s / 8s) via `next_retry_at`. After 3, the payout transitions to `failed` and the held funds release back to available.
- Deployment note: on Render free tier, I run API + Huey worker in one service (`start.sh`) so both processes share the same local Huey SQLite queue file.
