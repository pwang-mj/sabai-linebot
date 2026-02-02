import logging
from app.services.content import render, load_menu_file
from app.utils import detect_lang

def get_menu_items(lang: str) -> list:
    """Load menu items from menu.json."""
    menu_data = load_menu_file()
    options = menu_data.get("menu_options", [])
    
    items = []
    for opt in options:
        label = opt.get(f"label_{lang}", opt.get("label_zh", "Menu"))
        intent = opt.get("intent")
        items.append({"label": label, "text": label, "intent": intent})
    return items

def get_main_menu_quick_replies(lang: str) -> dict:
    """Generate Quick Reply objects for the main menu."""
    items = get_menu_items(lang)
    start_label = "🔥 Start / 开始"
    if lang == "zh": start_label = "🔥 开始"
    if lang == "th": start_label = "🔥 เริ่มต้น"
    
    # We can add a "Start" or just list the items.
    # User said: "Every page preserve menu options"
    # So we list the main menu items.
    
    quick_reply_items = []
    for item in items:
        quick_reply_items.append({
            "type": "action",
            "action": {
                "type": "message",
                "label": item["label"],
                "text": item["text"]
            }
        })
        
    return {"items": quick_reply_items}

def build_menu_response(lang: str, is_first_time: bool = False, request_id: str = None) -> list:
    """Construct the menu response messages with Quick Replies."""
    
    # 1. Welcome Message
    welcome_text = ""
    if is_first_time:
        greeting = render("greeting", lang) or "Welcome!"
        welcome_text += greeting + "\n\n"
    
    menu_welcome = render(f"menu_welcome_{lang}", lang)
    if not menu_welcome:
        menu_welcome = render("menu_welcome_en", "en")
    
    welcome_text += menu_welcome or "Menu:"

    # 2. Template Message (Buttons)
    # We keep the visual buttons but update actions to send Text (Label) instead of Number.
    items = get_menu_items(lang)
    
    # LINE Button Template allows max 4 buttons usually. 
    # If we have 5, we might need a Carousel or just rely on Quick Replies.
    # menu.json has 5 options. 
    # Strategy: Use Carousel Template if > 4, or just send text + Quick Replies.
    # Because user emphasizes "Clicking" and "Every page", Quick Replies are the primary navigation.
    # But for the "Menu" command, a nice Visual Card (Carousel) is good.
    
    # Let's create a Carousel Column for the menu.
    # Actually, let's keep it simple: 
    # If > 4 items, we can split into 2 columns or use Quick Replies primarily.
    # Let's try to fit into Quick Replies and a Text message for now, 
    # OR a Carousel.
    
    # Let's assume we use a Carousel to fit 5 items.
    cols = []
    
    # Create chunks of 3-4 buttons per column
    chunk_size = 3
    for i in range(0, len(items), chunk_size):
        chunk = items[i:i+chunk_size]
        actions = []
        for item in chunk:
            actions.append({
                "type": "message",
                "label": item["label"][:20], # Label limit
                "text": item["text"]
            })
        
        cols.append({
            "thumbnailImageUrl": "https://images.unsplash.com/photo-1621416894569-0f39ed31d247?ixlib=rb-1.2.1&auto=format&fit=crop&w=1000&q=80", # Generic crypto generic
            "title": render(f"menu_title_{lang}", lang) or "Menu",
            "text": render(f"menu_text_{lang}", lang) or "Select an option",
            "actions": actions
        })

    template_msg = {
        "type": "template",
        "altText": "SabaiCrypto Menu",
        "template": {
            "type": "carousel",
            "columns": cols
        }
    }
    
    messages = []
    messages.append({"type": "text", "text": welcome_text})
    
    template_msg["quickReply"] = get_main_menu_quick_replies(lang)
    messages.append(template_msg) # The carousel
    
    return messages
