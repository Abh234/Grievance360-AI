import hashlib
import hmac
import json

from app.core.config import settings
from app.integrations.whatsapp.conversation_manager import handle_inbound_message
from app.integrations.whatsapp.media_handler import process_whatsapp_media
from app.integrations.whatsapp.message_parser import ParsedInboundMessage
from app.models import Grievance, WhatsAppMessage, WhatsAppWebhookEvent


def auth(client, email: str, portal: str) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": "Demo@12345", "portal": portal})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _sign(raw: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()


def test_meta_webhook_verification_and_signature_security(client, monkeypatch):
    monkeypatch.setattr(settings, "whatsapp_verify_token", "verify-secret-123")
    monkeypatch.setattr(settings, "meta_app_secret", "meta-app-secret-xyz")

    bad = client.get("/api/v1/whatsapp/webhook?hub.mode=subscribe&hub.verify_token=wrong&hub.challenge=999")
    assert bad.status_code == 403

    ok = client.get("/api/v1/whatsapp/webhook?hub.mode=subscribe&hub.verify_token=verify-secret-123&hub.challenge=CHALLENGE_OK")
    assert ok.status_code == 200
    assert ok.text == "CHALLENGE_OK"

    payload = json.dumps({"object": "whatsapp_business_account", "entry": []}).encode("utf-8")
    invalid_sig = client.post(
        "/api/v1/whatsapp/webhook",
        content=payload,
        headers={"Content-Type": "application/json", "X-Hub-Signature-256": "sha256=deadbeef"},
    )
    assert invalid_sig.status_code == 403

    valid_sig = client.post(
        "/api/v1/whatsapp/webhook",
        content=payload,
        headers={"Content-Type": "application/json", "X-Hub-Signature-256": _sign(payload, "meta-app-secret-xyz")},
    )
    assert valid_sig.status_code == 200
    assert valid_sig.json()["status"] == "accepted"


def test_multilingual_whatsapp_flows_confirmation_tracking_and_security(client, monkeypatch):
    monkeypatch.setattr(settings, "meta_app_secret", "")

    # 1. Welcome -> Language switch to Marathi ("1") -> Main Menu
    m1 = client.post("/api/v1/whatsapp/simulate", json={"phone": "+919800001111", "profile_name": "Meera", "message": "Hi"})
    assert m1.status_code == 200
    assert m1.json()["stage"] == "LANGUAGE_SELECTION"
    assert "1. मराठी" in m1.json()["reply"]

    m2 = client.post("/api/v1/whatsapp/simulate", json={"phone": "+919800001111", "profile_name": "Meera", "message": "1"})
    assert m2.status_code == 200
    assert "मुख्य मेनू" in m2.json()["reply"]

    # 2. Marathi natural-language complaint -> Draft only (not created until YES)
    d_mr = client.post(
        "/api/v1/whatsapp/simulate",
        json={"phone": "+919800001111", "profile_name": "Meera", "message": "Ward 12 शाळेजवळ पाण्याची पाइपलाइन ३ दिवसांपासून फुटली आहे"},
    )
    assert d_mr.status_code == 200
    assert d_mr.json()["stage"] == "CITIZEN_CONFIRMATION"
    assert d_mr.json()["draft"]["category_code"] == "C003"

    # 3. Explicit confirmation ("1" / CONFIRM) creates canonical GRV-* ticket in central DB
    c_mr = client.post("/api/v1/whatsapp/simulate", json={"phone": "+919800001111", "profile_name": "Meera", "message": "1"})
    assert c_mr.status_code == 200
    ref_mr = c_mr.json()["grievance"]["reference_number"]
    assert ref_mr.startswith("GRV-")
    assert "successfully registered" in c_mr.json()["reply"]

    # Verify same grievance appears in central /grievances API with submission_channel=WHATSAPP
    admin_headers = auth(client, "admin@grievance360.demo", "staff")
    wa_list = client.get("/api/v1/grievances?submission_channel=WHATSAPP", headers=admin_headers)
    assert wa_list.status_code == 200
    refs = [item["reference_number"] for item in wa_list.json()["items"]]
    assert ref_mr in refs

    # 4. Hindi complaint flow
    d_hi = client.post(
        "/api/v1/whatsapp/simulate",
        json={"phone": "+919800002222", "profile_name": "Raj", "message": "मुख्य बाजार के पास स्ट्रीट लाइट तीन दिन से बंद है"},
    )
    assert d_hi.status_code == 200
    assert d_hi.json()["stage"] == "CITIZEN_CONFIRMATION"

    # 5. Sensitive English complaint -> mandatory human review
    d_sens = client.post(
        "/api/v1/whatsapp/simulate",
        json={"phone": "+919800003333", "profile_name": "Sita", "message": "Urgent women safety harassment near evening bus stand"},
    )
    assert d_sens.status_code == 200
    assert d_sens.json()["draft"]["is_sensitive"] is True
    c_sens = client.post("/api/v1/whatsapp/simulate", json={"phone": "+919800003333", "profile_name": "Sita", "message": "YES"})
    assert c_sens.status_code == 200
    assert c_sens.json()["grievance"]["status"] == "AWAITING_REVIEW"

    # 6. Tracking: Owner can track; another WhatsApp user cannot access it
    trk_ok = client.post("/api/v1/whatsapp/simulate", json={"phone": "+919800001111", "message": f"TRACK {ref_mr}"})
    assert trk_ok.status_code == 200
    assert ref_mr in trk_ok.json()["reply"]

    trk_denied = client.post("/api/v1/whatsapp/simulate", json={"phone": "+919800002222", "message": f"TRACK {ref_mr}"})
    assert trk_denied.status_code == 200
    assert "No accessible grievance" in trk_denied.json()["reply"]


