# NSPS → CoreContact (HubSpot) Connector

Compact FastAPI connector that receives NSPS enriched events and syncs relevant account/SIM data to a CRM (HubSpot Contacts API).

Features
- FastAPI HTTP endpoint `/process-event` secured with Bearer `API_TOKEN`.
- Pydantic models and validation for SIM/Created and SIM/Updated events.
- Async HubSpot client with retries (5xx exponential backoff) and simple in-memory rate limiter (10 RPS).
- Modular layout suitable for container deployment.

Environment
- Required:
  - ACCESS_TOKEN - HubSpot static access token (used as Bearer when calling HubSpot).
  - API_TOKEN - Bearer token used by NSPS to call this connector.
  - EXTERNAL_API_BASE_URL - HubSpot base URL (default included in code but configurable).
  - LOG_LEVEL - optional, default INFO.

See `.env.example` for sample values.

Quick start (local)

1. Create a virtualenv and install dependencies

```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1; pip install -r requirements.txt
```

2. Create `.env` from `.env.example` and set real tokens.

3. Run the app

```powershell
python -m src.main
```

4. Tests

```powershell
pip install -r requirements.txt; pytest -q
```

Notes
- Replay storage is an in-memory buffer (not persisted). For production use, replace with durable storage.
- Graceful shutdown attempts to let in-flight requests finish.
