"""Plan validation shared by the engine and the planners (pure functions, no I/O)."""
import re

from .registry import PlanError

VENDOR_ID = re.compile(r"^[VT]-\d+$")


def validate_plan(steps, registry, existing=frozenset(), max_steps=200):
    ids = [s.get("id") for s in steps] if isinstance(steps, list) else []
    if not isinstance(steps, list) or not steps:
        raise PlanError("plan has no steps")
    if len(set(ids)) != len(ids) or any(i in existing for i in ids):
        raise PlanError("duplicate step ids")
    if len(existing) + len(steps) > max_steps:
        raise PlanError(f"plan exceeds {max_steps} steps (runaway expansion guard)")
    for s in steps:
        if not isinstance(s, dict) or "id" not in s or "capability" not in s:
            raise PlanError("each step needs id and capability")
        registry.get(s["capability"])
        if not s.get("rationale"):
            raise PlanError(f"step {s['id']} needs a rationale (the 'why' for the audit trail)")
        for d in s.get("depends_on", []):
            if d not in existing and d not in ids:
                raise PlanError(f"step {s['id']} depends on unknown step {d}")
        for ref in _refs(s.get("inputs", {})) + _refs(s.get("if")):
            target = ref[1:].split(".")[0]
            if target not in ids and target not in existing:
                raise PlanError(f"step {s['id']} references unknown step '{target}'")
    deps = {s["id"]: [d for d in s.get("depends_on", []) if d in ids] for s in steps}
    seen = set()
    while deps:
        free = [i for i, d in deps.items() if all(x in seen for x in d)]
        if not free:
            raise PlanError("plan contains a dependency cycle")
        seen.update(free)
        for i in free:
            del deps[i]


def _refs(v):
    if isinstance(v, str):
        return [v] if v.startswith("$") else []
    if isinstance(v, dict):
        return [r for x in v.values() for r in _refs(x)]
    if isinstance(v, list):
        return [r for x in v for r in _refs(x)]
    return []


def check_entities(steps, known_vendors):
    """Closed-world guard: a plan may only name vendors or team contacts that exist in the directory."""
    def walk(v):
        if isinstance(v, str) and VENDOR_ID.match(v) and v not in known_vendors:
            raise PlanError(f"plan names vendor '{v}' which is not in the project directory (possible invention)")
        if isinstance(v, dict):
            for x in v.values():
                walk(x)
        if isinstance(v, list):
            for x in v:
                walk(x)
    for s in steps:
        walk(s.get("inputs", {}))
