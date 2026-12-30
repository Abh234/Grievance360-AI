# Installation Guide — Grievance360 AI

## Prerequisites
- Python **3.11 or 3.12** (recommended)
- Node.js **20+** and `npm`

## Step 1: Clone & Configure Environment
```powershell
git clone https://github.com/Abh234/Grievance360-AI.git
cd Grievance360-AI
copy .env.example .env
# Edit .env with your API keys (optional for deterministic offline mode)
```

## Step 2: Backend Setup
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\pip.exe install -r backend\requirements.txt Pillow
$env:PYTHONPATH="backend"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000 --app-dir backend
```
- Swagger Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/v1/health`

## Step 3: Frontend Setup
```powershell
cd frontend
npm install
npm run dev
```
- Web Portal: `http://localhost:5173/`
- Integrity Lab (All 7 Extensions + V2–V4 Packs): `http://localhost:5173/extensions`
- WhatsApp Bot Simulator: `http://localhost:5173/whatsapp`

## Demo Credentials
- **Super Admin:** `admin@grievance360.demo` / `Demo@12345`
- **Officer (D001):** `d001.officer@grievance360.demo` / `Demo@12345`
- **Citizen:** Register any new citizen account via `/register`
