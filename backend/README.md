# JobPilot AI — Backend (FastAPI)

Minimal Python + FastAPI backend skeleton.

## Local Setup & Run (Windows PowerShell)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

## Verify Health Endpoint

- Endpoint: `GET http://localhost:8000/health`
- Automated test:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```
