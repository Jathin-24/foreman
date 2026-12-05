"""FastAPI service + static UI. One Session (agent + simulated world) per process, state in $FOREMAN_HOME.

Run:  uvicorn api.app:app --port 8000      then open http://localhost:8000     (run ONE worker: the process owns the agent)

Who is acting (three modes, chosen by environment):
  FOREMAN_USERS='{"<key>": {"name": "Asha Rao", "role": "project_manager"}}'
      Real sign-in. Every /api call except /api/health, /api/ready, /api/config needs `X-API-Key`. The key decides name AND role,
      so nobody can approve above their authority or impersonate someone else.
  FOREMAN_API_KEY=<secret>
      One shared key for state-changing calls. Role comes from the `X-Acting-Role` header (demo-grade).
  (neither)
      Open demo mode. The UI says so in plain words.
"""
import glob
import json
import logging
import os
import shutil
import threading
import time
import uuid
from collections import defaultdict, deque
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from agent.llm import LLMClient
from agent.session import Session
from core.engine import PermissionDenied
from core.policy import DEFAULTS

VERSION = "2.0.0"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = os.environ.get("FOREMAN_HOME", os.path.join(ROOT, "runtime"))
LOCK = threading.RLock()
STATE = {"session": None}
STARTED = time.time()
LLM = LLMClient()
LADDER = DEFAULTS["ladder"]
MAX_BODY = 256 * 1024

logging.basicConfig(level=os.environ.get("FOREMAN_LOG_LEVEL", "INFO"), format="%(message)s")
log = logging.getLogger("foreman")


def jlog(event, **kw):
    log.info(json.dumps({"ts": round(time.time(), 3), "event": event, **kw}, default=str))


app = FastAPI(title="Foreman - Amber Computer for construction", version=VERSION, docs_url="/api/docs", redoc_url=None)


# ----------------------------------------------------------------------------- environment-driven config (read per call so tests can change it)
def sim_controls() -> bool:
    return os.environ.get("FOREMAN_SIM_CONTROLS", "1") not in ("0", "false", "no", "")


def users() -> dict:
    raw = os.environ.get("FOREMAN_USERS", "").strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except ValueError:
        raise RuntimeError('FOREMAN_USERS must be JSON like {"key": {"name": "Asha", "role": "project_manager"}}')
    for u in data.values():
        if u.get("role") not in LADDER or not u.get("name"):
            raise RuntimeError(f"a FOREMAN_USERS entry has a bad role or no name (roles: {', '.join(LADDER)})")
    return data


def auth_mode() -> str:
    return "users" if users() else "shared_key" if os.environ.get("FOREMAN_API_KEY") else "open"


# ----------------------------------------------------------------------------- identity
class Actor(BaseModel):
    name: str
    role: str
    auth: str


def _acting(x_api_key, x_acting_role, x_acting_as) -> Actor:
    mode = auth_mode()
    if mode == "users":
        u = users().get(x_api_key or "")
        if not u:
            raise HTTPException(401, "sign-in needed: missing or unknown X-API-Key")
        return Actor(name=u["name"], role=u["role"], auth="users")
    role = x_acting_role or "project_manager"
    if role not in LADDER:
        raise HTTPException(422, f"unknown role '{role}' (use one of {', '.join(LADDER)})")
    return Actor(name=(x_acting_as or role.replace("_", " "))[:60], role=role, auth=mode)


def reader(x_api_key: Optional[str] = Header(default=None), x_acting_role: Optional[str] = Header(default=None),
           x_acting_as: Optional[str] = Header(default=None)) -> Actor:
    """Reads need a key only in 'users' mode (shared-key and open modes keep reads open, as before)."""
    if auth_mode() == "users":
        return _acting(x_api_key, x_acting_role, x_acting_as)
    return _acting(None, x_acting_role, x_acting_as)


def actor(x_api_key: Optional[str] = Header(default=None), x_acting_role: Optional[str] = Header(default=None),
          x_acting_as: Optional[str] = Header(default=None)) -> Actor:
    """State-changing calls: a valid key in 'users' and 'shared_key' modes."""
    if auth_mode() == "shared_key" and x_api_key != os.environ["FOREMAN_API_KEY"]:
        raise HTTPException(401, "missing or wrong X-API-Key")
    return _acting(x_api_key, x_acting_role, x_acting_as)


