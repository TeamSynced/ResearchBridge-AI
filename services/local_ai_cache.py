"""Bounded local-only cache for source-grounded model responses."""
import hashlib,os,sqlite3,time
from pathlib import Path


def connection():
    path=Path(os.environ.get('RB_LOCAL_AI_CACHE_PATH',str(Path(__file__).resolve().parents[1]/'.researchbridge'/'ai-cache.sqlite3')))
    path.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(path,timeout=2)
    os.chmod(path,0o600)
    db.execute('CREATE TABLE IF NOT EXISTS responses (key TEXT PRIMARY KEY, value TEXT NOT NULL, created REAL NOT NULL)')
    return db


def read(payload):
    try:
        with connection() as db:
            row=db.execute('SELECT value FROM responses WHERE key=? AND created>?',
                (hashlib.sha256(payload.encode()).hexdigest(),time.time()-86400)).fetchone()
        return row[0] if row else None
    except (OSError,sqlite3.Error):return None


def write(payload,value):
    try:
        with connection() as db:
            db.execute('INSERT OR REPLACE INTO responses VALUES (?,?,?)',
                (hashlib.sha256(payload.encode()).hexdigest(),value,time.time()))
            db.execute('DELETE FROM responses WHERE key NOT IN (SELECT key FROM responses ORDER BY created DESC LIMIT 128)')
    except (OSError,sqlite3.Error):pass
