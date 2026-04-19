"""Lightweight schema patches for existing databases (create_all does not ALTER tables)."""

from datetime import datetime
import os
from sqlalchemy import inspect, text
from sqlalchemy.exc import DatabaseError

from .models import db


def ensure_schema() -> None:
    engine = db.engine
    try:
        insp = inspect(engine)
        names = insp.get_table_names()
    except DatabaseError as exc:
        # Common local dev failure mode: corrupted sqlite db file.
        if engine.dialect.name == "sqlite" and "database disk image is malformed" in str(exc).lower():
            db_path = engine.url.database
            if db_path and os.path.isfile(db_path):
                # Release any open SQLAlchemy/SQLite handles before renaming on Windows.
                engine.dispose()
                ts = datetime.utcnow().strftime("%Y%m%d%H%M%S")
                backup = f"{db_path}.corrupt-{ts}"
                try:
                    os.replace(db_path, backup)
                    print(f"Detected corrupted SQLite DB. Moved to: {backup}")
                except PermissionError as lock_exc:
                    raise RuntimeError(
                        "SQLite database is corrupted and currently locked by another process. "
                        f"Close any running Python/Flask app using '{db_path}', then run again."
                    ) from lock_exc
            return
        raise
    dialect = engine.dialect.name
    statements = []

    if "submission" in names:
        cols = {c["name"] for c in insp.get_columns("submission")}
        if "upload_stored_name" not in cols:
            if dialect == "sqlite":
                statements.append(
                    "ALTER TABLE submission ADD COLUMN upload_stored_name VARCHAR(255)"
                )
            else:
                statements.append(
                    "ALTER TABLE submission ADD COLUMN upload_stored_name VARCHAR(255) NULL"
                )
        if "upload_original_name" not in cols:
            if dialect == "sqlite":
                statements.append(
                    "ALTER TABLE submission ADD COLUMN upload_original_name VARCHAR(255)"
                )
            else:
                statements.append(
                    "ALTER TABLE submission ADD COLUMN upload_original_name VARCHAR(255) NULL"
                )

    if "assignment" in names:
        assignment_cols = {c["name"] for c in insp.get_columns("assignment")}
        if "resource_stored_name" not in assignment_cols:
            if dialect == "sqlite":
                statements.append(
                    "ALTER TABLE assignment ADD COLUMN resource_stored_name VARCHAR(255)"
                )
            else:
                statements.append(
                    "ALTER TABLE assignment ADD COLUMN resource_stored_name VARCHAR(255) NULL"
                )
        if "resource_original_name" not in assignment_cols:
            if dialect == "sqlite":
                statements.append(
                    "ALTER TABLE assignment ADD COLUMN resource_original_name VARCHAR(255)"
                )
            else:
                statements.append(
                    "ALTER TABLE assignment ADD COLUMN resource_original_name VARCHAR(255) NULL"
                )

    if not statements:
        return

    with engine.begin() as conn:
        for sql in statements:
            conn.execute(text(sql))
