"""Provider-independent protections for the discovery demo.

Counters are shared by sessions on one deployment with persistent local storage.
No credentials are written into cache keys or records.
"""
import hashlib
import json
import os
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from threading import Lock
from services.ai_diagnostics import report

_LOCK = Lock()
EXPIRY = datetime.fromisoformat('2026-12-16T00:00:00+08:00').timestamp()


def guarded_overview(visitor, provider, model, question, records, generate):
    """Reuse complete responses and reserve quota before any new generation."""
    now = time.time()
    if now >= EXPIRY or os.environ.get('RB_DEMO_AI_DISABLED', '').lower() == 'true':
        report('demo_expired' if now >= EXPIRY else 'demo_disabled')
        return []
    payload = json.dumps([provider, model, question, records], sort_keys=True, ensure_ascii=False)
    identity = hashlib.sha256(payload.encode()).hexdigest()
    visitor = hashlib.sha256(str(visitor).encode()).hexdigest()
    day = int(now // 86400)
    path = Path(os.environ.get('RB_DEMO_DB', str(
        Path(__file__).resolve().parents[1] / '.researchbridge' / 'demo.sqlite3')))
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        # Serializes identical requests in this process; SQLite reservations also
        # protect the quota across worker processes sharing this file.
        with _LOCK, sqlite3.connect(path, timeout=3) as db:
            os.chmod(path, 0o600)
            db.execute('CREATE TABLE IF NOT EXISTS results (id TEXT PRIMARY KEY, value TEXT, created REAL)')
            db.execute('CREATE TABLE IF NOT EXISTS usage (day INTEGER, visitor TEXT, count INTEGER, PRIMARY KEY(day,visitor))')
            db.execute('CREATE TABLE IF NOT EXISTS pending (id TEXT PRIMARY KEY, created REAL)')
            db.execute('BEGIN IMMEDIATE')
            cached = db.execute('SELECT value FROM results WHERE id=? AND created>?',
                                (identity, now - 86400)).fetchone()
            if cached:
                return json.loads(cached[0])
            counts = dict(db.execute('SELECT visitor,count FROM usage WHERE day=?', (day,)))
            # A browser vault gets 10 new generations per day, the whole demo 50.
            if counts.get(visitor, 0) >= 10 or sum(counts.values()) >= 50:
                report('visitor_limit' if counts.get(visitor, 0) >= 10 else 'deployment_limit')
                return []
            db.execute('DELETE FROM pending WHERE created<?', (now - 240,))
            if db.execute('SELECT 1 FROM pending WHERE id=?', (identity,)).fetchone():
                report('already_pending')
                return []
            db.execute('INSERT INTO pending VALUES (?,?)', (identity, now))
            db.execute('INSERT INTO usage VALUES (?,?,1) ON CONFLICT(day,visitor) DO UPDATE SET count=count+1',
                       (day, visitor))
            db.commit()
            try:
                result = generate()
                if result:
                    db.execute('INSERT OR REPLACE INTO results VALUES (?,?,?)',
                               (identity, json.dumps(result), time.time()))
                    db.execute('DELETE FROM results WHERE id NOT IN (SELECT id FROM results ORDER BY created DESC LIMIT 128)')
                return result
            finally:
                db.execute('DELETE FROM pending WHERE id=?', (identity,))
                db.execute('DELETE FROM usage WHERE day<?', (day - 1,))
                db.commit()
    except (OSError, sqlite3.Error, ValueError):
        report('storage_failure')
        # If accounting storage fails, preserve source results without new calls.
        return []