def sim_only(a: Actor = Depends(actor)) -> Actor:
    """Simulation tools: off in production (FOREMAN_SIM_CONTROLS=0), and director-only when real sign-in is on."""
    if not sim_controls():
        raise HTTPException(404, "simulation controls are disabled on this server")
    if a.auth == "users" and a.role != LADDER[-1]:
        raise HTTPException(403, f"simulation tools need the {LADDER[-1].replace('_', ' ')} role")
    return a


def scenarios():
    out = {}
    for p in sorted(glob.glob(os.path.join(ROOT, "scenarios", "*.json"))):
        with open(p) as f:
            d = json.load(f)
        out[d["id"]] = d
    return out


def S() -> Session:
    if STATE["session"] is None:
        STATE["session"] = Session(HOME, None, llm=LLM)
    return STATE["session"]


# ----------------------------------------------------------------------------- middleware: size, rate limit, headers, request id, access log
HITS = defaultdict(deque)


def _rate_ok(ip: str) -> bool:
    limit = int(os.environ.get("FOREMAN_RATE_LIMIT", "240"))     # state-changing calls per minute per client
    now, q = time.time(), HITS[ip]
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= limit:
        return False
    q.append(now)
    return True


CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; "
       "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


@app.middleware("http")
async def guard(request: Request, call_next):
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    t0, ip = time.time(), (request.client.host if request.client else "unknown")
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        resp = JSONResponse({"detail": "request too large"}, status_code=413)
    elif request.method in ("POST", "PUT", "DELETE") and request.url.path.startswith("/api") and not _rate_ok(ip):
        resp = JSONResponse({"detail": "too many requests; slow down"}, status_code=429, headers={"Retry-After": "30"})
    else:
        try:
            resp = await call_next(request)
        except Exception as e:                                    # last resort: never leak a stack trace to the browser
            jlog("unhandled_error", rid=rid, path=request.url.path, error=f"{type(e).__name__}: {e}")
            resp = JSONResponse({"detail": "internal error", "request_id": rid}, status_code=500)
    resp.headers.update({"X-Request-ID": rid, "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
                         "X-Frame-Options": "DENY", "Permissions-Policy": "camera=(), microphone=(), geolocation=()"})
    if not request.url.path.startswith("/api/docs") and request.url.path != "/openapi.json":
        resp.headers["Content-Security-Policy"] = CSP
    if request.url.path.startswith("/api"):
        resp.headers["Cache-Control"] = "no-store"
    if request.url.path not in ("/api/health", "/api/ready"):
        jlog("request", rid=rid, method=request.method, path=request.url.path, status=resp.status_code,
             ms=round((time.time() - t0) * 1000), ip=ip)
    return resp


@app.exception_handler(PermissionDenied)
async def _denied(_, exc):
    return JSONResponse({"detail": str(exc)}, status_code=403)


# ----------------------------------------------------------------------------- models
class ResetIn(BaseModel):
    scenario: Optional[str] = None


class JobIn(BaseModel):
    goal: str = Field(min_length=3, max_length=2000)


class StepIn(BaseModel):
    days: float = Field(default=0.0, ge=0, le=60)
    delegate: bool = False


class AutoIn(BaseModel):
    max_days: float = Field(default=14, gt=0, le=120)
    delegate: bool = True


class DecideIn(BaseModel):
    by: Optional[str] = Field(default=None, max_length=60)      # ignored when real sign-in is on: the key names the person
    note: str = Field(default="", max_length=500)


class ApproveIn(DecideIn):
    edits: Optional[dict] = None                                  # {"subject": "...", "body": "..."} for emails


class ResolveIn(DecideIn):
    action: str = Field(pattern="^(retry|accept|skip|abort)$")


class MailIn(BaseModel):
    sender: str = Field(alias="from", max_length=120)
    text: str = Field(max_length=5000)
    message_id: Optional[str] = Field(default=None, max_length=80)

    model_config = {"populate_by_name": True}


class CrashIn(BaseModel):
    steps: list[str]


def _by(body, a: Actor) -> str:
    return a.name if a.auth == "users" else (body.by or a.name)


