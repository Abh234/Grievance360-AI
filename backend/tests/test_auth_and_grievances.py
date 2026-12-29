def auth(client, email: str, portal: str) -> dict:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": "Demo@12345", "portal": portal})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_health_reports_all_three_official_files_present(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["missing_datasets"] == []


def test_login_and_role_portals(client):
    citizen = client.post("/api/v1/auth/login", json={"email": "citizen@grievance360.demo", "password": "Demo@12345", "portal": "citizen"})
    officer = client.post("/api/v1/auth/login", json={"email": "officer@grievance360.demo", "password": "Demo@12345", "portal": "staff"})
    admin = client.post("/api/v1/auth/login", json={"email": "admin@grievance360.demo", "password": "Demo@12345", "portal": "staff"})
    assert citizen.status_code == 200
    assert officer.status_code == 200
    assert admin.status_code == 200
    assert citizen.json()["user"]["role"] == "CITIZEN"
    wrong_portal = client.post("/api/v1/auth/login", json={"email": "citizen@grievance360.demo", "password": "Demo@12345", "portal": "staff"})
    assert wrong_portal.status_code == 403


def test_citizen_cannot_open_admin_users(client):
    response = client.get("/api/v1/admin/users", headers=auth(client, "citizen@grievance360.demo", "citizen"))
    assert response.status_code == 403


def test_register_and_otp(client):
    created = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Test Citizen",
            "email": "new.citizen@grievance360.demo",
            "mobile": "9111111111",
            "password": "Demo@12345",
            "district": "Demo District",
            "preferred_language": "hi",
            "consent": True,
        },
    )
    assert created.status_code == 201
    otp = created.json()["demo_otp"]
    blocked = client.post("/api/v1/auth/login", json={"email": "new.citizen@grievance360.demo", "password": "Demo@12345", "portal": "citizen"})
    assert blocked.status_code == 403
    verified = client.post("/api/v1/auth/verify-otp", json={"email": "new.citizen@grievance360.demo", "otp": otp})
    assert verified.status_code == 200
    signed_in = client.post("/api/v1/auth/login", json={"email": "new.citizen@grievance360.demo", "password": "Demo@12345", "portal": "citizen"})
    assert signed_in.status_code == 200


def test_draft_does_not_create_a_grievance(client):
    headers = auth(client, "citizen@grievance360.demo", "citizen")
    before = client.get("/api/v1/grievances", headers=headers).json()["total"]
    draft = client.post(
        "/api/v1/grievances/draft",
        headers=headers,
        json={"text": "पाणी गळती आहे near the school tap in Ward 12 for three days", "district": "Demo District", "village_ward": "Ward 12", "language": "mr"},
    )
    assert draft.status_code == 200
    body = draft.json()
    assert body["ready_to_confirm"] is True
    assert body["category_code"] == "C003"
    assert isinstance(body.get("similar_cases"), list)
    assert len(body["similar_cases"]) > 0
    after = client.get("/api/v1/grievances", headers=headers).json()["total"]
    assert after == before


def test_historical_dataset_and_rag_search(client):
    headers = auth(client, "officer@grievance360.demo", "staff")
    catalog = client.get("/api/v1/grievances/history?limit=10", headers=headers)
    assert catalog.status_code == 200
    assert catalog.json()["total"] == 800
    rag = client.get("/api/v1/grievances/history?q=pipeline+leakage+water&category_code=C003&limit=4", headers=headers)
    assert rag.status_code == 200
    assert rag.json()["mode"] == "rag_similarity"
    assert len(rag.json()["items"]) == 4
    assert rag.json()["items"][0]["source_id"].startswith("GRV-")


def test_confirmation_creates_reference_and_routes_water_complaint(client):
    headers = auth(client, "citizen@grievance360.demo", "citizen")
    denied = client.post(
        "/api/v1/grievances",
        headers=headers,
        json={"text": "Water pipeline is leaking near the school tap in Ward 12", "district": "Demo District", "village_ward": "Ward 12", "confirmed": False},
    )
    assert denied.status_code == 400
    created = client.post(
        "/api/v1/grievances",
        headers=headers,
        json={"text": "Water pipeline is leaking near the school tap in Ward 12", "district": "Demo District", "village_ward": "Ward 12", "confirmed": True, "priority": "Medium"},
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["reference_number"].startswith("GRV-")
    assert body["status"] == "ASSIGNED"
    assert body["is_sensitive"] is False
    tracked = client.get(f"/api/v1/grievances/track/{body['reference_number']}", headers=headers)
    assert tracked.status_code == 200
    assert tracked.json()["timeline"]


def test_sensitive_complaint_is_held_and_identity_is_hidden(client):
    headers = auth(client, "citizen@grievance360.demo", "citizen")
    categories = client.get("/api/v1/categories", headers=headers).json()
    sensitive = next(item for item in categories if item["code"] == "C017")
    created = client.post(
        "/api/v1/grievances",
        headers=headers,
        json={
            "text": "An official demanded money during my certificate visit and I want my identity hidden.",
            "district": "Demo District",
            "village_ward": "Ward 4",
            "category_id": sensitive["id"],
            "confirmed": True,
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["status"] == "AWAITING_REVIEW"
    assert body["hide_identity"] is True
    officer_headers = auth(client, "officer@grievance360.demo", "staff")
    visible = client.get(f"/api/v1/grievances/{body['id']}", headers=officer_headers)
    assert visible.status_code == 200
    assert visible.json()["citizen_name"] == "Protected identity"
    assert visible.json()["citizen_mobile"] is None
    closed = client.patch(f"/api/v1/grievances/{body['id']}/status", headers=officer_headers, json={"to_status": "RESOLVED", "remarks": "closing"})
    assert closed.status_code == 400


def test_dispute_reopens_resolved_complaint(client):
    headers = auth(client, "citizen2@grievance360.demo", "citizen")
    listing = client.get("/api/v1/grievances?status=RESOLVED", headers=headers).json()
    grievance_id = listing["items"][0]["id"]
    response = client.post("/api/v1/grievances/" + grievance_id + "/dispute", headers=headers, json={"reason": "The street lights are still off after the closure note.", "evidence_note": "Photo withheld in demo"})
    assert response.status_code == 201, response.text
    assert response.json()["status"] == "REOPENED"


def test_public_tracking_uses_reference_and_mobile(client):
    found = client.post("/api/v1/public/track", json={"reference_number": "GRV-2026-001001", "mobile": "9000000003"})
    assert found.status_code == 200
    assert found.json()["status"] == "ASSIGNED"
    missing = client.post("/api/v1/public/track", json={"reference_number": "GRV-2026-001001", "mobile": "0000000000"})
    assert missing.status_code == 404
