"""SQLite storage. Every piece of agent state lives here, so a restart loses nothing."""
import contextlib
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, goal TEXT, status TEXT, created_at REAL, meta TEXT);
CREATE TABLE IF NOT EXISTS steps(
  job_id TEXT, id TEXT, capability TEXT, inputs TEXT, depends_on TEXT, idem_key TEXT,
  wait_for TEXT, rationale TEXT, status TEXT, approved INTEGER DEFAULT 0,
  attempts INTEGER DEFAULT 0, next_attempt_at REAL DEFAULT 0, result TEXT,
  cond TEXT, run_when TEXT,
  PRIMARY KEY(job_id, id));
CREATE TABLE IF NOT EXISTS ledger(
  seq INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, job_id TEXT, kind TEXT,
  data TEXT, prev_hash TEXT, hash TEXT);
CREATE TABLE IF NOT EXISTS intents(
  idem_key TEXT PRIMARY KEY, job_id TEXT, step_id TEXT, capability TEXT,
  status TEXT, result TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS human_items(
  id INTEGER PRIMARY KEY AUTOINCREMENT, job_id TEXT, step_id TEXT, kind TEXT, level INTEGER,
  reason TEXT, status TEXT, created_at REAL, decided_by TEXT, decided_at REAL, note TEXT, detail TEXT, payload TEXT);
CREATE TABLE IF NOT EXISTS reminders(
  id INTEGER PRIMARY KEY AUTOINCREMENT, job_id TEXT, step_id TEXT, due_at REAL,
  kind TEXT, note TEXT, fired INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS memory(
  job_id TEXT, key TEXT, value TEXT, source TEXT, ts REAL, PRIMARY KEY(job_id, key));
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, job_id TEXT, kind TEXT, data TEXT,
  consumed INTEGER DEFAULT 0, msg_id TEXT);
"""


MIGRATIONS = [("human_items", "payload", "TEXT")]   # (table, column, type): columns added after the first release


def connect(path: str) -> sqlite3.Connection:
    con = sqlite3.connect(path, isolation_level=None, timeout=10, check_same_thread=False)  # callers serialise access (API holds a lock)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA busy_timeout=10000")
    if path != ":memory:":
        con.execute("PRAGMA journal_mode=WAL")      # readers never block the writer; survives a crash mid-write
        con.execute("PRAGMA synchronous=NORMAL")
    con.executescript(SCHEMA)
    for table, col, typ in MIGRATIONS:               # an older database keeps working: add the column once
        if col not in {r["name"] for r in con.execute(f"PRAGMA table_info({table})")}:
            con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")
    return con


@contextlib.contextmanager
def tx(con):
    """Atomic block: state change and its ledger entry commit together or not at all."""
    con.execute("BEGIN")
    try:
        yield
        con.execute("COMMIT")
    except BaseException:
        con.execute("ROLLBACK")
        raise