def _state(job_id=None):
    try:
        return S().state(job_id)
    except (KeyError, TypeError):
        raise HTTPException(404, f"no such job: {job_id}")


# ----------------------------------------------------------------------------- health and config (public)
@app.get("/api/health")
def health():
    return {"ok": True, "version": VERSION, "uptime_s": round(time.time() - STARTED)}


@app.get("/api/ready")
def ready():
    """Readiness: can we load the session and write to the state directory? Used by the container health check."""
    try:
        with LOCK:
            s = S()
            probe = os.path.join(HOME, ".write_probe")
            with open(probe, "w") as f:
                f.write("ok")
            os.remove(probe)
            ok, _ = s.engine.ledger.verify()
    except Exception as e:
        return JSONResponse({"ready": False, "error": f"{type(e).__name__}: {e}"}, status_code=503)
    return {"ready": True, "ledger_intact": ok, "llm_mode": LLM.mode, "auth": auth_mode()}


@app.get("/api/config")
def config():
    return {"version": VERSION, "auth": auth_mode(), "roles": LADDER, "sim_controls": sim_controls(), "llm_mode": LLM.mode,
            "llm_provider": LLM.usage()["provider"] if LLM.mode != "off" else None}


@app.get("/api/me")
def me(a: Actor = Depends(reader)):
    return a


@app.get("/api/scenarios")
def list_scenarios(_: Actor = Depends(reader)):
    return [{"id": k, "title": v["title"], "goal": v["goal"], "track": v.get("track")} for k, v in scenarios().items()]


# ----------------------------------------------------------------------------- read models
@app.get("/api/state")
def state(job_id: Optional[str] = Query(default=None), _: Actor = Depends(reader)):
    with LOCK:
        return _state(job_id)


@app.get("/api/jobs")
def jobs(_: Actor = Depends(reader)):
    with LOCK:
        return S().engine.jobs()


@app.get("/api/ledger/verify")
def verify(_: Actor = Depends(reader)):
    with LOCK:
        ok, bad = S().engine.ledger.verify()
        return {"intact": ok, "first_bad_seq": bad}


@app.get("/api/export")
def export(_: Actor = Depends(reader)):
    with LOCK:
        s = S()
        return {"state": s.state(), "ledger": s.engine.ledger.timeline()}


@app.get("/api/report", response_class=PlainTextResponse)
def report(job_id: Optional[str] = Query(default=None), _: Actor = Depends(reader)):
    with LOCK:
        s = S()
        jid = job_id or s.job_id
        r = s.engine.final_report(jid) if jid else None
        if not r:
            raise HTTPException(404, "no report yet")
        return r["output"]["markdown"]


# ----------------------------------------------------------------------------- jobs
@app.post("/api/jobs/preview")
def preview(body: JobIn, _: Actor = Depends(actor)):
    """Plan without starting. Nothing is stored, nothing runs."""
    with LOCK:
        try:
            return S().preview(body.goal)
        except ValueError as e:
            raise HTTPException(422, f"plan rejected: {e}")


@app.post("/api/jobs")
def new_job(body: JobIn, a: Actor = Depends(actor)):
    with LOCK:
        s = S()
        try:
            s.start(body.goal)
        except ValueError as e:
            raise HTTPException(422, f"plan rejected: {e}")
        jlog("job_started", job=s.job_id, by=a.name, role=a.role)
        s.step(0, use_delegate=False)
        return s.state()


@app.post("/api/jobs/start-scenario")
def start_scenario(_: Actor = Depends(sim_only)):
    with LOCK:
        s = S()
        if not s.scenario.get("goal"):
            raise HTTPException(400, "no scenario loaded; reset with a scenario first")
        s.start()
        if s.scenario.get("crash_after_send"):
            s.arm_crash(s.scenario["crash_after_send"])
        s.step(0, use_delegate=False)
        return s.state()


@app.post("/api/jobs/{job_id}/select")
def select_job(job_id: str, _: Actor = Depends(reader)):
    with LOCK:
        try:
            S().select_job(job_id)
        except KeyError:
            raise HTTPException(404, f"no such job: {job_id}")
        return S().state()


