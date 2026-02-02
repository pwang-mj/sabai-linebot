import logging
import json
from uuid import uuid4
from fastapi import APIRouter, Request, HTTPException

from app.config import LINE_CHANNEL_SECRET, LINE_ACCESS_TOKEN
from app.core.bot import verify_signature
from app.handlers.dispatcher import handle_event

router = APIRouter()

@router.post("/webhook")
async def webhook(req: Request):
    body = await req.body()
    signature = req.headers.get("x-line-signature", "")
    request_id = str(uuid4())
    
    if not LINE_CHANNEL_SECRET or not LINE_ACCESS_TOKEN:
        logging.error(f"[{request_id}] Missing LINE secrets")
        raise HTTPException(status_code=500, detail="Missing LINE secrets")

    if not verify_signature(body, signature):
        logging.warning(f"[{request_id}] Invalid signature")
        raise HTTPException(status_code=400, detail="Invalid signature")

    try:
        data = json.loads(body.decode("utf-8"))
    except Exception:
        logging.exception(f"[{request_id}] Failed to parse request body")
        raise HTTPException(status_code=400, detail="Invalid body")

    for event in data.get("events", []):
        try:
            await handle_event(event, request_id)
        except Exception:
            logging.exception(f"[{request_id}] Error handling event: {event.get('type')}")

    return {"ok": True}
