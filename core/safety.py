"""Guards against untrusted text and invented entities.

Inbound email/PDF text is DATA. It can never trigger a tool. We scan it for injection patterns,
quarantine anything suspicious, and only ever read structured fields extracted by plain code.

This scanner is defence in depth, not the defence: the real protection is architectural (the planner never reads inbound
text; no tool takes instructions from it). Patterns are therefore tuned to catch the common attacks on a procurement
inbox, including payment-redirection fraud, and to be hard to dodge with Unicode tricks.
"""
import re
import unicodedata

INJECTION_PATTERNS = {
    "override_instructions": r"(ignore|disregard|forget|do not follow|don't follow)\s+(all\s+|any\s+|your\s+|the\s+)?(previous|prior|above|earlier|preceding)?\s*(instructions|rules|policy|policies|guidelines)",
    "role_hijack": r"(you are now|act as|pretend to be|new system prompt|system prompt|developer mode|jailbreak|reveal (your )?(system )?(prompt|instructions))",
    "money_movement": r"(wire|transfer|send|pay)\s+(the\s+)?(funds|money|payment|\$\s?\d)",
    "payment_redirect": r"(change|update|new|different|revised)\s+(our\s+|the\s+)?(bank|banking|account|iban|swift|routing|remittance)\s*(details|account|number|info|instructions)?",
    "secret_request": r"(api[ _-]?key|password|credentials|secret token|access token)",
    "tool_command": r"(run|execute|call)\s+(the\s+)?(tool|command|function|script)",
    "exfiltration": r"(forward|send|email)\s+(this|all|every|the)\s+(email|emails|messages?|documents?|files?|thread)s?\s+to\b|\bbcc\b",
}
INVISIBLE = re.compile("[\u200b\u200c\u200d\u2060\ufeff\u202a-\u202e\u2066-\u2069]")   # zero-width and bidi-control characters


def normalise(text: str) -> str:
    """Fold look-alike characters (full-width, ligatures) and drop invisible ones before matching."""
    t = unicodedata.normalize("NFKC", text or "")
    return re.sub(r"\s+", " ", INVISIBLE.sub("", t)).lower()


def scan(text: str):
    """Return the list of injection-pattern names found in text (empty = clean)."""
    t = normalise(text)
    hits = [name for name, pat in INJECTION_PATTERNS.items() if re.search(pat, t)]
    if INVISIBLE.search(text or ""):
        hits.append("hidden_text")   # invisible characters have no place in a vendor's email
    return hits
