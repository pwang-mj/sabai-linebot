from app.utils import detect_lang

# Keywords for Intent Recognition

def analyze_message(text: str) -> tuple:
    """Analyze text to determine intent and reply_type without changing reply logic.

    Returns (intent, reply_type).
    reply_type: one of 'knowledge', 'menu', 'fallback'
    """
    t_raw = (text or "").strip()
    t = t_raw.lower()

    # Dynamic Menu Matching
    from app.services.content import load_menu_file
    menu_data = load_menu_file()
    menu_options = menu_data.get("menu_options", [])
    
    # Check exact label match (case insensitive mostly, but emojis matter)
    for opt in menu_options:
        # Check against available languages labels
        # We check keys starting with label_
        for k, v in opt.items():
            if k.startswith("label_") and v.strip() == t_raw:
                return (opt["intent"], "knowledge")

    greet_triggers = {"hi", "hello", "hallo", "hey", "你好", "您好", "嗨", "สวัสดี", "สวัสดีครับ", "สวัสดีค่ะ"}
    menu_triggers = {"0", "菜单", "menu", "help", "功能", "功能菜单", "开始", "start", "帮助", "เมนู", "ช่วยเหลือ"}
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

def route_to_intent(text: str, lang: str) -> str:
    """Helper to get just the intent key."""
    intent, _ = analyze_message(text)
    if intent == "menu":
        # If user asks for menu, we return menu intent, but caller usually handles this separately
        return "menu"
    return intent
