#!/usr/bin/env python3
"""
Diagnostic script for Sabai Crypto LINE Bot - 诊断脚本
"""

import os
import json
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def diagnose():
    print("=" * 70)
    print("🔍 SABAI CRYPTO LINE BOT - DIAGNOSTIC REPORT")
    print("=" * 70)
    
    # 1. Check environment variables
    print("\n1️⃣  ENVIRONMENT VARIABLES")
    print("-" * 70)
    
    channel_secret = os.getenv("LINE_CHANNEL_SECRET", "")
    access_token = os.getenv("LINE_ACCESS_TOKEN", "")
    
    if not channel_secret:
        print("❌ LINE_CHANNEL_SECRET not set in .env")
    else:
        print(f"✅ LINE_CHANNEL_SECRET configured (first 10 chars: {channel_secret[:10]}...)")
    
    if not access_token:
        print("❌ LINE_ACCESS_TOKEN not set in .env")
    else:
        print(f"✅ LINE_ACCESS_TOKEN configured (first 10 chars: {access_token[:10]}...)")
    
    # 2. Check content files
    print("\n2️⃣  CONTENT FILES")
    print("-" * 70)
    
    content_dir = Path("content")
    required_files = ["menu.json", "zh.json", "en.json", "th.json", "disclaimers.json"]
    
    if not content_dir.exists():
        print("❌ content/ directory does not exist")
    else:
        print(f"✅ content/ directory exists")
        for fname in required_files:
            fpath = content_dir / fname
            if fpath.exists():
                size = fpath.stat().st_size
                print(f"  ✅ {fname} ({size} bytes)")
                # Try to parse JSON
                try:
                    with open(fpath) as f:
                        json.load(f)
                    print(f"     ✓ JSON format valid")
                except json.JSONDecodeError as e:
                    print(f"     ❌ JSON format invalid: {e}")
            else:
                print(f"  ❌ {fname} missing")
    
    # 3. Check Python functions
    print("\n3️⃣  PYTHON CODE ANALYSIS")
    print("-" * 70)
    
    try:
        from main import (
            route_to_intent,
            analyze_message,
            build_buttons_template,
            detect_lang,
            _load_menu_config
        )
        print("✅ All required functions imported successfully")
        
        # Test route_to_intent
        test_input = "菜单"
        intent = route_to_intent(test_input, "zh")
        if intent == "menu":
            print(f"✅ route_to_intent('菜单', 'zh') → '{intent}' (CORRECT)")
        else:
            print(f"❌ route_to_intent('菜单', 'zh') → '{intent}' (EXPECTED: 'menu')")
        
        # Test analyze_message
        intent, reply_type = analyze_message(test_input)
        if intent == "menu":
            print(f"✅ analyze_message('菜单') → ({intent}, {reply_type}) (CORRECT)")
        else:
            print(f"❌ analyze_message('菜单') → ({intent}, {reply_type}) (EXPECTED: 'menu')")
        
        # Test build_buttons_template
        template = build_buttons_template("zh")
        if template.get("type") == "template":
            print(f"✅ build_buttons_template('zh') generates valid template")
        else:
            print(f"❌ build_buttons_template('zh') invalid output")
        
        # Test menu config loading
        menu_config = _load_menu_config()
        if menu_config.get("menu_triggers"):
            triggers = menu_config["menu_triggers"]
            if "菜单" in triggers:
                print(f"✅ Menu triggers loaded: {triggers[:3]}... (菜单 present)")
            else:
                print(f"⚠️  Menu triggers loaded but '菜单' not found: {triggers}")
        else:
            print(f"❌ Menu config not loaded properly")
            
    except Exception as e:
        print(f"❌ Error importing functions: {e}")
        import traceback
        traceback.print_exc()
    
    # 4. Webhook URL configuration
    print("\n4️⃣  WEBHOOK CONFIGURATION")
    print("-" * 70)
    print("""
To test your webhook:

1. Get your ngrok URL (if running locally):
   $ ngrok http 8000
   
2. Set Webhook URL in LINE Bot settings:
   https://xxxx.ngrok.io/webhook
   
3. Enable webhook in LINE Manager:
   https://manager.line.biz/
   
4. Check if Bot is responding:
   - Send "菜单" to your bot
   - Should receive Buttons Template
""")
    
    # 5. Troubleshooting checklist
    print("\n5️⃣  TROUBLESHOOTING CHECKLIST")
    print("-" * 70)
    print("""
If bot not responding to "菜单":

☐ 1. Check .env has correct LINE_CHANNEL_SECRET and LINE_ACCESS_TOKEN
     Edit .env or set environment variables

☐ 2. Verify Webhook URL in LINE Manager:
     Should be: https://your-domain.com/webhook
     (ngrok URL for local testing)

☐ 3. Check server is running:
     $ python3 -m uvicorn main:app --host 0.0.0.0 --port 8000

☐ 4. View logs for errors:
     Look for status code 401 (invalid token) or 403 (invalid signature)
     
☐ 5. Test webhook manually:
     $ curl -X POST http://localhost:8000/webhook \\
       -H "Content-Type: application/json" \\
       -H "X-Line-Signature: test" \\
       -d '{"events":[{"type":"message","message":{"type":"text","text":"菜单"},"replyToken":"test","source":{"userId":"test"}}]}'

☐ 6. Run integration test:
     $ python3 test_integration.py
""")
    
    print("\n" + "=" * 70)
    print("📝 For more help, see: DEPLOYMENT_CHECKLIST.md")
    print("=" * 70)

if __name__ == "__main__":
    diagnose()
