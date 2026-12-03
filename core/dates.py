"""Simulation calendar: day 0 = 2026-12-02 (the day the hackathon brief was written)."""
from datetime import date, timedelta

BASE = date(2026, 12, 2)


def to_day(iso: str) -> int:
    return (date.fromisoformat(iso) - BASE).days


def to_iso(day) -> str:
    return (BASE + timedelta(days=int(round(day)))).isoformat()
