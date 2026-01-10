import os
import hmac
import hashlib
import base64
import json
import requests
import logging
from uuid import uuid4
from fastapi import FastAPI, Request, HTTPException
from dotenv import load_dotenv
from pathlib import Path

# Asset query modules (new)
from asset_analyzer import analyze as analyze_asset_query

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

dotenv_path = Path(__file__).with_name(".env")
if dotenv_path.exists():
    load_dotenv(dotenv_path=dotenv_path)
else:
    logging.warning(f".env not found at {dotenv_path}; continuing without it")

app = FastAPI()
DISCLAIMER = "免责声明：风险提示与信息参考，不构成投资建议。"
VERSION = os.getenv("APP_VERSION", "0.0.0")
BUILD_TIME = os.getenv("BUILD_TIME", "unknown")

# User state storage (in-memory only; can be replaced with Redis later)
# Structure: {user_id: {"first_seen": bool, "onboarding_step": int, "last_intent": str}}
USER_STATE = {}

ONBOARDING_STEPS = {
    1: "【新手第1步】欢迎来到 SabaiCrypto AI！\n我们帮你快速了解加密与项目资讯。\n\n输入「继续」或「next」进入第2步。",
    2: "【新手第2步】基础概念：\n- 钱包：存放和管理你的加密资产的工具\n- 交易所：买卖加密资产的平台\n\n输入「继续」或「next」进入第3步。",
    3: "【新手第3步】安全提示：\n- 保护好你的私钥和助记词（永远不要分享）\n- 谨慎识别钓鱼链接和虚假项目\n\n新手引导完成！输入「菜单」查看功能，或直接提问任何问题。",
}

ONBOARDING_CONTINUE_TRIGGERS = {"继续", "continue", "next", "ต่อไป"}

def detect_lang(text: str) -> str:
    for ch in text:
        if "\u0E00" <= ch <= "\u0E7F":
            return "th"
        if "\u4E00" <= ch <= "\u9FFF":
            return "zh"
    return "en"


def should_start_onboarding(user_id: str, intent: str, text: str) -> bool:
    """Check if user should start onboarding."""
    if user_id not in USER_STATE:
        # First time user
        return True
    if intent == "newbie":
        # User explicitly requested newbie
        return True
    # Check for onboarding start triggers
    t_raw = (text or "").strip()
    if t_raw in {"start", "开始", "เริ่ม"}:
        return True
    return False


def get_user_state(user_id: str) -> dict:
    """Get or create user state."""
    if user_id not in USER_STATE:
        USER_STATE[user_id] = {
            "first_seen": True,
            "onboarding_step": 0,
            "onboarding_completed": False,
            "last_intent": None,
            "lang": "zh",
            "last_menu": False,
        }
    return USER_STATE[user_id]


def handle_onboarding(user_id: str, text: str, intent: str, request_id: str = None) -> tuple:
    """Handle onboarding flow. Returns (reply_text, should_continue_onboarding).
    
    Only steps 0, 1, 2 wait for "continue" input.
    Step 3 auto-completes and marks onboarding_completed=True.
    Menu triggers always escape onboarding immediately.
    """
    state = get_user_state(user_id)
    t_raw = (text or "").strip()

    # If user explicitly requests menu, let caller handle menu (but mark onboarding complete)
    if intent == "menu":
        state["onboarding_step"] = 0
        state["onboarding_completed"] = True
        if request_id:
            logging.info(f"[{request_id}] user_id={user_id} onboarding_abort_to_menu")
        return None, False

    # Start onboarding when explicitly requested or first seen (should_start_onboarding handles that)
    current_step = state["onboarding_step"]
    if current_step == 0 and state.get("first_seen"):
        state["first_seen"] = False
        state["onboarding_step"] = 1
        if request_id:
            logging.info(f"[{request_id}] user_id={user_id} onboarding_start step=1")
        return ONBOARDING_STEPS[1] + "\n\n" + DISCLAIMER, True

    # Only respond to explicit continue triggers when in steps 1-2
    if t_raw.lower() in ONBOARDING_CONTINUE_TRIGGERS and current_step in {1, 2}:
        next_step = current_step + 1
        state["onboarding_step"] = next_step
        if request_id:
            logging.info(f"[{request_id}] user_id={user_id} onboarding_step step={next_step}")
        if next_step == 3:
            # Step 3 auto-completes and onboarding ends
            state["onboarding_step"] = 0
            state["onboarding_completed"] = True
            if request_id:
                logging.info(f"[{request_id}] user_id={user_id} onboarding_complete step=3")
            return ONBOARDING_STEPS[3] + "\n\n" + DISCLAIMER, False
        else:
            return ONBOARDING_STEPS[next_step] + "\n\n" + DISCLAIMER, True

    # For any other input while in steps 1-2, do not reply with onboarding; caller should proceed normal routing
    if current_step in {1, 2}:
        # Abort onboarding and let normal routing handle the message
        state["onboarding_step"] = 0
        state["onboarding_completed"] = True
        if request_id:
            logging.info(f"[{request_id}] user_id={user_id} onboarding_abort step={current_step}")
        return None, False

    # If onboarding already completed, ensure state reset
    if state.get("onboarding_completed"):
        state["onboarding_step"] = 0
        if request_id:
            logging.info(f"[{request_id}] user_id={user_id} onboarding_exit")
        return None, False

    return None, False



