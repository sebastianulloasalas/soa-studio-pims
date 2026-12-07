"""Capa de datos SQLite (sin dependencias externas; ideal para el plan gratuito)."""
import sqlite3
from contextlib import contextmanager

from .config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
  password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'analista',
  created_at TEXT NOT NULL DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS projects(
  id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT UNIQUE NOT NULL, name TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
  preset TEXT NOT NULL DEFAULT 'blank', framework TEXT NOT NULL DEFAULT 'ISO/IEC 27001:2022', created_by TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS project_controls(
  project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE, control_id TEXT NOT NULL, ord INTEGER NOT NULL DEFAULT 0,
  name TEXT NOT NULL, domain TEXT NOT NULL, domain_label TEXT NOT NULL, family TEXT NOT NULL DEFAULT 'organizacional',
  tipo TEXT NOT NULL DEFAULT '', summary TEXT NOT NULL DEFAULT '', keywords TEXT NOT NULL DEFAULT '',
  refs2013 TEXT NOT NULL DEFAULT '[]', is_new INTEGER NOT NULL DEFAULT 0, catalog TEXT NOT NULL DEFAULT '', extra TEXT NOT NULL DEFAULT '{}',
  PRIMARY KEY(project_id, control_id));
CREATE TABLE IF NOT EXISTS soa(
  project_id INTEGER NOT NULL DEFAULT 1, control_id TEXT NOT NULL, applicable INTEGER NOT NULL DEFAULT 1, justification TEXT NOT NULL DEFAULT '',
  responsible TEXT NOT NULL DEFAULT '', maturity INTEGER NOT NULL DEFAULT 0, target INTEGER NOT NULL DEFAULT 4,
  updated_at TEXT, updated_by TEXT, PRIMARY KEY(project_id, control_id));
CREATE TABLE IF NOT EXISTS evidence(
  id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL DEFAULT 1, control_id TEXT NOT NULL, title TEXT NOT NULL,
  url TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '', created_by TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS snapshots(
  id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL DEFAULT 1, label TEXT NOT NULL, created_by TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now')), data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS documents(
  id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL DEFAULT 1, name TEXT NOT NULL, kind TEXT NOT NULL, uploaded_by TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now')), n_chunks INTEGER NOT NULL DEFAULT 0, source TEXT NOT NULL DEFAULT 'usuario');
CREATE TABLE IF NOT EXISTS doc_chunks(
  id INTEGER PRIMARY KEY AUTOINCREMENT, doc_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  ord INTEGER NOT NULL, page INTEGER, text TEXT NOT NULL, section TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS records(
  id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  kind TEXT NOT NULL, key TEXT NOT NULL, ord INTEGER NOT NULL DEFAULT 0, data TEXT NOT NULL DEFAULT '{}', source TEXT NOT NULL DEFAULT '',
  UNIQUE(project_id, kind, key));
CREATE TABLE IF NOT EXISTS chat_sessions(
  id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE, user_email TEXT NOT NULL,
  title TEXT NOT NULL DEFAULT 'Nueva conversación', created_at TEXT NOT NULL DEFAULT (datetime('now')), updated_at TEXT NOT NULL DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS chat_messages(
  id INTEGER PRIMARY KEY AUTOINCREMENT, session_id INTEGER NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
  role TEXT NOT NULL, text TEXT NOT NULL, payload TEXT, created_at TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS idx_chat_sessions ON chat_sessions(project_id, user_email, updated_at);
CREATE INDEX IF NOT EXISTS idx_chat_messages ON chat_messages(session_id, id);
CREATE TABLE IF NOT EXISTS project_templates(
  id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  filename TEXT NOT NULL, code TEXT NOT NULL DEFAULT '', kind TEXT NOT NULL DEFAULT '', detail TEXT NOT NULL DEFAULT '',
  n_records INTEGER NOT NULL DEFAULT 0, doc_id INTEGER, uploaded_by TEXT, created_at TEXT NOT NULL DEFAULT (datetime('now')));
"""


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(settings.db_path, check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


@contextmanager
def db():
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _cols(c, table):
    return [r[1] for r in c.execute(f"PRAGMA table_info({table})")]


def _migrate(c) -> None:
    """Bases creadas antes de los proyectos: todo pasa al proyecto 1."""
    old_soa = bool(_cols(c, "soa")) and "project_id" not in _cols(c, "soa")
    if old_soa:
        c.execute("ALTER TABLE soa RENAME TO soa_old")
    c.executescript(SCHEMA)
    if old_soa:
        c.execute("INSERT INTO soa(project_id,control_id,applicable,justification,responsible,maturity,target,updated_at,updated_by) "
                  "SELECT 1,control_id,applicable,justification,responsible,maturity,target,updated_at,updated_by FROM soa_old")
        c.execute("DROP TABLE soa_old")
    for table, col, ddl in (("evidence", "project_id", "INTEGER NOT NULL DEFAULT 1"), ("snapshots", "project_id", "INTEGER NOT NULL DEFAULT 1"),
                            ("documents", "project_id", "INTEGER NOT NULL DEFAULT 1"), ("documents", "source", "TEXT NOT NULL DEFAULT 'usuario'"),
                            ("doc_chunks", "section", "TEXT NOT NULL DEFAULT ''")):
        if col not in _cols(c, table):
            c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")


def init_db(control_ids: list[str] | None = None) -> None:
    """Crea/migra el esquema y garantiza el proyecto por defecto (ISO/IEC 27001:2022 base)."""
    with db() as c:
        _migrate(c)
    from .services import projects  # import tardío: evita ciclos

    projects.ensure_default()
