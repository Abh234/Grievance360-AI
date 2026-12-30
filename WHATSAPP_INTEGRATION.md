# Grievance360 AI — Meta WhatsApp Business Platform Cloud API Integration Guide

This guide documents how **Grievance360 AI** integrates with the official **Meta WhatsApp Business Platform Cloud API** so citizens can register grievances, upload evidence/audio, track status, and receive updates directly on WhatsApp using the exact same database, 8-agent LangGraph pipeline, and Officer/Admin portals.

---

## 1. Architecture & Conversation Flow

```mermaid
flowchart TD
    WA["Citizen WhatsApp<br/>(Text / Voice / Image / Doc / Location)"] -->|"POST /api/v1/whatsapp/webhook<br/>(HMAC SHA-256 Verified)"| Parser["Message Parser & Dedup<br/>(wa_message_id)"]
    Parser -->|"State Machine"| CM["Persistent Conversation Manager<br/>(whatsapp_contacts & whatsapp_conversations)"]
    CM -->|"Menu / Track / Language"| DB[("PostgreSQL / SQLite")]
    CM -->|"Natural-Language Complaint"| LG["8-Agent LangGraph Workflow<br/>(Intake -> Classification -> RAG -> Duplicate -> Policy -> Predictive -> Action -> Supervisor)"]
    LG -->|"Explicit YES Confirmation"| DB
    DB -->|"Officer Updates & Alerts"| Notify["Template / 24h Window Sender"]
```

---

## 2. Meta Developer Account & Credential Setup

1. Create a **Meta Developer App** (Business type) at `https://developers.facebook.com/` and add the **WhatsApp** product.
2. Under **WhatsApp → API Setup**, copy:
   - **Phone number ID** → `WHATSAPP_PHONE_NUMBER_ID`
   - **WhatsApp Business Account ID** → `WHATSAPP_BUSINESS_ACCOUNT_ID`
   - **Permanent System User Access Token** → `WHATSAPP_ACCESS_TOKEN`
3. Under **App Settings → Basic**, copy **App Secret** → `META_APP_SECRET` (used to validate `X-Hub-Signature-256`).
4. Choose your own verification string → `WHATSAPP_VERIFY_TOKEN`.
5. Configure `.env` (server-side only; never expose in `frontend/`):

```env
WHATSAPP_ACCESS_TOKEN=
WHATSAPP_PHONE_NUMBER_ID=
WHATSAPP_BUSINESS_ACCOUNT_ID=
WHATSAPP_VERIFY_TOKEN=
META_APP_SECRET=
WHATSAPP_API_VERSION=v21.0
WHATSAPP_ENABLED=true
WHATSAPP_BUSINESS_NUMBER=+91XXXXXXXXXX
```

> If credentials are left blank, the application runs normally in **Unconfigured / Built-in Simulator** mode (`/whatsapp`).

---

## 3. Webhook Configuration

- **Callback URL:** `https://<your-domain>/api/v1/whatsapp/webhook`
- **Verify Token:** Must match `WHATSAPP_VERIFY_TOKEN` in `.env`
- **Webhook Fields:** Subscribe to `messages`
- **Local Testing with ngrok:**
  ```bash
  ngrok http 8000
  # Set Callback URL to https://<ngrok-id>.ngrok-free.app/api/v1/whatsapp/webhook
  ```

---

## 4. API Endpoints (`/api/v1/whatsapp/*`)

| Method | Endpoint | Access | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/whatsapp/webhook` | Public (Meta) | Verifies `hub.verify_token` and returns `hub.challenge` |
| `POST` | `/api/v1/whatsapp/webhook` | Public (Meta HMAC / Twilio) | Validates `X-Hub-Signature-256`, deduplicates events, processes in background |
| `POST` | `/api/v1/whatsapp/simulate` | Public / Demo | Interactive phone simulator on `/whatsapp` |
| `POST` | `/api/v1/whatsapp/send` | Officer / Admin | Send free-form reply (24h window) or approved Meta template |
| `GET` | `/api/v1/whatsapp/conversations` | Officer / Admin | List masked WhatsApp conversations & states |
| `GET` | `/api/v1/whatsapp/conversations/{id}` | Officer / Admin | View message history & delivery statuses |
| `GET` | `/api/v1/whatsapp/status` | Authenticated | View configuration status, metrics, templates & webhook errors |
| `POST` | `/api/v1/whatsapp/toggle` | Admin | Enable/disable live Meta outbound dispatch |

---

## 5. Privacy & Security Checklist

- [x] `X-Hub-Signature-256` HMAC SHA-256 verification against raw request body.
- [x] `hub.verify_token` constant-time verification (`hmac.compare_digest`).
- [x] Duplicate message & webhook event idempotency (`wa_message_id` & `event_key`).
- [x] Strict citizen ownership check on `TRACK <GRV-...>` and `DISPUTE <GRV-...>`.
- [x] Protected media storage under `data/uploads/whatsapp/` (10 MB limit, MIME allowlist).
- [x] Masked phone numbers (`***1234`) in Officer/Admin monitoring views.
- [x] No secrets or tokens returned to frontend or stored in `AuditLog`.

---

## 6. Troubleshooting

- **`403 Invalid X-Hub-Signature-256 signature`:** Ensure `META_APP_SECRET` matches your Meta App Basic Settings and no proxy alters the raw request body.
- **`403 Invalid webhook verification token`:** Ensure `WHATSAPP_VERIFY_TOKEN` in `.env` matches the Verify Token entered in Meta Dashboard.
- **Audio transcription returns empty:** Verify `GEMINI_API_KEY` is configured and the audio format is `.ogg`, `.mp3`, `.wav`, `.m4a`, or `.webm` under 10 MB.
