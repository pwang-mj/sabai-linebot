import hmac
import hashlib
import base64
import requests
import json
import logging
from app.config import LINE_CHANNEL_SECRET, LINE_ACCESS_TOKEN, REPLY_API

def verify_signature(body: bytes, signature: str) -> bool:
    """Verify LINE Webhook signature."""
    mac = hmac.new(LINE_CHANNEL_SECRET.encode("utf-8"), body, hashlib.sha256).digest()
    expected = base64.b64encode(mac).decode("utf-8")
    return hmac.compare_digest(expected, signature)

def reply_message(reply_token: str, messages: list, request_id: str = None):
    """Generic reply function supporting text and template messages."""
    if request_id:
        logging.info(f"[{request_id}] reply_message called: reply_token={reply_token[:20] if reply_token else 'NONE'}... messages_count={len(messages)}")
    
    if not reply_token:
        error_msg = "reply_token is empty or None"
        if request_id:
            logging.error(f"[{request_id}] {error_msg}")
        else:
            logging.error(error_msg)
        return
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {LINE_ACCESS_TOKEN}",
    }
    payload = {
        "replyToken": reply_token,
        "messages": messages,
    }
    try:
        r = requests.post(REPLY_API, headers=headers, data=json.dumps(payload), timeout=15)
        status = getattr(r, "status_code", None)
        if status is not None and status >= 400:
            if request_id:
                logging.error(f"[{request_id}] reply failed status={status} response={r.text[:200]}")
            else:
                logging.error(f"reply failed status={status} response={r.text[:200]}")
        else:
            if request_id:
                logging.info(f"[{request_id}] reply sent status={status}")
            else:
                logging.info(f"reply sent status={status}")
        r.raise_for_status()
    except Exception as e:
        if request_id:
            logging.exception(f"[{request_id}] Exception while sending reply to LINE API: {type(e).__name__}: {str(e)}")
        else:
            logging.exception("Exception while sending reply to LINE API")
        raise

def reply_text(reply_token: str, text: str, request_id: str = None, **kwargs):
    """Wrapper for text-only replies."""
    msg = {"type": "text", "text": text}
    msg.update(kwargs)
    reply_message(reply_token, [msg], request_id=request_id)