CONTENT_DIR = Path(__file__).with_name("content")
_CONTENT_CACHE = {}


def route_to_intent(text: str, lang: str) -> str:
    """Route incoming text to a high-level intent string using include-match keywords."""
    t_raw = (text or "").strip()
    t = t_raw.lower()

    greet_triggers = {"hi", "hello", "hallo", "hey", "你好", "您好", "嗨", "สวัสดี", "สวัสดีครับ", "สวัสดีค่ะ"}
    menu_triggers = {"菜单", "menu", "help", "功能", "功能菜单", "开始", "start", "帮助", "เมนู", "ช่วยเหลือ"}
    risk_triggers = {"风险", "risk", "免责声明", "disclaimer"}
    contact_triggers = {"联系", "contact", "社群", "群", "合作", "客服"}
    newbie_triggers = {"新手", "入门", "beginner", "1", "①"}
    market_triggers = {"行情", "市场", "价格", "market", "2", "②"}
    keywords_triggers = {"关键词", "速查", "科普", "3", "③"}

    key = t_raw.strip().upper()
    # numeric shortcuts
    if t_raw in {"1", "①"}:
        return "newbie"
    if t_raw in {"2", "②"}:
        return "market"
    if t_raw in {"3", "③"}:
        return "keywords"
    if t_raw in {"4", "④"}:
        return "risk"
    if t_raw in {"5", "⑤"}:
        return "contact"
    if key in {"BTC", "ETH", "RWA"}:
        return f"keyword_{key}"

    # Use substring (contains) matching so inputs like "我要新手" match
    if any(x.lower() in t for x in greet_triggers):
        return "greeting"
    if any(x.lower() in t for x in menu_triggers):
        return "menu"
    if any(x in t for x in newbie_triggers) or "1" == t_raw:
        return "newbie"
    if any(x in t for x in market_triggers) or "2" == t_raw:
        return "market"
    if any(x in t for x in keywords_triggers) or "3" == t_raw:
        return "keywords"
    if any(x.lower() in t for x in risk_triggers) or t_raw in {"4", "④"}:
        return "risk"
    if any(x in t for x in contact_triggers) or t_raw in {"5", "⑤"}:
        return "contact"

    return "fallback"


def _load_content_file(lang: str) -> dict:
    if lang in _CONTENT_CACHE:
        return _CONTENT_CACHE[lang]
    path = CONTENT_DIR.joinpath(f"{lang}.json")
    if not path.exists():
        logging.warning(f"content file missing for lang={lang}: {path}")
        _CONTENT_CACHE[lang] = {}
        return {}
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
            _CONTENT_CACHE[lang] = data or {}
            return _CONTENT_CACHE[lang]
    except Exception:
        logging.exception(f"failed to load content file: {path}")
        _CONTENT_CACHE[lang] = {}
        return {}


def detect_scam_keywords(text: str) -> bool:
    """Detect security/scam-related keywords (highest priority)."""
    SCAM_KEYWORDS = {
        "私钥", "助记词", "seed", "private key", "secret",
        "授权", "approve", "allowance",
        "空投", "airdrop", "claim",
        "客服", "官方帮我", "官方指导"
    }
    text_lower = (text or "").lower()
    return any(keyword.lower() in text_lower for keyword in SCAM_KEYWORDS)


