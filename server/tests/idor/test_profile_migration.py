"""Focused migration SQL contract, independent of production data."""

import sqlite3

from server.database.core.migrations.v12_profile_ownership import migrate
from server.database.core.migrations.v13_patient_assignments import migrate as migrate_assignments


def test_profile_creator_backfill_keeps_shared_associations_and_orphans():
    db = sqlite3.connect(":memory:")
    try:
        db.executescript("""
            CREATE TABLE patient_profiles(ur_number TEXT PRIMARY KEY);
            CREATE TABLE encounters(id INTEGER PRIMARY KEY, ur_number TEXT, created_by INTEGER, created_at TEXT);
            INSERT INTO patient_profiles VALUES ('shared'), ('orphan');
            INSERT INTO encounters VALUES (1,'shared',11,'2026-01-01'), (2,'shared',22,'2026-02-01');
        """)
        migrate(db.cursor(), db)
        assert (
            db.execute(
                "SELECT created_by FROM patient_profiles WHERE ur_number='shared'"
            ).fetchone()[0]
            == 11
        )
        assert (
            db.execute(
                "SELECT created_by FROM patient_profiles WHERE ur_number='orphan'"
            ).fetchone()[0]
            is None
        )
        assert (
            db.execute(
                "SELECT COUNT(DISTINCT created_by) FROM encounters WHERE ur_number='shared'"
            ).fetchone()[0]
            == 2
        )
    finally:
        db.close()


def test_v13_preserves_existing_clinicians_without_inventing_departments():
    db = sqlite3.connect(":memory:")
    try:
        db.executescript("""
            CREATE TABLE users(id INTEGER PRIMARY KEY, role TEXT);
            CREATE TABLE patient_profiles(ur_number TEXT PRIMARY KEY, created_by INTEGER);
            CREATE TABLE encounters(ur_number TEXT, created_by INTEGER);
            INSERT INTO users VALUES (11,'clinician'), (22,'clinician'), (33,'admin');
            INSERT INTO patient_profiles VALUES ('shared',11), ('new',22), ('admin',33);
            INSERT INTO encounters VALUES ('shared',11), ('shared',22), ('shared',22);
        """)
        migrate_assignments(db.cursor(), db)
        assert db.execute(
            "SELECT ur_number, clinician_id, department FROM patient_assignments ORDER BY 1, 2"
        ).fetchall() == [("new", 22, None), ("shared", 11, None), ("shared", 22, None)]
        db.execute("DELETE FROM patient_profiles WHERE ur_number='shared'")
        assert db.execute("SELECT ur_number FROM patient_assignments").fetchall() == [("new",)]
    finally:
        db.close()
