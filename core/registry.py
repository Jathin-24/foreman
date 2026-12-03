"""Capability registry: every tool or specialist is a Capability. Add one = register one."""
from dataclasses import dataclass
from typing import Callable, Optional


class ToolError(Exception):
    """A tool failed in a way that may succeed on retry."""


class FatalToolError(Exception):
    """A tool refused on business grounds (unknown vendor, over budget...). Retrying cannot help: ask a human."""


class PlanError(ValueError):
    """The plan is invalid (unknown capability, cycle, missing rationale...)."""


@dataclass
class Capability:
    name: str
    fn: Callable                      # fn(inputs: dict, ctx) -> {"output":..., "sources":[...], "confidence":0-1}
    reversibility: str                # read_only | reversible | irreversible
    description: str = ""
    lookup: Optional[Callable] = None  # lookup(idem_key) -> prior result or None (crash recovery)
    inputs: Optional[dict] = None      # {param: description} shown to the planner
    describe: Optional[Callable] = None  # describe(inputs) -> plain-English sentence shown on approval cards


class Registry:
    def __init__(self):
        self._caps = {}

    def register(self, cap: Capability):
        self._caps[cap.name] = cap

    def get(self, name):
        if name not in self._caps:
            raise PlanError(f"unknown capability: {name}")
        return self._caps[name]

    def manifest(self):
        return [{"name": c.name, "reversibility": c.reversibility, "description": c.description,
                 "inputs": c.inputs or {}} for c in self._caps.values()]

    def names(self):
        return list(self._caps)