def detect_derivative_keywords(text: str) -> bool:
    """Detect derivative/leverage/liquidation keywords (high priority)."""
    DERIVATIVE_KEYWORDS = {
        "合约", "爆仓", "杠杆", "清算", "爆仓了",
        "futures", "leverage", "liquidation", "perpetual",
        "保证金", "强平", "止损", "止盈"
    }
    text_lower = (text or "").lower()
    return any(keyword.lower() in text_lower for keyword in DERIVATIVE_KEYWORDS)


def render(intent: str, lang: str) -> str:
    """Render content for intent from content/{lang}.json.
    If file or intent not found, returns None to indicate fallback.
    """
    data = _load_content_file(lang)
    if not data:
        logging.warning(f"render fallback: no content for lang={lang}")
        return None
    text = data.get(intent)
    if not text:
        logging.warning(f"intent '{intent}' not found in content for lang={lang}")
        return None
    return text


_MENU_CACHE = {}
_DISCLAIMERS_CACHE = {}


def _load_menu_config() -> dict:
    """Load menu.json (contains menu_triggers, options, etc)."""
    if "menu" in _MENU_CACHE:
        return _MENU_CACHE["menu"]
    path = CONTENT_DIR.joinpath("menu.json")
    if not path.exists():
        logging.warning(f"menu.json not found at {path}; using fallback")
        _MENU_CACHE["menu"] = {}
        return {}
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
            _MENU_CACHE["menu"] = data or {}
            logging.info("content_load_ok menu.json")
            return _MENU_CACHE["menu"]
    except Exception:
        logging.exception(f"failed to load menu.json: {path}")
        _MENU_CACHE["menu"] = {}
        logging.warning("content_load_fail menu.json")
        return {}


def _load_disclaimers() -> dict:
    """Load disclaimers.json (contains zh/en/th disclaimers)."""
    if "disclaimers" in _DISCLAIMERS_CACHE:
        return _DISCLAIMERS_CACHE["disclaimers"]
    path = CONTENT_DIR.joinpath("disclaimers.json")
    if not path.exists():
        logging.warning(f"disclaimers.json not found at {path}; using fallback")
        _DISCLAIMERS_CACHE["disclaimers"] = {}
        return {}
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
            _DISCLAIMERS_CACHE["disclaimers"] = data or {}
            logging.info("content_load_ok disclaimers.json")
            return _DISCLAIMERS_CACHE["disclaimers"]
    except Exception:
        logging.exception(f"failed to load disclaimers.json: {path}")
        _DISCLAIMERS_CACHE["disclaimers"] = {}
        logging.warning("content_load_fail disclaimers.json")
        return {}


def get_disclaimer(lang: str) -> str:
    """Get disclaimer text for language; fallback to hardcoded if json not available."""
    disclaimers = _load_disclaimers()
    if disclaimers and lang in disclaimers:
        return disclaimers[lang]
    # Hardcoded fallback
    if lang == "th":
        return "ข้อจำกัดความรับผิดชอบ：ข้อมูลเพื่อการศึกษาเท่านั้น ไม่ใช่คำแนะนำในการลงทุน"
    elif lang == "en":
        return "Disclaimer: Educational info only, not investment advice."
    else:
        return "免责声明：风险提示与信息参考，不构成投资建议。"


def build_menu_response(lang: str, is_first_time: bool = False, request_id: str = None) -> list:
    """Build complete menu response with welcome message + buttons template + tips.
    
    Returns list of messages to send.
    - If first_time=True: Include welcome message
    - Includes buttons template with menu options
    - Includes quick tips
    """
    menu_config = _load_menu_config()
    messages = []
    
    # Get welcome message (for first-time users)
    if is_first_time:
        welcome_key = f"menu_welcome_{lang}"
        welcome = menu_config.get(welcome_key)
        if welcome:
            messages.append({"type": "text", "text": welcome})
    
    # Build buttons template
    buttons_template = build_buttons_template(lang, request_id)
    messages.append(buttons_template)
    
    # Add quick tips
    tips_key = f"menu_tips_{lang}"
    tips = menu_config.get(tips_key)
    if tips:
        messages.append({"type": "text", "text": tips})
    
    if request_id:
        logging.info(f"[{request_id}] build_menu_response lang={lang} is_first_time={is_first_time} messages_count={len(messages)}")
    
    return messages


