"""
Build or update the database: every file in db/migrations/, in order, once.

    python db/migrate.py          the tables and logins
    python db/migrate.py --seed   the same, plus the example data in db/seed.sql

Needs ADMIN_DATABASE_URL (the owner of the database) and SENTINEL_APP_KEY, the first app's key: only its hash is kept. Sets each
service's password from ENGINE_DB_PASSWORD, AUDITOR_DB_PASSWORD and DASHBOARD_DB_PASSWORD when they are given.
More apps and keys: db/apps.py.
"""

import hashlib
import os
import sys
from pathlib import Path

import psycopg
from psycopg import sql

HERE = Path(__file__).resolve().parent
SERVICES = ("engine", "auditor", "dashboard")
LOCK = 20261227  # any fixed number: two runs at once wait for each other
MIN_KEY_LENGTH = 32


def migrate(address, passwords, seed=False, folder=HERE / "migrations", first_key=None):
    """Apply what is new and return the names of the files applied. first_key: the hash of the key in the settings."""
    applied = []
    with psycopg.connect(address, autocommit=True) as conn:
        conn.execute("SELECT pg_advisory_lock(%s)", (LOCK,))
        conn.execute(
            "CREATE TABLE IF NOT EXISTS public.schema_migrations "
            "(name text PRIMARY KEY, checksum text NOT NULL, applied_at timestamptz NOT NULL DEFAULT now())"
        )
        done = dict(conn.execute("SELECT name, checksum FROM public.schema_migrations").fetchall())

        for file in sorted(folder.glob("*.sql")):
            text = file.read_text()
            checksum = hashlib.sha256(text.encode()).hexdigest()
            if file.name in done:
                if done[file.name] != checksum:
                    raise SystemExit(f"{file.name} changed after it was applied. Undo that, and add a new file instead.")
                continue
            with conn.transaction():  # all of the file, or nothing
                conn.execute(text)
                conn.execute("INSERT INTO public.schema_migrations (name, checksum) VALUES (%s, %s)",
                             (file.name, checksum))
            applied.append(file.name)

        for service, password in passwords.items():
            conn.execute(sql.SQL("ALTER ROLE {} PASSWORD {}").format(
                sql.Identifier(f"sentinel_{service}"), sql.Literal(password)))
        if first_key and not conn.execute("SELECT engine.use_key_from_settings(%s)", (first_key,)).fetchone()[0]:
            print("Warning: the SENTINEL_APP_KEY in .env was revoked, so it doesn't work. For a new one, delete its line and run "
                  "scripts/create-env.sh.", file=sys.stderr)
        if seed:
            with conn.transaction():
                conn.execute((HERE / "seed.sql").read_text())
    return applied


def key_from_settings():
    """The hash of the app key from the environment. Without a good key nothing is started."""
    key = os.environ.get("SENTINEL_APP_KEY", "")
    if len(key) < MIN_KEY_LENGTH:
        raise SystemExit(f"SENTINEL_APP_KEY is missing or shorter than {MIN_KEY_LENGTH} characters. To get one, delete its line in .env and "
                         "run scripts/create-env.sh.")
    return hashlib.sha256(key.encode()).digest()


if __name__ == "__main__":
    first_key = key_from_settings()
    given = {s: os.environ[f"{s.upper()}_DB_PASSWORD"] for s in SERVICES if os.environ.get(f"{s.upper()}_DB_PASSWORD")}
    new = migrate(os.environ["ADMIN_DATABASE_URL"], given, seed="--seed" in sys.argv[1:], first_key=first_key)
    print("Applied: " + ", ".join(new) if new else "The database is up to date.")
