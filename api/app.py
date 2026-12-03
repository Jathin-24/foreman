"""FastAPI service + static UI. One Session per process (simulation home in $FOREMAN_HOME).

Run:  uvicorn api.app:app --port 8000      then open http://localhost:8000
Set FOREMAN_API_KEY to require an X-API-Key header on every state-changing call.
"""
import glob
import json
import os
import shutil
import threading
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from agent.llm import LLMClient
from agent.session import Session

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = os.environ.get("FOREMAN_HOME", os.path.join(ROOT, "runtime"))
LOCK = threading.RLock()
STATE = {"session": None}
app = FastAPI(title="Foreman - Amber Computer for construction", version="1.0")
LLM = LLMClient()


def scenarios():
    out = {}
    for p in sorted(glob.glob(os.path.join(ROOT, "scenarios", "*.json"))):
        with open(p) as f:
            d = json.load(f)
        out[d["id"]] = d
    return out


def auth(x_api_key: Optional[str] = Header(default=None)):
    key = os.environ.get("FOREMAN_API_KEY")
    if key and x_api_key != key:
        raise HTTPException(401, "missing or wrong X-API-Key")


def S() -> Session:
    if STATE["session"] is None:
        STATE["session"] = Session(HOME, None, llm=LLM)
    return STATE["session"]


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
    by: str = Field(default="project_manager", max_length=60)
    note: str = Field(default="", max_length=500)


class ResolveIn(DecideIn):
    action: str = Field(pattern="^(retry|accept|skip|abort)$")


class MailIn(BaseModel):
    sender: str = Field(alias="from", max_length=120)
    text: str = Field(max_length=5000)
    message_id: Optional[str] = Field(default=None, max_length=80)

    model_config = {"populate_by_name": True}


class CrashIn(BaseModel):
    steps: list[str]


@app.get("/api/health")
def health():
    return {"ok": True, "llm_mode": LLM.mode}


@app.get("/api/scenarios")
def list_scenarios():
    return [{"id": k, "title": v["title"], "goal": v["goal"], "track": v.get("track")} for k, v in scenarios().items()]


@app.post("/api/session/reset", dependencies=[Depends(auth)])
def reset(body: ResetIn):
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


@app.get("/api/state")
def state():
    with LOCK:
        return S().state()


@app.post("/api/jobs", dependencies=[Depends(auth)])
def new_job(body: JobIn):
    with LOCK:
        s = S()
        try:
            s.start(body.goal)
        except ValueError as e:
            raise HTTPException(422, f"plan rejected: {e}")
        s.step(0, use_delegate=False)
        return s.state()


@app.post("/api/jobs/start-scenario", dependencies=[Depends(auth)])
def start_scenario():
    with LOCK:
        s = S()
        if not s.scenario.get("goal"):
            raise HTTPException(400, "no scenario loaded; reset with a scenario first")
        s.start()
        if s.scenario.get("crash_after_send"):
            s.arm_crash(s.scenario["crash_after_send"])
        s.step(0, use_delegate=False)
        return s.state()


@app.post("/api/step", dependencies=[Depends(auth)])
def step(body: StepIn):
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


@app.post("/api/autopilot", dependencies=[Depends(auth)])
def autopilot(body: AutoIn):
    with LOCK:
        s = S()
        if not s.job_id:
            raise HTTPException(400, "no job yet")
        info = s.autopilot(max_days=s.engine.now() + body.max_days, use_delegate=body.delegate)
        return {"run": info, **s.state()}


@app.post("/api/restart", dependencies=[Depends(auth)])
def restart():
    with LOCK:
        S().restart()
        return S().state()


@app.post("/api/crash/arm", dependencies=[Depends(auth)])
def arm(body: CrashIn):
    with LOCK:
        S().arm_crash(body.steps)
        return S().state()


@app.post("/api/approvals/{item_id}/approve", dependencies=[Depends(auth)])
def approve(item_id: int, body: DecideIn):
    with LOCK:
        try:
            S().engine.approve(item_id, body.by, body.note)
        except ValueError as e:
            raise HTTPException(409, str(e))
        S().step(0)
        return S().state()


@app.post("/api/approvals/{item_id}/reject", dependencies=[Depends(auth)])
def reject(item_id: int, body: DecideIn):
    with LOCK:
        try:
            S().engine.reject(item_id, body.by, body.note)
        except ValueError as e:
            raise HTTPException(409, str(e))
        S().step(0)
        return S().state()


@app.post("/api/escalations/{item_id}/resolve", dependencies=[Depends(auth)])
def resolve(item_id: int, body: ResolveIn):
    with LOCK:
        try:
            S().engine.resolve(item_id, body.by, body.action, body.note)
        except ValueError as e:
            raise HTTPException(409, str(e))
        S().step(0)
        return S().state()


@app.post("/api/jobs/{job_id}/cancel", dependencies=[Depends(auth)])
def cancel(job_id: str, body: DecideIn):
    with LOCK:
        S().engine.cancel(job_id, body.by, body.note)
        return S().state()


@app.post("/api/events/email", dependencies=[Depends(auth)])
def inbound_email(body: MailIn):
    """Inject an inbound email into the running job (manual testing / demo)."""
    with LOCK:
        s = S()
        if not s.job_id:
            raise HTTPException(400, "no job yet")
        from sim.env import parse_reply
        data = {"from": body.sender, "text": body.text, "message_id": body.message_id or f"manual-{s.engine.now()}-{abs(hash(body.text)) % 9999}",
                "day": s.engine.now(), **parse_reply(body.text)}
        accepted = s.engine.deliver_event(s.job_id, "reply", data)
        s.step(0)
        return {"accepted": accepted, **s.state()}


@app.get("/api/ledger/verify")
def verify():
    with LOCK:
        ok, bad = S().engine.ledger.verify()
        return {"intact": ok, "first_bad_seq": bad}


@app.get("/api/export")
def export():
    with LOCK:
        s = S()
        return {"state": s.state(), "ledger": s.engine.ledger.timeline()}


@app.get("/api/report", response_class=PlainTextResponse)
def report():
    with LOCK:
        s = S()
        r = s.engine.final_report(s.job_id) if s.job_id else None
        if not r:
            raise HTTPException(404, "no report yet")
        return r["output"]["markdown"]


@app.get("/")
def index():
    return FileResponse(os.path.join(ROOT, "ui", "index.html"))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "8000")))