def build_buttons_template(lang: str, request_id: str = None) -> dict:
    """Build LINE Buttons Template for menu.
    
    Note: LINE Buttons Template supports max 4 actions, so we show first 4 menu items.
    For the 5th item (contact), users can type 5 or we redirect to next menu.
    """
    menu_config = _load_menu_config()
    
    # Extract labels from menu_config if available, fallback to hardcoded
    if menu_config.get("menu_options"):
        lang_key = f"label_{lang}" if lang in ["zh", "en", "th"] else "label_zh"
        # Use only first 4 menu options (LINE limitation)
        menu_options = menu_config["menu_options"][:4]
        labels = [opt.get(lang_key, f"Option {opt.get('number')}") 
                  for opt in menu_options]
        title = menu_config.get(f"menu_title_{lang}", menu_config.get("menu_title_zh", "SabaiCrypto AI"))
        text = menu_config.get(f"menu_text_{lang}", menu_config.get("menu_text_zh", "Choose option:"))
    else:
        # Fallback menu labels by language if menu.json not found
        if lang == "th":
            title = "SabaiCrypto AI｜เมนู"
            text = "เลือกฟีเจอร์ (1-4):"
            labels = ["📚 เริ่มต้น", "📊 ตลาด", "🔍 คีย์เวิร์ด", "⚠️ ความเสี่ยง"]
        elif lang == "en":
            title = "SabaiCrypto AI | Menu"
            text = "Choose feature (1-4):"
            labels = ["📚 Beginner", "📊 Market", "🔍 Keywords", "⚠️ Risk"]
        else:
            title = "SabaiCrypto AI｜功能菜单"
            text = "选择功能 (1-4):"
            labels = ["📚 新手入门", "📊 今日行情", "🔍 关键词速查", "⚠️ 风险与免责"]
    
    buttons = []
    for i in range(1, 5):  # Only 1-4 (LINE limitation: max 4 buttons)
        label = labels[i - 1] if i <= len(labels) else f"Option {i}"
        buttons.append({
            "type": "message",
            "label": label,
            "text": str(i)
        })
    
    template = {
        "type": "buttons",
        "title": title,
        "text": text,
        "actions": buttons
    }
    
    if request_id:
        logging.info(f"[{request_id}] build_buttons_template lang={lang} title={title[:30]}... buttons={len(buttons)}")
    
    return {
        "type": "template",
        "altText": f"Menu ({lang})",
        "template": template
    }




def analyze_message(text: str) -> tuple:
    """Analyze text to determine intent and reply_type without changing reply logic.

    Returns (intent, reply_type).
    reply_type: one of 'knowledge', 'menu', 'fallback'
    """
    t_raw = (text or "").strip()
    t = t_raw.lower()

    greet_triggers = {"hi", "hello", "hallo", "hey", "你好", "您好", "嗨", "สวัสดี", "สวัสดีครับ", "สวัสดีค่ะ"}
    menu_triggers = {"菜单", "menu", "help", "功能", "功能菜单", "开始", "start", "帮助", "เมนู", "ช่วยเหลือ"}
    risk_triggers = {"风险", "risk", "免责声明", "disclaimer"}
    contact_triggers = {"联系", "contact", "社群", "群", "合作", "客服"}
    newbie_triggers = {"新手", "入门", "beginner", "1", "①"}
    market_triggers = {"行情", "市场", "价格", "market", "2", "②"}
    keywords_triggers = {"关键词", "速查", "科普", "3", "③"}

    # keyword specific
    key = t_raw.strip().upper()
    if key in {"BTC", "ETH", "RWA"}:
        return (f"keyword_{key}", "knowledge")

    # substring matching for more flexible detection
    if any(x.lower() in t for x in greet_triggers):
        return ("greeting", "knowledge")
    if any(x.lower() in t for x in menu_triggers):
        return ("menu", "menu")
    if any(x in t for x in newbie_triggers) or t_raw == "1":
        return ("newbie", "knowledge")
    if any(x in t for x in market_triggers) or t_raw == "2":
        return ("market", "knowledge")
    if any(x in t for x in keywords_triggers) or t_raw == "3":
        return ("keywords", "knowledge")
    if any(x.lower() in t for x in risk_triggers) or t_raw in {"4", "④"}:
        return ("risk", "knowledge")
    if any(x in t for x in contact_triggers) or t_raw in {"5", "⑤"}:
        return ("contact", "knowledge")

    return ("fallback", "fallback")

