"""A shared patient profile must not share clinical notes between departments."""

from server.database.core.connection import get_db


def test_cross_department_visits(api, clinicians, make_patient):
    psychologist, pulmonologist, admin = clinicians
    patient = make_patient(raw_transcription="Psychology notes")
    ur = patient.ur_number

    def assign(clinician, department):
        response = api.put(
            "/api/note/assignment",
            headers=admin.headers,
            json={"ur_number": ur, "clinician_id": clinician.id, "department": department},
        )
        assert response.status_code == 204

    def search(clinician):
        response = api.get("/api/note/search", headers=clinician.headers, params={"q": ur})
        assert response.status_code == 200
        return response.json()

    def save(clinician, record):
        return api.post(
            "/api/note/save", headers=clinician.headers, json={"patientData": record.model_dump()}
        )

    # Neither a new UR nor a known one lets a clinician self-enrol.
    assert save(psychologist, patient).status_code == 404
    assign(psychologist, "Psychology")
    first = save(psychologist, patient)
    assert first.status_code == 200
    first_id = first.json()["id"]
    assert search(pulmonologist) == []
    second_visit = make_patient(
        ur_number=ur, encounter_date="2026-11-10", raw_transcription="Pulmonology notes"
    )
    assert save(pulmonologist, second_visit).status_code == 404

    assign(pulmonologist, "Pulmonology")
    [profile] = search(pulmonologist)
    assert profile["first_name"] == patient.first_name
    assert profile["dob"] == patient.dob
    assert profile["id"] is None and profile["encounter_date"] is None
    assert profile["template_key"] is None and profile["template_data"] == {}
    second = save(pulmonologist, second_visit)
    assert second.status_code == 200
    second_id = second.json()["id"]
    assert first_id != second_id

    for clinician, own, other in [
        (psychologist, first_id, second_id),
        (pulmonologist, second_id, first_id),
    ]:
        assert search(clinician)[0]["id"] == own
        assert api.get(f"/api/note/id/{own}", headers=clinician.headers).status_code == 200
        assert api.get(f"/api/note/id/{other}", headers=clinician.headers).status_code == 404
        letter = api.get(
            "/api/letter/fetch-letter", headers=clinician.headers, params={"noteId": other}
        )
        assert letter.json() == {"letter": None}


def test_same_department_does_not_grant_another_patients_profile(api, clinicians, make_patient):
    alice, bob, admin = clinicians
    first, second = make_patient(), make_patient()
    for clinician, patient in [(alice, first), (bob, second)]:
        response = api.put(
            "/api/note/assignment",
            headers=admin.headers,
            json={
                "ur_number": patient.ur_number,
                "clinician_id": clinician.id,
                "department": "Psychology",
            },
        )
        assert response.status_code == 204
    assert (
        api.get("/api/note/search", headers=bob.headers, params={"q": first.ur_number}).json() == []
    )
    response = api.post(
        "/api/note/consent",
        headers=bob.headers,
        json={"ur_number": first.ur_number, "consented": True},
    )
    assert response.status_code == 404


def test_assignment_requires_admin_and_valid_clinician(api, clinicians, make_patient):
    alice, bob, admin = clinicians
    ur = make_patient().ur_number
    assignment = {"ur_number": ur, "clinician_id": alice.id, "department": "Psychology"}
    for actor in (alice, bob):
        response = api.put("/api/note/assignment", headers=actor.headers, json=assignment)
        assert response.status_code == 403
    for invalid in ({"clinician_id": admin.id}, {"clinician_id": 99999999}):
        response = api.put("/api/note/assignment", headers=admin.headers, json=assignment | invalid)
        assert response.status_code == 404
    with get_db().read() as cursor:
        assert not cursor.execute(
            "SELECT 1 FROM patient_profiles WHERE ur_number = ?", (ur,)
        ).fetchone()
