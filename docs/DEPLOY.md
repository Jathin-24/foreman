# Deploying Foreman

## Why not Vercel

Foreman is **one long-lived process that owns an agent and a SQLite database**. It holds jobs open for days, keeps the current session in memory,
and writes a tamper-evident log to disk. Serverless platforms such as Vercel break each of those assumptions:

* Every request can land on a **different instance**, each with its own empty in-memory session, so an approval clicked in one instance does not exist in another.
* The filesystem is **read-only or ephemeral** and is wiped between invocations, so the database and audit log do not survive.
* There is no long-running process to wait for replies or deadlines.

On a Vercel deployment the page loads but jobs, approvals and the audit log behave inconsistently. Deploy the **Docker image** to a host that gives you one
always-on instance and, ideally, a disk.

## Pick a host

| Host | State survives restarts? | Notes |
|---|---|---|
| **Render** (Docker web service) | Free plan: no. Paid plan with a disk: yes | `render.yaml` is included. The free plan sleeps and resets: fine for a judged demo, not for real use |
| **Fly.io** | Yes, with a volume | `fly.toml` is included (volume mounted at `/data`, never scales to zero) |
| **Railway** | Yes, with a volume | New project from the repo (Dockerfile is detected), add a volume at `/data`, set the variables below |
| Any VM with Docker | Yes | `docker build -t foreman . && docker run -p 8000:8000 -v foreman_data:/data --env-file .env foreman` |

Always run **one instance, one worker**. Do not add `--workers` or scale replicas above 1.

## Render in five minutes

1. Push the repo to GitHub.
2. Render dashboard: **New > Blueprint**, choose the repo. It reads `render.yaml`.
3. Set the secrets it asks for: `OPENROUTER_API_KEY` (or `GROQ_API_KEY`) and `FOREMAN_MODELS`. Leave `FOREMAN_USERS` empty for a public demo.
4. When it is live, open the URL, then run the browser check against it from your machine:
   `python tests/e2e/ui_smoke.py https://<your-app>.onrender.com` (use a fresh service: the check creates jobs).
5. The first request after the free plan sleeps takes about a minute. Open the URL before you record or present.

## Two profiles

| | Demo (what you submit) | Production |
|---|---|---|
| `FOREMAN_SIM_CONTROLS` | `1` (simulated-clock panel visible) | `0` (panel hidden, endpoints return 404) |
| Sign-in | open (header says "Demo mode") | `FOREMAN_USERS` with one key per person |
| Disk | optional | required, backed up |
| Mailbox | simulated | replace `SimMailbox` with a real adapter (same `send` / `lookup` shape) |

A production build with real sign-in:

```
FOREMAN_USERS={"<long-random-key>": {"name": "Asha Rao", "role": "project_manager"}, "<another-key>": {"name": "Dev Patel", "role": "director"}}
FOREMAN_SIM_CONTROLS=0
```

Generate keys with `python -c "import secrets;print(secrets.token_urlsafe(32))"`. Terminate TLS in front of the app (every host above does) because keys travel in a header.

## Operating it

* **Liveness:** `GET /api/health`. **Readiness:** `GET /api/ready` (loads the session, proves the state directory is writable, verifies the audit log chain). The Docker health check uses readiness.
* **Logs:** one JSON line per request with a request id (also returned as `X-Request-ID`), plus `job_started` and `unhandled_error` events. Ship stdout to your log service.
* **Backup:** copy `$FOREMAN_HOME` (the SQLite file plus the ledger) while idle, or call `GET /api/export` for a JSON dump of state and the full audit log.
* **Upgrade:** deploy the new image against the same disk. Older databases are migrated in place on start (`core/db.py` `MIGRATIONS`).
* **Rate limit:** `FOREMAN_RATE_LIMIT` state-changing requests per minute per client address (in memory, per process).

## What changes to scale beyond one node

Everything that touches storage goes through `core/db.py`, and the engine already does all writes inside transactions with idempotency keys. To run several workers:
swap SQLite for Postgres there, take a per-job advisory lock around `Engine.tick` for each job, and move the single in-process `Session` to a worker that polls for due jobs.
Nothing above the storage layer needs to change.