def build_reply(text: str, request_id: str = None, lang_override: str = None) -> str:
    t_raw = (text or "").strip()
    if lang_override:
        lang = lang_override
    else:
        lang = detect_lang(t_raw)

    # Log display text (max 80 chars)
    log_text = t_raw[:80] if t_raw else "(empty)"
    if request_id:
        logging.info(f"[{request_id}] message_text='{log_text}' lang={lang}")

    intent = route_to_intent(t_raw, lang)
    rendered = render(intent, lang)

    # fallback menu text (used when content files or intent entry missing)
    if lang == "zh":
        menu_text = (
            "SabaiCrypto AI｜功能菜单\n"
            "1) 新手入门\n"
            "2) 今日行情（示例）\n"
            "3) 关键词速查\n"
            "4) 风险与免责声明\n"
            "5) 联系与社群\n\n"
            "直接输入数字或关键词：\n"
            "- 新手 / 1\n"
            "- 行情 / 2\n"
            "- 关键词 / 3\n"
            "- 风险 / 4\n"
            "- 联系 / 5\n\n"
        )
    elif lang == "th":
        menu_text = (
            "SabaiCrypto AI｜เมนู\n"
            "1) เริ่มต้นสำหรับมือใหม่\n"
            "2) สถานการณ์ตลาดวันนี้（ตัวอย่าง）\n"
            "3) ค้นหาคำสำคัญอย่างรวดเร็ว\n"
            "4) ความเสี่ยงและข้อจำกัดความรับผิดชอบ\n"
            "5) ติดต่อและชุมชน\n\n"
            "พิมพ์ตัวเลขหรืคำค้น เช่น：\n"
            "- มือใหม่ / 1\n"
            "- ตลาด / 2\n"
            "- คีย์เวิร์ด / 3\n"
            "- ความเสี่ยง / 4\n"
            "- ติดต่อ / 5\n\n"
        )
    else:
        menu_text = (
            "SabaiCrypto AI | Menu\n"
            "1) Beginner Guide\n"
            "2) Today's Market (example)\n"
            "3) Quick Keywords\n"
            "4) Risks & Disclaimer\n"
            "5) Contact & Community\n\n"
            "Type a number or keyword:\n"
            "- Beginner / 1\n"
            "- Market / 2\n"
            "- Keywords / 3\n"
            "- Risk / 4\n"
            "- Contact / 5\n\n"
        )

    if rendered:
        if request_id:
            logging.info(f"[{request_id}] intent={intent} reply_type=rendered")
        return rendered + "\n\n" + DISCLAIMER

    # missing content -> fallback to menu
    logging.warning(f"render returned no content for intent={intent} lang={lang}; using menu fallback")
    if request_id:
        logging.info(f"[{request_id}] intent={intent} reply_type=fallback")
    return menu_text + "\n\n" + DISCLAIMER


LINE_CHANNEL_SECRET = os.getenv("LINE_CHANNEL_SECRET", "")
LINE_ACCESS_TOKEN = os.getenv("LINE_ACCESS_TOKEN", "")

REPLY_API = "https://api.line.me/v2/bot/message/reply"


def verify_signature(body: bytes, signature: str) -> bool:
    mac = hmac.new(LINE_CHANNEL_SECRET.encode("utf-8"), body, hashlib.sha256).digest()
    expected = base64.b64encode(mac).decode("utf-8")
    return hmac.compare_digest(expected, signature)


def reply_message(reply_token: str, messages: list, request_id: str = None):
    """Generic reply function supporting text and template messages.
    
    messages: list of message dicts (e.g., [{"type": "text", "text": "..."}, {"type": "template", ...}])
    """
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
        if request_id:
            logging.debug(f"[{request_id}] POST to {REPLY_API}")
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


