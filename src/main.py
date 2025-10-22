import os
import signal
import asyncio
import time
from fastapi import FastAPI, Request, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
from .config import settings
from .models import NSPSEvent
from .hubspot import HubSpotClient
from .utils import extract_request_context, log_with_context

load_dotenv()

app = FastAPI()
_start_time = time.time()
bearer = HTTPBearer()

client = HubSpotClient(base_url=settings.EXTERNAL_API_BASE_URL, token=settings.ACCESS_TOKEN)

def verify_bearer_token(credentials: HTTPAuthorizationCredentials = Depends(bearer)):
    token = credentials.credentials
    if token != settings.API_TOKEN:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail={
            "message": "Authentication failed",
            "error": "Invalid API token",
            "type": "AUTHENTICATION_ERROR",
        })


@app.post("/process-event")
async def process_event(request: Request, credentials: HTTPAuthorizationCredentials = Depends(verify_bearer_token)):
    ctx = extract_request_context(request)
    body = await request.json()
    try:
        event = NSPSEvent.model_validate(body)
    except Exception as e:
        log_with_context(ctx, "Validation failed", {"error": str(e)})
        return JSONResponse(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, content={
            "message": "Validation failed",
            "error": str(e),
            "type": "VALIDATION_ERROR",
        })

    event_type = event.data.event_type
    log_with_context(ctx, "Received event", {"event_type": event_type, "event_id": event.event_id})

    if event_type not in ("SIM/Created", "SIM/Updated"):
        log_with_context(ctx, f"Unsupported event type: {event_type}")
        return JSONResponse(status_code=status.HTTP_200_OK, content={"message": f"Unsupported event type: {event_type}"})

    # Map and validate required fields for supported event types
    try:
        props = event.to_hubspot_properties()
    except ValueError as e:
        log_with_context(ctx, "Validation failed for field", {"error": str(e)})
        return JSONResponse(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, content={
            "message": "Validation failed",
            "error": str(e),
            "type": "VALIDATION_ERROR",
        })

    try:
        if event_type == "SIM/Created":
            resp = await client.create_contact(properties=props)
        else:
            resp = await client.update_contact_by_email(email=props.get("email"), properties=props)

        log_with_context(ctx, "ES request succeeded", {"status": resp.status_code})
        return JSONResponse(status_code=status.HTTP_202_ACCEPTED, content={"message": "Event accepted for processing"})

    except client.ESClientError as e:
        # Map specific status codes
        if getattr(e, "status_code", None) == 429:
            log_with_context(ctx, "ES rate limit", {"error": str(e)})
            return JSONResponse(status_code=status.HTTP_429_TOO_MANY_REQUESTS, content={
                "message": "Too many requests to ES",
                "error": str(e),
                "type": "RATE_LIMIT_ERROR",
            })

        # Client errors -> alert
        if getattr(e, "status_code", None) and 400 <= e.status_code < 500:
            log_with_context(ctx, "ES client error", {"error": str(e)})
            return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST, content={
                "message": f"Client error: {e.status_code}",
                "error": str(e),
                "type": "SERVICE_ERROR",
            })

        # Otherwise treat as service error (5xx or network)
        log_with_context(ctx, "ES request failed", {"error": str(e)})
        return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content={
            "message": "ES request failed",
            "error": str(e),
            "type": "SERVICE_ERROR",
        })


@app.get("/health")
async def health():
    uptime = time.time() - _start_time
    return {
        "status": "ok",
        "start_time": _start_time,
        "uptime_seconds": int(uptime),
    }


def _shutdown():
    # placeholder for graceful shutdown logic
    pass


if __name__ == "__main__":
    import uvicorn
    loop = asyncio.get_event_loop()

    def _handle(sig, frame):
        print("Shutting down...")
        _shutdown()
        raise SystemExit()

    signal.signal(signal.SIGINT, _handle)
    uvicorn.run("src.main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")), log_level=settings.LOG_LEVEL.lower())
