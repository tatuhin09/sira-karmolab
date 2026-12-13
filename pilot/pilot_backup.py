"""Create or restore an isolated pilot SQLite snapshot without overwriting files."""
import argparse
from contextlib import closing
import os
from pathlib import Path

from pilot import PILOT_ID, SUPPORTED_SCHEMA_VERSIONS, connect


def check(db):
    if (db.execute("PRAGMA application_id").fetchone()[0] != PILOT_ID
            or db.execute("PRAGMA user_version").fetchone()[0] not in SUPPORTED_SCHEMA_VERSIONS):
        raise ValueError("Not a supported pilot database")
    if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
        raise ValueError("Pilot database failed integrity check")


def snapshot(source, destination, *, restore=False):
    dest = Path(destination).resolve()
    with closing(connect(source, "ro")) as src:
        check(src)
        os.close(os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
        try:
            with closing(connect(dest)) as out:
                src.backup(out)
                check(out)
                if restore:
                    with out:
                        out.execute("DELETE FROM account_sessions")
                    out.execute("PRAGMA journal_mode=WAL")
        except Exception:
            dest.unlink(missing_ok=True)
            raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("backup", "restore"))
    parser.add_argument("source")
    parser.add_argument("destination")
    args = parser.parse_args()
    snapshot(args.source, args.destination, restore=args.operation == "restore")
    print("Pilot snapshot verified; no existing files were changed.")
