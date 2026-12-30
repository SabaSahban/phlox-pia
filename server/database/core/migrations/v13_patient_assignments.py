"""Use explicit patient assignments across departments, independent of note ownership."""


def migrate(cursor, _db):
    cursor.execute(
        """CREATE TABLE patient_assignments (
            ur_number TEXT NOT NULL REFERENCES patient_profiles(ur_number) ON DELETE CASCADE,
            clinician_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            department TEXT,
            assigned_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
            assigned_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (ur_number, clinician_id)
        )"""
    )
    # Preserve v12 access once. Historical records have no verified department or assigner.
    cursor.execute(
        """INSERT INTO patient_assignments (ur_number, clinician_id)
           SELECT links.ur_number, u.id
           FROM (
               SELECT ur_number, created_by FROM patient_profiles
               UNION
               SELECT ur_number, created_by FROM encounters
           ) links
           JOIN patient_profiles p ON p.ur_number = links.ur_number
           JOIN users u ON u.id = links.created_by
           WHERE u.role = 'clinician' AND p.ur_number != ''"""
    )
    # Profile resets must clear assignments even on connections without FK enforcement.
    cursor.execute(
        """CREATE TRIGGER clear_patient_assignments AFTER DELETE ON patient_profiles
           BEGIN
               DELETE FROM patient_assignments WHERE ur_number = OLD.ur_number;
           END"""
    )
