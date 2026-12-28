"""
The admin's command for apps, their keys and their limits (issue 44, US1).

    docker compose run --rm migrate python /db/apps.py add shop           a new app and its first key
    docker compose run --rm migrate python /db/apps.py key shop           one more key: change over to it, then revoke the old one
    docker compose run --rm migrate python /db/apps.py revoke 3           that key stops working within 60 seconds
    docker compose run --rm migrate python /db/apps.py limits shop --behaviour 300 --questions 50 --sessions 20
    docker compose run --rm migrate python /db/apps.py list

Every change is a function in the database (db/migrations/0013_apps.sql) that this command only calls, so that a screen can do the same later
(D-085). A key is made here and shown once: the database gets its hash. Needs ADMIN_DATABASE_URL, the owner of the database.
"""

import argparse
import hashlib
import os
import secrets
import sys

import psycopg

LIST = """
    SELECT a.app, a.behaviour_per_second, a.questions_per_second, a.sessions_per_second, k.id, k.from_settings,
        to_char(k.created_at, 'YYYY-MM-DD HH24:MI'), to_char(k.revoked_at, 'YYYY-MM-DD HH24:MI')
    FROM engine.apps a LEFT JOIN engine.app_keys k USING (app) ORDER BY a.created_at, a.app, k.id
"""


def call(conn, function, *values):
    marks = ", ".join(["%s"] * len(values))
    return conn.execute(f"SELECT engine.{function}({marks})", values).fetchone()[0]


def new_key(conn, app):
    key = f"sentinel_{secrets.token_urlsafe(32)}"
    number = call(conn, "add_key", app, hashlib.sha256(key.encode()).digest())
    conn.commit()  # only a key that works is shown
    print(f"Key {number} of the app {app}. It is shown only now, so put it in the settings of the app's backend:\n\n{key}\n")


def add(conn, args):
    call(conn, "add_app", args.app)
    new_key(conn, args.app)


def key(conn, args):
    new_key(conn, args.app)


def revoke(conn, args):
    if not call(conn, "revoke_key", args.key):
        raise SystemExit(f"There is no key {args.key} that still works. See: list")
    print(f"Key {args.key} is revoked. The engine stops taking it within 60 seconds.")


def limits(conn, args):
    asked = (args.behaviour, args.questions, args.sessions)
    if asked == (None, None, None):
        raise SystemExit("Say which limit to change: --behaviour, --questions or --sessions")
    if not call(conn, "set_limits", args.app, *asked):
        raise SystemExit(f"There is no app {args.app}")
    print(f"The new limits of {args.app} count within 60 seconds.")


def show(conn, args):
    last = None
    for app, behaviour, questions, sessions, number, from_settings, made, revoked in conn.execute(LIST):
        if app != last:
            print(f"{app}: at most {behaviour} batches of behaviour, {questions} questions and {sessions} new sessions (and as many proofs) a second")
            last = app
        if number is None:
            print("    no key")
        else:
            print(f"    key {number}, made {made}" + (", from .env" if from_settings else "") + (f", revoked {revoked}" if revoked else ""))


def read_words():
    parser = argparse.ArgumentParser(description="Apps, their keys and their limits")
    commands = parser.add_subparsers(required=True, metavar="add | key | revoke | limits | list")
    for name, does, what in ((add, "add", "a new app and its first key"), (key, "key", "one more key for an app"),
                             (limits, "limits", "how much an app may send in a second")):
        command = commands.add_parser(does, help=what)
        command.add_argument("app", help="small letters, digits and '-', for example my-shop")
        command.set_defaults(does=name)
    for option in ("--behaviour", "--questions", "--sessions"):
        command.add_argument(option, type=int)
    command = commands.add_parser("revoke", help="stop a key")
    command.add_argument("key", type=int, help="its number, from list")
    command.set_defaults(does=revoke)
    commands.add_parser("list", help="all apps, limits and keys").set_defaults(does=show)
    return parser.parse_args()


def main():
    args = read_words()
    try:
        with psycopg.connect(os.environ["ADMIN_DATABASE_URL"], connect_timeout=10) as conn:
            args.does(conn, args)
    except psycopg.errors.UniqueViolation:
        raise SystemExit(f"The app {args.app} exists already")
    except psycopg.errors.ForeignKeyViolation:
        raise SystemExit(f"There is no app {args.app}")
    except psycopg.errors.CheckViolation as e:
        if e.diag.constraint_name == "apps_app_check":
            raise SystemExit("The name of an app starts with a small letter, and has at most 40 small letters, digits and '-'")
        raise SystemExit("A limit is a number above 0")
    except psycopg.OperationalError as e:
        raise SystemExit(f"The database can't be reached: {e}")
    except psycopg.Error as e:  # such as a number that is too big
        raise SystemExit(f"The database refused: {e.diag.message_primary}")


if __name__ == "__main__":
    sys.exit(main())
