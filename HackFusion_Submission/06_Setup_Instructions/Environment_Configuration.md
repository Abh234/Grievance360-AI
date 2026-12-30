# Environment Configuration

Copy `.env.example` to `.env` in the repository root. Never commit `.env` to Git.

| Variable | Required? | Purpose |
| :--- | :---: | :--- |
| `SECRET_KEY` | Yes (prod) | JWT signing secret key |
| `DATABASE_URL` | No | Defaults to `sqlite:///backend/grievance360.db` (supports PostgreSQL) |
| `GEMINI_API_KEY` | Optional | Enables live `gemini-3.5-flash-lite` LLM (falls back cleanly if empty) |
| `GEMINI_MODEL` | No | Default: `gemini-3.5-flash-lite` |
| `LANGFUSE_PUBLIC_KEY` | Optional | Forwards redacted spans to Langfuse Cloud |
| `LANGFUSE_SECRET_KEY` | Optional | Langfuse Cloud secret key |
| `LANGFUSE_HOST` | No | Default: `https://cloud.langfuse.com` |
| `CONFIDENCE_THRESHOLD` | No | Policy gate confidence threshold (default `0.75`) |
| `DUPLICATE_THRESHOLD` | No | Multi-factor clustering threshold (default `0.62`) |
| `META_WHATSAPP_TOKEN` | Optional | Official Meta WhatsApp Cloud API bearer token |
| `META_PHONE_NUMBER_ID` | Optional | Meta WhatsApp test/business phone number ID |
| `META_VERIFY_TOKEN` | Optional | Webhook verification handshake token (`grievance360-meta`) |
| `BOLNA_API_KEY` | Optional | Enables one-click outbound AI voice calls via Bolna.ai |
| `BOLNA_AGENT_ID` | Optional | Bolna agent UUID |

## Works Fully Without External Keys
- All 3 role-based portals (Citizen, Officer, Admin)
- 8-Agent LangGraph pipeline (deterministic multilingual fallback)
- FAISS vector RAG over 800 historical cases
- All 7 HackFusion 4.0 Extensions & bundled `V2 / V3 / V4` packs (24,000 cases)
- Interactive GPS Map (OpenStreetMap/Leaflet) & Zero-Exposure Anonymous Mode
- Built-in WhatsApp Bot Simulator (`/whatsapp`)