def test_whatsapp_duplicate_dedup_media_statuses_and_admin_endpoints(client):
    from app.core.database import SessionLocal

    db_session = SessionLocal()
    try:
        # 1. Duplicate message ID prevention
        parsed = ParsedInboundMessage(
            wa_message_id="wamid.DEDUP001",
            from_wa_id="919800004444",
            profile_name="Dedup User",
            message_type="text",
            text="MENU",
        )
        first = handle_inbound_message(db_session, parsed=parsed)
        assert first["duplicate"] is False
        second = handle_inbound_message(db_session, parsed=parsed)
        assert second["duplicate"] is True

        # 2. Image & invalid media validation
        bad_media = process_whatsapp_media(
            db_session,
            meta_media_id="media-bad",
            mime_type="application/x-msdownload",
            raw_bytes_override=b"MZ",
        )
        assert bad_media["ok"] is False

        good_img = process_whatsapp_media(
            db_session,
            meta_media_id="media-img-1",
            filename="pipe.jpg",
            mime_type="image/jpeg",
            raw_bytes_override=b"\xff\xd8\xff\xe0JPEGDATA",
        )
        assert good_img["ok"] is True
        db_session.commit()
    finally:
        db_session.close()

    # 3. Admin & Officer endpoints (status, conversations, send template, toggle)
    admin_headers = auth(client, "admin@grievance360.demo", "staff")
    citizen_headers = auth(client, "citizen@grievance360.demo", "citizen")

    st = client.get("/api/v1/whatsapp/status", headers=admin_headers)
    assert st.status_code == 200
    assert len(st.json()["templates"]) == 8

    convs = client.get("/api/v1/whatsapp/conversations", headers=admin_headers)
    assert convs.status_code == 200
    assert len(convs.json()) >= 1

    # Citizen cannot view all conversations or toggle WhatsApp
    assert client.get("/api/v1/whatsapp/conversations", headers=citizen_headers).status_code == 403
    assert client.post("/api/v1/whatsapp/toggle", headers=citizen_headers, json={"enabled": True}).status_code == 403

    sent = client.post(
        "/api/v1/whatsapp/send",
        headers=admin_headers,
        json={"to": "+919800004444", "template_name": "grievance_registered", "template_params": ["GRV-2026-001001", "Water Supply"]},
    )
    assert sent.status_code == 200
    assert "GRV-2026-001001" in sent.json()["body"]

    # Delivery status webhook event persistence
    status_payload = {
        "entry": [{
            "changes": [{
                "value": {
                    "statuses": [{"id": "wamid.OUT1", "recipient_id": "919800004444", "status": "delivered"}]
                }
            }]
        }]
    }
    raw = json.dumps(status_payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if settings.meta_app_secret:
        headers["X-Hub-Signature-256"] = _sign(raw, settings.meta_app_secret)
    wh = client.post("/api/v1/whatsapp/webhook", content=raw, headers=headers)
    assert wh.status_code == 200
