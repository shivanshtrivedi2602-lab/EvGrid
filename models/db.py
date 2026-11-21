
"""Database layer: one MySQL connection per request + small helpers."""
from contextlib import contextmanager
import pymysql
import os
from flask import current_app, g


def get_db():
    if "db" not in g:
        cfg = current_app.config

        ssl_config = None
        if cfg["DB_HOST"] != "localhost":
            ssl_config = {
                "ca": os.path.join(
                    os.path.dirname(os.path.dirname(__file__)),
                    "certs", "ca.pem"
                )
            }

        g.db = pymysql.connect(
            host=cfg["DB_HOST"],
            port=cfg["DB_PORT"],
            user=cfg["DB_USER"],
            password=cfg["DB_PASSWORD"],
            database=cfg["DB_NAME"],
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=True,
            init_command="SET time_zone = '+05:30'",
            ssl=ssl_config
        )
    return g.db


def close_db(exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def fetch_all(sql, args=None):
    with get_db().cursor() as cur:
        cur.execute(sql, args)
        return cur.fetchall()


def fetch_one(sql, args=None):
    with get_db().cursor() as cur:
        cur.execute(sql, args)
        return cur.fetchone()


def execute(sql, args=None):
    """Run INSERT/UPDATE/DELETE; returns last inserted id."""
    with get_db().cursor() as cur:
        cur.execute(sql, args)
        return cur.lastrowid


@contextmanager
def transaction():
    conn = get_db()
    conn.autocommit(False)
    cur = conn.cursor()
    try:
        yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.autocommit(True)
