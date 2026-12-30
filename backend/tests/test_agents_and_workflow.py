def auth(client, email: str, portal: str) -> dict:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": "Demo@12345", "portal": portal})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_health_reports_langgraph_and_faiss(client):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["langgraph"] == "enabled"
    assert isinstance(body["faiss_vector_store"], bool)
    assert body["ai_mode"] in ("gemini-langgraph", "langgraph-gemini", "langgraph-deterministic-fallback")


def test_ai_analyze_and_clarify_do_not_create_grievance(client):
    headers = auth(client, "citizen@grievance360.demo", "citizen")
    before = client.get("/api/v1/grievances", headers=headers).json()["total"]

    clarify = client.post(
        "/api/v1/ai/clarify",
        headers=headers,
        json={"text": "water leak", "district": "", "language": "en"},
    )
    assert clarify.status_code == 200
    c_body = clarify.json()
    assert c_body["ready_to_confirm"] is False
    assert len(c_body["missing_fields"]) >= 1
    assert len(c_body["clarification_questions"]) >= 1

    analyze = client.post(
        "/api/v1/ai/analyze",
        headers=headers,
        json={
            "text": "Drinking water pipeline leakage near Ward 7 school for four days",
            "district": "Pune",
            "taluka": "Haveli",
            "village_ward": "Ward 7",
            "language": "en",
        },
    )
    assert analyze.status_code == 200
    a_body = analyze.json()
    assert a_body["workflow_id"].startswith("wf-")
    assert a_body["category_code"] == "C003"
    assert a_body["is_sensitive"] is False
    assert a_body["policy_rule"] == "ROUTINE_ROUTING_ALLOWED"
    assert len(a_body["similar_cases"]) > 0
    assert a_body["sla_risk"]["risk_level"] in ("LOW", "MEDIUM", "HIGH")

    after = client.get("/api/v1/grievances", headers=headers).json()["total"]
    assert after == before


def test_langgraph_routine_vs_sensitive_and_workflow_traces_rbac(client):
    citizen_headers = auth(client, "citizen@grievance360.demo", "citizen")
    officer_headers = auth(client, "officer@grievance360.demo", "staff")

    # 1. Routine water complaint -> ASSIGNED + workflow traces recorded
    draft_ok = client.post(
        "/api/v1/grievances/draft",
        headers=citizen_headers,
        json={
            "text": "Water pipeline burst and low pressure in Ward 5 for three days",
            "district": "Pune",
            "village_ward": "Ward 5",
            "language": "en",
        },
    ).json()
    assert draft_ok["ready_to_confirm"] is True
    assert len(draft_ok["similar_cases"]) > 0

    sub_ok = client.post(
        "/api/v1/grievances",
        headers=citizen_headers,
        json={
            "text": draft_ok["original_text"],
            "language": draft_ok["original_language"],
            "category_id": draft_ok["category_id"],
            "district": "Pune",
            "taluka": "Haveli",
            "village_ward": "Ward 5",
            "landmark": "Near School",
            "priority": "Medium",
            "confirmed": True,
        },
    )
    assert sub_ok.status_code == 201, sub_ok.text
    g_ok = sub_ok.json()
    assert g_ok["status"] == "ASSIGNED"

    # Fetch workflow_id from admin audit logs for this grievance
    admin_headers = auth(client, "admin@grievance360.demo", "staff")
    audit_items = client.get("/api/v1/admin/audit-logs", headers=admin_headers).json()
    wf_id = next(item["workflow_id"] for item in audit_items if item.get("grievance_id") == g_ok["id"] and item.get("workflow_id"))

    # Citizen cannot view internal agent traces
    forbidden = client.get(f"/api/v1/ai/workflows/{wf_id}/traces", headers=citizen_headers)
    assert forbidden.status_code == 403

    # Officer can view workflow status & traces for all 8 agents
    wf_res = client.get(f"/api/v1/ai/workflows/{wf_id}", headers=officer_headers)
    assert wf_res.status_code == 200
    traces_res = client.get(f"/api/v1/ai/workflows/{wf_id}/traces", headers=officer_headers)
    assert traces_res.status_code == 200
    agent_names = {t["agent_name"] for t in traces_res.json()}
    assert {"INTAKE", "CLASSIFICATION", "RAG", "DUPLICATE", "POLICY", "PREDICTIVE", "ACTION", "SUPERVISOR"}.issubset(agent_names)

    # 2. Sensitive complaint -> AWAITING_REVIEW (human review gate)
    draft_sens = client.post(
        "/api/v1/grievances/draft",
        headers=citizen_headers,
        json={
            "text": "Urgent women safety harassment reported near the evening bus stop in Ward 2",
            "district": "Pune",
            "village_ward": "Ward 2",
            "language": "en",
        },
    ).json()
    assert draft_sens["category_code"] == "C017"
    assert draft_sens["is_sensitive"] is True
    assert draft_sens["hide_identity"] is True

    sub_sens = client.post(
        "/api/v1/grievances",
        headers=citizen_headers,
        json={
            "text": draft_sens["original_text"],
            "language": draft_sens["original_language"],
            "category_id": draft_sens["category_id"],
            "district": "Pune",
            "village_ward": "Ward 2",
            "confirmed": True,
        },
    )
    assert sub_sens.status_code == 201, sub_sens.text
    assert sub_sens.json()["status"] == "AWAITING_REVIEW"


