"""MCP server: lets Amber (or any MCP client) call Foreman's specialists and run jobs.

Safety by design:
  * Read-only specialists are exposed directly as tools (bid.level -> bid_level, risk.assess -> risk_assess, ...).
  * Irreversible actions (emails, purchase orders) are NOT exposed. They can only happen inside a job, where the
    policy engine requires human approval. There is deliberately no 'approve' tool: approvals are for people.
  * Every answer carries sources and a confidence; below the floor it returns needs_human=true instead of guessing.

Run (stdio):   python -m mcp_server.server
Run (HTTP):    python -m mcp_server.server --http --port 8765
"""
import json
import os
import sys

from mcp.server.fastmcp import FastMCP

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from agent.session import Session  # noqa: E402
from core.engine import Ctx  # noqa: E402


def build_server(session: Session) -> FastMCP:
    mcp = FastMCP("foreman-amber-computer")
    floor = session.engine.policy["min_confidence"]

    def make(cap):
        def tool(inputs: dict) -> dict:
            ctx = Ctx("mcp-direct", session.engine.now(), "mcp", "mcp", session.engine)
            try:
                res = cap.fn(inputs, ctx)
            except Exception as e:
                return {"ok": False, "error": f"{type(e).__name__}: {e}", "needs_human": True}
            conf = res.get("confidence")
            return {"ok": True, "capability": cap.name, "output": res.get("output"), "sources": res.get("sources", []),
                    "confidence": conf, "needs_human": bool(res.get("escalate")) or (conf is not None and conf < floor),
                    "note": res.get("escalate")}
        tool.__name__ = cap.name.replace(".", "_")
        desc = f"{cap.description}. Inputs: {json.dumps(cap.inputs or {})}. Pass them as the 'inputs' object."
        mcp.tool(name=tool.__name__, description=desc)(tool)

    skip = {"report.compose", "plan.chase_fanout", "plan.bid_fanout", "plan.po_fanout", "conductor.decide", "mail.compose_po"}  # job-internal macros
    for cap in session.registry._caps.values():
        if cap.reversibility == "read_only" and cap.name not in skip:
            make(cap)

    @mcp.tool(description="Hand Amber a job in plain English. It is planned, validated and started; irreversible steps wait for human approval.")
    def amber_submit_job(goal: str) -> dict:
        jid = session.start(goal)
        session.step(0)
        snap = session.engine.snapshot(jid)
        return {"job_id": jid, "status": snap["job"]["status"], "planner": snap["job"]["meta"],
                "steps": [{"id": s["id"], "capability": s["capability"], "status": s["status"], "why": s["rationale"]} for s in snap["steps"]]}

    @mcp.tool(description="Advance simulated time by N days (default 0) and run the agent; returns the job status.")
    def amber_run(days: float = 0.0) -> dict:
        session.step(days)
        snap = session.engine.snapshot(session.job_id)
        return {"status": snap["job"]["status"], "day": snap["day"], "pending_human_items": len(snap["inbox"])}

    @mcp.tool(description="Status, step list, pending human decisions and memory for a job.")
    def amber_job_status(job_id: str = "") -> dict:
        return session.engine.snapshot(job_id or session.job_id)

    @mcp.tool(description="List approvals and escalations waiting for a human. (Approving is a human action and is not exposed here.)")
    def amber_pending_approvals() -> list:
        return session.engine.inbox()

    @mcp.tool(description="The final markdown report of a job, with sources, once available.")
    def amber_report(job_id: str = "") -> dict:
        r = session.engine.final_report(job_id or session.job_id)
        return {"available": bool(r), "markdown": r["output"]["markdown"] if r else None, "sources": r["sources"] if r else []}

    @mcp.tool(description="The tamper-evident audit log of a job.")
    def amber_ledger(job_id: str = "") -> dict:
        ok, bad = session.engine.ledger.verify()
        return {"intact": ok, "entries": session.engine.ledger.timeline(job_id or session.job_id)}

    return mcp


if __name__ == "__main__":
    home = os.environ.get("FOREMAN_HOME", os.path.join(ROOT, "runtime_mcp"))
    server = build_server(Session(home))
    if "--http" in sys.argv:
        port = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8765
        server.settings.port = port
        server.run(transport="streamable-http")
    else:
        server.run()
