# Grievance360 AI — HackFusion 4.0 Submission

**From Complaint Submission to Intelligent Resolution.**

An autonomous, multilingual (Marathi, Hindi, English), policy-gated **8-Agent Civic Grievance Redressal Ecosystem** built with **FastAPI, React 19, LangGraph, Google Gemini, FAISS RAG, Langfuse Cloud (SDK v5), Leaflet GPS Maps, WhatsApp Bot, and Bolna.ai Voice AI**.

- **GitHub Repository:** https://github.com/Abh234/Grievance360-AI
- **Live Langfuse Trace:** https://cloud.langfuse.com/project/cmy9773lk01toad0eoxc1vzoy/traces/702c4c808da1bc2e231695473c43f343?observation=f015ba2c891e9386
- **Demo Video Link:** `[ADD_DEMO_VIDEO_URL]`

## Submission Folder Structure
- `01_Source_Code/Frontend/` — React 19 + TypeScript + Vite + Tailwind + Leaflet
- `01_Source_Code/Backend/` — FastAPI + SQLAlchemy 2.0 + LangGraph 8-Agent Pipeline + WhatsApp & Bolna Voice Routers
- `01_Source_Code/Database/` — Alembic migrations, ORM models, dataset importer, seeders, schema plan
- `01_Source_Code/Other_Files/` — `.env.example`, `render.yaml`, `DEMO_PLAYBOOK.md`, `LICENSE`
- `02_Documentation/` — `README.md`, `Project_Overview.pdf`, `Architecture_Diagram.png`
- `03_Demo/Screenshots/` — Demo links & screenshots folder
- `04_Test_Cases/` — `Test_Cases.pdf` + `Sample_Test_Data/` (V1 baseline + bundled V2, V3, V4 packs totaling 24,000 cases)
- `05_Presentation/` — `Project_Presentation.pptx` (10-slide judging deck)
- `06_Setup_Instructions/` — `Installation_Guide.md`, `Requirements.txt`, `Environment_Configuration.md`

## All 7 Extensions Implemented
Access all 7 extensions live in **`Integrity Lab (01–07)`** (`/extensions`):
1. Live Policy & Schema Changes (`V2 → V3 → V4`) + 8,000-case evaluator
2. Adversarial Inputs & Prompt Injection Shield (EN/MR/HI + RAG)
3. Department Dependencies & Hand-off Loop Guard (`A → B → A`)
4. Field Verification & Anti-Spoofing (SHA-256 + dHash + EXIF)
5. Silent Citizens & Offline Auto-Retry Queue (`idempotency_key`)
6. Recurring Hotspots vs Single-Incident Bursts
7. Simulated Clock & Multi-Level Escalations (`L0 → L1 → L2 → L3`)

## Additional Features
- **Interactive Real-Time GPS Map (`LocationPickerMap.tsx`)** with live auto-GPS + click/drag pin & point
- **Zero-Exposure Anonymous Mode** (verified genuine citizen, SHA-256 hash only, hidden even from Super Admin)
- **WhatsApp Grievance Bot** (Twilio Sandbox webhook + Meta Cloud API webhook + `/whatsapp` simulator)
- **Bolna.ai Voice Calling Agent** (one-click outbound Marathi/Hindi/English call)

## External Credentials Note
All synthetic CSV datasets work fully offline. Live Gemini LLM, Langfuse Cloud tracing, Twilio/Meta WhatsApp delivery, and Bolna.ai outbound calling require the corresponding API keys in `.env` (see `06_Setup_Instructions/Environment_Configuration.md`).