def test_duplicate_incident_grouping_preserves_individual_ids(client):
    citizen_headers = auth(client, "citizen@grievance360.demo", "citizen")
    officer_headers = auth(client, "officer@grievance360.demo", "staff")

    payload_text = "Main water supply pipe broken near Market Chowk Ward 9 causing flooding"
    refs = []
    for _ in range(2):
        draft = client.post(
            "/api/v1/grievances/draft",
            headers=citizen_headers,
            json={
                "text": payload_text,
                "district": "Nashik",
                "taluka": "Nashik",
                "village_ward": "Ward 9",
                "language": "en",
            },
        ).json()
        res = client.post(
            "/api/v1/grievances",
            headers=citizen_headers,
            json={
                "text": draft["original_text"],
                "language": draft["original_language"],
                "category_id": draft["category_id"],
                "district": "Nashik",
                "taluka": "Nashik",
                "village_ward": "Ward 9",
                "confirmed": True,
            },
        )
        assert res.status_code == 201, res.text
        refs.append(res.json()["reference_number"])

    assert len(set(refs)) == 2  # Each citizen retains their own unique reference number

    incidents = client.get("/api/v1/incidents", headers=officer_headers)
    assert incidents.status_code == 200
    items = incidents.json()
    assert len(items) >= 1
    assert any(len(item["grievances"]) >= 2 for item in items)


def test_proactive_sla_scan_and_officer_rag_evidence(client):
    officer_headers = auth(client, "officer@grievance360.demo", "staff")
    scan = client.post("/api/v1/ai/sla-scan", headers=officer_headers)
    assert scan.status_code == 200
    body = scan.json()
    assert "scanned" in body and "total_high_risk" in body and "newly_escalated" in body

    grievances = client.get("/api/v1/grievances", headers=officer_headers).json()["items"]
    assert len(grievances) > 0
    detail = client.get(f"/api/v1/grievances/{grievances[0]['id']}", headers=officer_headers).json()
    assert isinstance(detail.get("similar_cases"), list)
    assert isinstance(detail.get("ai_decisions"), list)


def test_conversational_ai_chat_inquiry_vs_draft(client):
    citizen_headers = auth(client, "citizen@grievance360.demo", "citizen")

    # Inquiry mode: asking about a department does not force a grievance draft
    inq = client.post(
        "/api/v1/ai/chat",
        headers=citizen_headers,
        json={"message": "Education Department", "language": "en", "district": "Nanded", "village_ward": "Ward 12"},
    )
    assert inq.status_code == 200, inq.text
    inq_body = inq.json()
    assert inq_body["mode"] == "chat"
    assert inq_body["draft"] is None
    assert len(inq_body["reply"]) > 10

    # Complaint mode: describing a real issue runs 8-agent LangGraph draft
    comp = client.post(
        "/api/v1/ai/chat",
        headers=citizen_headers,
        json={"message": "Water pipeline leaking near Ward 12 school for three days", "language": "en", "district": "Nanded", "village_ward": "Ward 12"},
    )
    assert comp.status_code == 200, comp.text
    comp_body = comp.json()
    assert comp_body["mode"] == "draft"
    assert comp_body["draft"]["category_code"] == "C003"


