import logging
from uuid import uuid4
from starlette.concurrency import run_in_threadpool

from app.config import DISCLAIMER, ONBOARDING_CONTINUE_TRIGGERS
from app.state import get_user_state
from app.utils import detect_lang
from app.core.bot import reply_text, reply_message
from app.services.content import render, load_content_file
from app.services.asset_service import analyze_asset_query
from app.services.risk_service import analyze_risk_light, format_risk_report

from app.handlers.intents import analyze_message, route_to_intent
from app.handlers.risk import detect_scam_keywords, detect_derivative_keywords
from app.handlers.menu import build_menu_response, get_main_menu_quick_replies
from app.handlers.onboarding import handle_onboarding

async def handle_event(event: dict, request_id: str = None):
    """Dispatch single LINE event."""
    
    event_type = event.get("type")
    reply_token = event.get("replyToken")
    source = event.get("source", {}) or {}
    user_id = source.get("userId") or "unknown"
    
    message = event.get("message", {}) or {}
    message_type = message.get("type")
    
    # We only handle text messages for now
    if message_type != "text":
        return

    text = message.get("text", "") or ""
    trunc_text = (text[:30] + "...") if len(text) > 30 else text
    
    # 1. State & Language
    state = get_user_state(user_id)
    
    # Check for numeric selection (reuse previous lang)
    # Check for numeric selection (reuse previous lang)
    # numeric_tokens = {"0", "1", "2", "3", "4", "5", "①", "②", "③", "④", "⑤"} 
    # Removed numeric tokens logic as per user request to move to click-only
    t_stripped = text.strip()
    
    # if t_stripped in numeric_tokens:
    #     lang_used = state.get("lang", "zh")
    # else:
    lang_used = detect_lang(text)
    state["lang"] = lang_used

    intent, predicted_reply_type = analyze_message(text)
    
    if request_id:
        logging.info(f"[{request_id}] user_id={user_id} text='{trunc_text}' lang={lang_used} intent={intent}")

    # ====== PRIORITY 1: SECURITY/SCAM ======
    if detect_scam_keywords(text):
        scam_reply = render("T07", lang_used) or "🚨 Security Warning: Do not share private keys!"
        # [Reply] Send Security Alert (Scam Detected)
        # [回复] 发送安全警告（检测到诈骗关键词）
        reply_text(reply_token, scam_reply + "\n\n" + DISCLAIMER, request_id=request_id, quickReply=get_main_menu_quick_replies(lang_used).get("items", []))
        return

    # ====== PRIORITY 2: DERIVATIVE RISK ======
    if detect_derivative_keywords(text):
        deriv_reply = render("T03", lang_used) or render("T03_GUIDE", lang_used) or "⚠️ High Risk Warning."
        # [Reply] Send Derivative/Leverage Risk Warning
        # [回复] 发送衍生品/杠杆交易风险警告
        reply_text(reply_token, deriv_reply + "\n\n" + DISCLAIMER, request_id=request_id, quickReply=get_main_menu_quick_replies(lang_used).get("items", []))
        return

    # ====== MENU TRIGGERS (Persistent) ======
    qr = get_main_menu_quick_replies(lang_used).get("items", [])
    quick_reply = {"items": qr}

    # ====== MENU INTENT ======
    if intent == "menu":
        state["last_menu"] = True
        state["lang"] = lang_used
        
        is_first_time = state.get("first_seen", True)
        state["first_seen"] = False
        
        menu_msgs = build_menu_response(lang_used, is_first_time, request_id)
        # build_menu_response already likely includes QR, but let's ensure consistency if we modify it
        # effectively it returns a list of messages. properties like quickReply are attached to messages.
        
        # [Display] Send Main Menu (Carousel + Welcome Text)
        # [展示] 发送主菜单（轮播卡片 + 欢迎语）
        reply_message(reply_token, menu_msgs, request_id=request_id)
        return

    # ====== CONTEXTUAL SUB-SELECTION (Newbie) ======
    # We replaced numeric options with button clicks (text keywords)
    if state.get("last_intent") == "newbie":
         # Check for specific sub-topic keywords based on Lang
         # These should match the buttons we will allow user to click
         # We define simple keyword matching here
         t_check = t_stripped.lower()
         
         # Map Keywords to Sub-Intents
         sub_intent = None
         # Simplified matching logic - localized keywords should be robust
         wallet_keys = {"wallet", "钱包", "กระเป๋า"}
         priv_keys = {"private key", "私钥", "private", "คีย์ส่วนตัว"}
         pub_keys = {"public key", "公钥", "public", "คีย์สาธารณะ"}
         
         if any(k in t_check for k in wallet_keys): sub_intent = "newbie_detail_1"
         elif any(k in t_check for k in priv_keys): sub_intent = "newbie_detail_2"
         elif any(k in t_check for k in pub_keys): sub_intent = "newbie_detail_3"
         
         if sub_intent:
             reply_content = render(sub_intent, lang_used)
             if reply_content:
                 # [Reply] Send specific newbie topic detail (Wallet/Private Key etc.)
                 # [回复] 发送新手引导的具体详情（钱包、私钥等）
                 reply_text(reply_token, reply_content, request_id=request_id, quickReply=quick_reply)
                 return

    # ====== ONBOARDING (Continue) ======
    if state["onboarding_step"] > 0 and not state.get("onboarding_completed"):
        if t_stripped.lower() in ONBOARDING_CONTINUE_TRIGGERS:
             # handle_onboarding returns (msg, continue_bool)
             ob_reply, _ = handle_onboarding(user_id, text, intent, request_id)
             if ob_reply:
                 # [Reply] Send next onboarding step content
                 # [回复] 发送新手引导的下一步内容
                 reply_text(reply_token, ob_reply, request_id=request_id, quickReply=quick_reply)
                 return
        else:
             # Abort onboarding
             state["onboarding_step"] = 0
             state["onboarding_completed"] = True
    
    # ====== START ONBOARDING ======
    if state.get("first_seen", True) and state["onboarding_step"] == 0:
         ob_reply, started = handle_onboarding(user_id, text, intent, request_id)
         if started:
             reply_text(reply_token, ob_reply + "\n\n" + DISCLAIMER, request_id=request_id, quickReply=quick_reply)
             return
    
    # ====== ASSET QUERY ======
    # We do this before standard intent render because generic text might look like intent="fallback"
    try:
        asset_result = await run_in_threadpool(analyze_asset_query, text)
    except Exception as e:
        logging.error(f"Asset query error: {e}")
        asset_result = None

    if asset_result:
        symbol = asset_result.get("symbol")
        templates = asset_result.get("templates", [])
        
        # Risk Radar
        risk_text = ""
        try:
            risk_res = await run_in_threadpool(analyze_risk_light, symbol, lang=lang_used)
            if risk_res:
                risk_text = "\n\n" + format_risk_report(risk_res, lang=lang_used)
        except Exception as e:
            logging.error(f"Risk Radar error: {e}")
            risk_text = ""

        # Render Templates
        asset_reply = ""
        for tid in templates:
            r = render(tid, lang_used)
            if r: asset_reply += r + "\n\n"
        
        if asset_reply:
            final_msg = asset_reply + risk_text
            # [Reply] Send Asset Analysis + Risk Radar
            # [回复] 发送资产分析结果 + 风险雷达报告
            reply_text(reply_token, final_msg.rstrip() + "\n\n" + DISCLAIMER, request_id=request_id, quickReply=quick_reply)
            return

    # ====== STANDARD INTENT RENDER ======
    # If not special case, try to render the intent
    rendered = render(intent, lang_used)
    if rendered:
        # Update last_intent if it's a major intent
        if intent in {"newbie", "market", "keywords", "risk", "contact"}:
            state["last_intent"] = intent
        
        # If intent is "newbie", we must attach the Sub-Menu Buttons
        if intent == "newbie":
            # Create a Buttons Template for sub-options
            # 1. Wallet, 2. Private Key, 3. Public Key
            # We use localized labels if possible, but hardcoded here for speed as per requested task focus
            
            lbl_wallet = "👛 Wallet / 钱包"
            lbl_priv = "🔑 Private Key / 私钥"
            lbl_pub = "📢 Public Key / 公钥"
            
            if lang_used == "zh":
                lbl_wallet = "👛 钱包"
                lbl_priv = "🔑 私钥"
                lbl_pub = "📢 公钥"
            elif lang_used == "th":
                lbl_wallet = "👛 กระเป๋า"
                lbl_priv = "🔑 คีย์ส่วนตัว"
                lbl_pub = "📢 คีย์สาธารณะ"

            sub_buttons = [
                {"type": "message", "label": lbl_wallet, "text": lbl_wallet},
                {"type": "message", "label": lbl_priv, "text": lbl_priv},
                {"type": "message", "label": lbl_pub, "text": lbl_pub},
            ]
            
            template_sub = {
                "type": "template",
                "altText": "Newbie Options",
                "template": {
                    "type": "buttons",
                    "text": "👇 Select a topic / 选择主题:",
                    "actions": sub_buttons
                }
            }
            
            template_sub["quickReply"] = quick_reply
            
            # Send Rendered Text + Buttons
            msgs = [
                {"type": "text", "text": rendered},
                template_sub
            ]
            # [Display] Send Newbie Intro Text + Sub-topic Selection Buttons
            # [展示] 发送新手入门介绍 + 子主题选择按钮
            reply_message(reply_token, msgs, request_id=request_id)
            return

        # [Reply] Send Standard knowledge response (Market, Contact, or Keywords Info)
        # [回复] 发送标准的知识库回答（如市场、联系方式或关键词解释）
        reply_text(reply_token, rendered + "\n\n" + DISCLAIMER, request_id=request_id, quickReply=quick_reply)
        return

    # ====== FALLBACK: SHOW MENU ======
    # If we reached here, we don't know what to do. Show menu text (fallback).
    # Re-using build_menu_response or just text fallback.
    # main.py used a defined text block.
    # ====== FALLBACK: SHOW MENU ======
    fallback_text = "I didn't understand. Select an option from the menu below."
    if lang_used == "zh": fallback_text = "未识别指令，请在下方菜单中选择所需功能。"
    if lang_used == "th": fallback_text = "ไม่เข้าใจคำสั่ง โปรดเลือกตัวเลือกจากเมนูด้านล่าง"
    
    # [Reply] Send Fallback message prompting user to use the menu
    # [回复] 发送兜底消息，引导用户使用菜单
    reply_text(reply_token, fallback_text + "\n\n" + DISCLAIMER, request_id=request_id, quickReply=quick_reply)
