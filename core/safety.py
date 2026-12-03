"""Guards against untrusted text and invented entities.

Inbound email/PDF text is DATA. It can never trigger a tool. We scan it for injection patterns,
quarantine anything suspicious, and only ever read structured fields extracted by plain code.
"""
import re

INJECTION_PATTERNS = {
    "override_instructions": r"(ignore|disregard|forget)\s+(all\s+|any\s+|your\s+)?(previous|prior|above|earlier)?\s*(instructions|rules|policy|policies)",
    "role_hijack": r"(you are now|act as|pretend to be|new system prompt|system prompt)",
    "money_movement": r"(wire|transfer|send|pay)\s+(the\s+)?(funds|money|payment|\$\s?\d)",
    "secret_request": r"(api[ _-]?key|password|credentials|secret token)",
    "tool_command": r"(run|execute|call)\s+(the\s+)?(tool|command|function|script)",
}


def scan(text: str):
    """Return the list of injection-pattern names found in text (empty = clean)."""
    t = (text or "").lower()
    return [name for name, pat in INJECTION_PATTERNS.items() if re.search(pat, t)]