def reply_text(reply_token: str, text: str, request_id: str = None):
    """Legacy wrapper for text-only replies."""
    reply_message(reply_token, [{"type": "text", "text": text}], request_id=request_id)


@app.get("/")
async def health():
    return {"status": "ok", "version": VERSION, "build_time": BUILD_TIME}


@app.post("/webhook")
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
    except Exception as e:
        logging.exception(f"[{request_id}] Failed to parse request body")
        raise HTTPException(status_code=400, detail="Invalid body")

    for event in data.get("events", []):
        try:
            event_type = event.get("type")
            reply_token = event.get("replyToken")
            # Extract user_id for state tracking
            source = event.get("source", {}) or {}
            user_id = source.get("userId") or "unknown"
            
            message = event.get("message", {}) or {}
            message_type = message.get("type")

            text = ""
            if message_type == "text":
                text = message.get("text", "") or ""

            truncated = (text[:80] if text else "(empty)")
            lang = detect_lang(text)
            intent, predicted_reply_type = analyze_message(text)

            logging.info(
                f"[{request_id}] user_id={user_id} event_type={event_type} message_type={message_type} text='{truncated}' lang={lang} intent={intent} predicted_reply_type={predicted_reply_type}"
            )

            if message_type == "text":
                try:
                    state = get_user_state(user_id)

                    # Determine language to use: if text is a short numeric selection, reuse stored lang
                    numeric_tokens = {"1", "2", "3", "4", "5", "①", "②", "③", "④", "⑤"}
                    t_stripped = text.strip()
                    if t_stripped in numeric_tokens:
                        lang_used = state.get("lang", "zh")
                        if request_id:
                            logging.info(f"[{request_id}] user_id={user_id} lang_used={lang_used} (numeric input)")
                    else:
                        lang_used = detect_lang(text)
                        state["lang"] = lang_used
                        if request_id:
                            logging.info(f"[{request_id}] user_id={user_id} lang_used={lang_used}")

                    # ====== PRIORITY 1: SECURITY/SCAM KEYWORDS ======
                    if detect_scam_keywords(text):
                        if request_id:
                            logging.info(f"[{request_id}] PRIORITY_1: scam_keyword detected")
                        # Return T07 security warning
                        scam_reply = render("T07", lang_used)
                        if not scam_reply:
                            scam_reply = "🚨 严重安全警示\n检测到可能的安全风险。请勿分享私钥、助记词或进行任何授权操作！"
                        reply_text(reply_token, scam_reply + "\n\n" + DISCLAIMER, request_id=request_id)
                        logging.info(f"[{request_id}] final_reply_type=security_scam")
                        continue

                    # ====== PRIORITY 2: DERIVATIVE/LEVERAGE/LIQUIDATION KEYWORDS ======
                    if detect_derivative_keywords(text):
                        if request_id:
                            logging.info(f"[{request_id}] PRIORITY_2: derivative_keyword detected")
                        # Return T03 derivative risk
                        derivative_reply = render("T03", lang_used)
                        if not derivative_reply:
                            derivative_reply = "⚠️ 合约与杠杆风险\n合约交易和杠杆交易存在极高风险。请先理解风险后再考虑参与。"
                        reply_text(reply_token, derivative_reply + "\n\n" + DISCLAIMER, request_id=request_id)
                        logging.info(f"[{request_id}] final_reply_type=derivative_risk")
                        continue

                    # Menu trigger has highest priority: if user asks menu, show it and mark last_menu
                    if intent == "menu":
                        state["last_menu"] = True
                        state["lang"] = lang_used
                        if request_id:
                            logging.info(f"[{request_id}] user_id={user_id} menu_show lang_used={lang_used}")
                        try:
                            # Check if first-time user or fresh menu request
                            is_first_time = state.get("first_seen", True)
                            state["first_seen"] = False
                            
                            if request_id:
                                logging.info(f"[{request_id}] building menu response is_first_time={is_first_time}...")
                            
                            # Generate complete menu response with welcome message (for first-time users)
                            menu_messages = build_menu_response(lang_used, is_first_time=is_first_time, request_id=request_id)
                            
                            if request_id:
                                logging.info(f"[{request_id}] menu response built, messages_count={len(menu_messages)}")
                            
                            reply_message(reply_token, menu_messages, request_id=request_id)
                            
                            if request_id:
                                logging.info(f"[{request_id}] menu reply sent successfully")
                        except Exception as e:
                            if request_id:
                                logging.error(f"[{request_id}] MENU ERROR: {type(e).__name__}: {str(e)}")
                            raise
                        continue

                    # If last action was showing menu, handle numeric selection
                    if state.get("last_menu") and t_stripped in numeric_tokens:
                        # Map numeric to intents
                        menu_map = {"1": "newbie", "2": "market", "3": "keywords", "4": "risk", "5": "contact", "①": "newbie", "②": "market", "③": "keywords", "④": "risk", "⑤": "contact"}
                        selected = menu_map.get(t_stripped)
                        if selected:
                            state["last_menu"] = False
                            state["last_intent"] = selected
                            if request_id:
                                logging.info(f"[{request_id}] user_id={user_id} menu_select option={t_stripped} intent={selected} lang_used={lang_used}")
                            # Render selected intent
                            # Pass the numeric or intent text to build_reply; use lang_override to preserve language
                            reply_payload = build_reply(t_stripped, request_id=request_id, lang_override=lang_used)
                            reply_text(reply_token, reply_payload, request_id=request_id)
                            continue

                    # At this point, onboarding should not block menu/keyword handling.
                    # If user is mid-onboarding, allow continue to advance, otherwise abort onboarding on any other input
                    if state["onboarding_step"] > 0 and not state.get("onboarding_completed"):
                        # Allow explicit continue to advance onboarding
                        if t_stripped.lower() in ONBOARDING_CONTINUE_TRIGGERS:
                            onboarding_reply, in_onboarding = handle_onboarding(user_id, text, intent, request_id=request_id)
                            if onboarding_reply:
                                reply_text(reply_token, onboarding_reply, request_id=request_id)
                                logging.info(f"[{request_id}] final_reply_type=onboarding")
                                continue
                        else:
                            # Abort onboarding and fall through to normal routing
                            prev_step = state.get("onboarding_step")
                            state["onboarding_step"] = 0
                            state["onboarding_completed"] = True
                            if request_id:
                                logging.info(f"[{request_id}] user_id={user_id} onboarding_abort step={prev_step}")

                    # Normal flow: render reply using lang_used
                    # First, try asset query if text looks like a symbol (BTC, ETH, SOL, etc.)
                    asset_result = analyze_asset_query(text)
                    if asset_result is not None:
                        # Asset query detected
                        symbol = asset_result.get("symbol")
                        templates = asset_result.get("templates", [])
                        if request_id:
                            logging.info(f"[{request_id}] asset_query symbol={symbol} templates={templates}")
                        
                        # Render each template and concatenate
                        asset_reply = ""
                        for template_id in templates:
                            # Try to render from content files (render expects intent, but we use template_id)
                            # Fallback: if template not found, skip
                            rendered = render(template_id, lang_used)
                            if rendered:
                                asset_reply += rendered + "\n\n"
                        
                        if asset_reply:
                            # Remove trailing newlines and add disclaimer
                            asset_reply = asset_reply.rstrip() + "\n\n" + DISCLAIMER
                            reply_text(reply_token, asset_reply, request_id=request_id)
                            logging.info(f"[{request_id}] final_reply_type=asset_query")
                            continue
                        else:
                            # Templates found but no content; fall through to normal routing
                            if request_id:
                                logging.warning(f"[{request_id}] asset templates {templates} found no content; falling back")
                    
                    # Normal intent routing (if not an asset query)
                    reply_payload = build_reply(text, request_id=request_id, lang_override=lang_used)
                    reply_text(reply_token, reply_payload, request_id=request_id)
                    logging.info(f"[{request_id}] final_reply_type={predicted_reply_type} lang_used={lang_used}")
                except Exception:
                    logging.exception(f"[{request_id}] error while processing event; marked final_reply_type=error")
                    # continue to next event without interrupting request-level processing
                    continue
        except Exception:
            logging.exception(f"[{request_id}] unexpected error handling event; continuing to next event")

    return {"ok": True}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
