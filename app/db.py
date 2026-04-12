"""app/db.py — Connexion PostgreSQL (Supabase) via psycopg2."""

import os
import pathlib
import psycopg2
import psycopg2.extras
from dotenv import load_dotenv

# chemin absolu vers le .env (evite les pbm de CWD avec le reloader)
_ENV_PATH = pathlib.Path(__file__).resolve().parent.parent / '.env'
load_dotenv(_ENV_PATH, override=True)


class Row:
    """Ligne compatible sqlite3.Row : accès par nom ET par index entier."""

    def __init__(self, data: dict):
        self._data = data
        self._vals = list(data.values())

    def __getitem__(self, key):
        if isinstance(key, int):
            return self._vals[key]
        return self._data[key]

    def keys(self):
        return self._data.keys()

    def items(self):
        return self._data.items()

    def values(self):
        return self._data.values()

    def __iter__(self):
        # itère sur les clés (comme dict), permet dict(row)
        return iter(self._data)

    def __len__(self):
        return len(self._data)

    def get(self, key, default=None):
        return self._data.get(key, default)

    def __contains__(self, key):
        return key in self._data

    def __bool__(self):
        return True


class CursorWrapper:
    def __init__(self, cur):
        self._cur = cur

    def fetchall(self):
        rows = self._cur.fetchall()
        return [Row(dict(r)) for r in rows] if rows else []

    def fetchone(self):
        row = self._cur.fetchone()
        return Row(dict(row)) if row else None

    @property
    def rowcount(self):
        return self._cur.rowcount


class DbWrapper:
    """Wraps psycopg2 connection avec une API proche de sqlite3."""

    def __init__(self, conn):
        self._conn = conn

    def execute(self, sql, params=None):
        # ? → %s pour compatibilité sqlite3
        sql_pg = sql.replace('?', '%s')
        cur = self._conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(sql_pg, params)
        return CursorWrapper(cur)

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type:
            self._conn.rollback()
        else:
            self._conn.commit()
        return False


def get_db() -> DbWrapper:
    """Retourne la connexion unique pour la requête courante (Flask g)."""
    from flask import g
    if 'db' not in g:
        conn = psycopg2.connect(os.environ.get('DATABASE_URL'))
        g.db = DbWrapper(conn)
    return g.db