def test_attachments_upload_download_and_admin_webhooks(client):
    citizen_headers = auth(client, "citizen@grievance360.demo", "citizen")
    admin_headers = auth(client, "admin@grievance360.demo", "staff")

    # Submit a complaint first
    draft = client.post(
        "/api/v1/grievances/draft",
        headers=citizen_headers,
        json={"text": "Water pipeline leaking near Ward 8 market for three days", "district": "Nanded", "village_ward": "Ward 8", "language": "en"},
    ).json()
    sub = client.post(
        "/api/v1/grievances",
        headers=citizen_headers,
        json={
            "text": draft["original_text"],
            "language": draft["original_language"],
            "category_id": draft["category_id"],
            "district": "Nanded",
            "village_ward": "Ward 8",
            "confirmed": True,
        },
    )
    assert sub.status_code == 201
    g_id = sub.json()["id"]

    # Upload attachment
    up = client.post(
        f"/api/v1/grievances/{g_id}/attachments",
        headers=citizen_headers,
        files={"file": ("evidence.txt", b"Water leakage photo metadata", "text/plain")},
    )
    assert up.status_code == 201, up.text
    att_id = up.json()["id"]

    # Download attachment
    dl = client.get(f"/api/v1/grievances/{g_id}/attachments/{att_id}", headers=citizen_headers)
    assert dl.status_code == 200
    assert dl.content == b"Water leakage photo metadata"

    # Admin webhook dispatch log
    wh = client.get("/api/v1/admin/webhooks", headers=admin_headers)
    assert wh.status_code == 200
    assert isinstance(wh.json(), list)
    assert len(wh.json()) >= 1


def test_editable_translation_hotspots_and_sla_reminders(client):
    citizen_headers = auth(client, "citizen@grievance360.demo", "citizen")
    officer_headers = auth(client, "officer@grievance360.demo", "staff")

    # 1. Editable translation preserved alongside original Marathi text
    draft = client.post(
        "/api/v1/grievances/draft",
        headers=citizen_headers,
        json={"text": "पाणी गळती आहे near Ward 11 school for 3 days", "district": "Nanded", "village_ward": "Ward 11", "language": "mr"},
    ).json()
    custom_en = "Water pipeline leakage near Ward 11 school for 3 days (citizen-verified translation)."
    sub = client.post(
        "/api/v1/grievances",
        headers=citizen_headers,
        json={
            "text": draft["original_text"],
            "translated_text": custom_en,
            "language": "mr",
            "category_id": draft["category_id"],
            "district": "Nanded",
            "village_ward": "Ward 11",
            "confirmed": True,
        },
    )
    assert sub.status_code == 201
    assert sub.json()["translated_text"] == custom_en
    assert "पाणी गळती" in sub.json()["original_text"]

    # 2. Chronic recurrence & bottleneck hotspots
    hs = client.get("/api/v1/analytics/hotspots", headers=officer_headers)
    assert hs.status_code == 200
    hs_body = hs.json()
    assert len(hs_body["chronic_categories"]) >= 1
    assert len(hs_body["hotspot_districts"]) >= 1
    assert len(hs_body["bottleneck_departments"]) >= 1

    # 3. Proactive SLA scan also tracks reminders_sent
    scan = client.post("/api/v1/ai/sla-scan", headers=officer_headers)
    assert scan.status_code == 200
    assert "reminders_sent" in scan.json()

    # 4. Officer can move ASSIGNED -> RESOLUTION_PROPOSED directly
    prop = client.patch(
        f"/api/v1/grievances/{sub.json()['id']}/status",
        headers=officer_headers,
        json={"to_status": "RESOLUTION_PROPOSED", "remarks": "Pipeline repaired and tested."},
    )
    assert prop.status_code == 200, prop.text
    assert prop.json()["status"] == "RESOLUTION_PROPOSED"


def test_audio_transcribe_endpoint_validation(client):
    citizen_headers = auth(client, "citizen@grievance360.demo", "citizen")

    bad_ext = client.post(
        "/api/v1/ai/transcribe",
        headers=citizen_headers,
        files={"file": ("notes.exe", b"1234", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    valid_wav = client.post(
        "/api/v1/ai/transcribe?language=mr",
        headers=citizen_headers,
        files={"file": ("complaint.wav", b"RIFF0000WAVEfmt ", "audio/wav")},
    )
    assert valid_wav.status_code == 200
    assert valid_wav.json()["language"] == "mr"
    assert valid_wav.json()["status"] in ("OK", "UNAVAILABLE")
