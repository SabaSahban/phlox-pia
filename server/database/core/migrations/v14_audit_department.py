"""Migration v14: department context on audit_log.

With cross-department patient assignments (v13), an access is only
accountable if the audit row says which department the clinician was
acting for. ``department`` is copied from the actor's patient_assignments
row when the event is written, so later reassignments do not rewrite
history. NULL means no assignment applied (admin, desktop user, or a
request that names no patient).

For assignment changes (PUT /api/note/assignment) ``department`` is the
department being granted and ``target_clinician_id`` the clinician who gains
access, so every grant stays on record even though patient_assignments keeps
only the latest one. Clinician IDs are staff identifiers, not PHI.
Existing rows are not rewritten.
"""


def migrate(cursor, _db):
    """Add department / target_clinician_id columns and index to audit_log."""
    cursor.execute("ALTER TABLE audit_log ADD COLUMN department TEXT")
    cursor.execute("ALTER TABLE audit_log ADD COLUMN target_clinician_id INTEGER")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_audit_department ON audit_log(department)")