@app.post("/api/jobs/{job_id}/cancel")
def cancel(job_id: str, body: DecideIn, a: Actor = Depends(actor)):
    with LOCK:
        if not any(j["id"] == job_id for j in S().engine.jobs()):
            raise HTTPException(404, f"no such job: {job_id}")
        S().engine.cancel(job_id, _by(body, a), body.note)
        return S().state(job_id)


# ----------------------------------------------------------------------------- people's decisions
@app.post("/api/approvals/{item_id}/approve")
def approve(item_id: int, body: ApproveIn, a: Actor = Depends(actor)):
    with LOCK:
        try:
            S().engine.approve(item_id, _by(body, a), body.note, role=a.role, edits=body.edits)
        except ValueError as e:
            raise HTTPException(409, str(e))
        S().step(0)
        return S().state()


@app.post("/api/approvals/{item_id}/reject")
def reject(item_id: int, body: DecideIn, a: Actor = Depends(actor)):
    with LOCK:
        try:
            S().engine.reject(item_id, _by(body, a), body.note, role=a.role)
        except ValueError as e:
            raise HTTPException(409, str(e))
        S().step(0)
        return S().state()


@app.post("/api/escalations/{item_id}/resolve")
def resolve(item_id: int, body: ResolveIn, a: Actor = Depends(actor)):
    with LOCK:
        try:
            S().engine.resolve(item_id, _by(body, a), body.action, body.note, role=a.role)
        except ValueError as e:
            raise HTTPException(409, str(e))
        S().step(0)
        return S().state()


# ----------------------------------------------------------------------------- simulation tools (hidden when FOREMAN_SIM_CONTROLS=0)
@app.post("/api/session/reset")
def reset(body: ResetIn, _: Actor = Depends(sim_only)):
    with LOCK:
        if STATE["session"]:
            STATE["session"].engine.con.close()
        shutil.rmtree(HOME, ignore_errors=True)
        sc = None
        if body.scenario:
            sc = scenarios().get(body.scenario)
            if not sc:
                raise HTTPException(404, "unknown scenario")
        STATE["session"] = Session(HOME, sc, llm=LLM)
        return STATE["session"].state()


@app.post("/api/step")
def step(body: StepIn, _: Actor = Depends(sim_only)):
    with LOCK:
        s = S()
        try:
            s.step(body.days, use_delegate=body.delegate)
        except BaseException as e:  # SimulatedCrash from an armed crash: restart like a real crash
            if type(e).__name__ != "SimulatedCrash":
                raise
            s.crashes += 1
            s.restart()
            s.step(0, use_delegate=body.delegate)
        return s.state()


@app.post("/api/autopilot")
def autopilot(body: AutoIn, _: Actor = Depends(sim_only)):
    with LOCK:
        s = S()
        if not s.job_id:
            raise HTTPException(400, "no job yet")
        info = s.autopilot(max_days=s.engine.now() + body.max_days, use_delegate=body.delegate)
        return {"run": info, **s.state()}


@app.post("/api/restart")
def restart(_: Actor = Depends(sim_only)):
    with LOCK:
        S().restart()
        return S().state()


@app.post("/api/crash/arm")
def arm(body: CrashIn, _: Actor = Depends(sim_only)):
    with LOCK:
        S().arm_crash(body.steps)
        return S().state()


@app.post("/api/events/email")
def inbound_email(body: MailIn, _: Actor = Depends(sim_only)):
    """Inject an inbound email into the running job (manual testing / demo). A real deployment replaces this with a mailbox adapter."""
    with LOCK:
        s = S()
        if not s.job_id:
            raise HTTPException(400, "no job yet")
        from sim.env import parse_reply
        data = {"from": body.sender, "text": body.text,
                "message_id": body.message_id or f"manual-{s.engine.now()}-{uuid.uuid4().hex[:6]}",
                "day": s.engine.now(), **parse_reply(body.text)}
        accepted = s.engine.deliver_event(s.job_id, "reply", data)
        s.step(0)
        return {"accepted": accepted, **s.state()}


# ----------------------------------------------------------------------------- UI
UI = os.path.join(ROOT, "ui")
app.mount("/static", StaticFiles(directory=UI), name="static")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(os.path.join(UI, "index.html"), headers={"Cache-Control": "no-cache"})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "8000")))
