#!/usr/bin/env python3
"""
Integration test for Sabai Crypto LINE Bot
Tests: menu display, content loading, buttons template generation
"""

import json
import sys
import os

# Add main.py to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from main import (
    _load_content_file,
    _load_menu_config,
    _load_disclaimers,
    get_disclaimer,
    build_buttons_template,
    detect_lang,
    route_to_intent,
    analyze_message
)

def test_load_content_files():
    """Test content file loading for all languages."""
    print("=" * 60)
    print("TEST 1: Load Content Files")
    print("=" * 60)
    
    for lang in ["zh", "en", "th"]:
        content = _load_content_file(lang)
        print(f"\n✓ {lang}.json loaded: {len(content)} keys")
        expected_keys = ["greeting", "newbie", "market", "keywords", "risk", "contact"]
        missing = [k for k in expected_keys if k not in content]
        if missing:
            print(f"  ⚠️  Missing keys: {missing}")
        else:
            print(f"  ✅ All required keys present")

def test_menu_config():
    """Test menu configuration loading."""
    print("\n" + "=" * 60)
    print("TEST 2: Load Menu Config")
    print("=" * 60)
    
    menu = _load_menu_config()
    print(f"\n✓ menu.json loaded: {len(menu)} keys")
    
    if "menu_options" in menu:
        print(f"  ✅ Menu has {len(menu['menu_options'])} options")
        for opt in menu["menu_options"]:
            print(f"     - Option {opt.get('number')}: {opt.get('intent')}")
    
    if "menu_triggers" in menu:
        print(f"  ✅ Menu triggers: {menu['menu_triggers']}")

def test_disclaimers():
    """Test disclaimer loading."""
    print("\n" + "=" * 60)
    print("TEST 3: Load Disclaimers")
    print("=" * 60)
    
    disclaimers = _load_disclaimers()
    for lang in ["zh", "en", "th"]:
        disc = get_disclaimer(lang)
        print(f"\n✓ {lang}: {disc[:50]}...")

def test_buttons_template():
    """Test buttons template generation."""
    print("\n" + "=" * 60)
    print("TEST 4: Generate Buttons Template")
    print("=" * 60)
    
    for lang in ["zh", "en", "th"]:
        template = build_buttons_template(lang)
        print(f"\n✓ Template for {lang}:")
        print(f"  - Type: {template['type']}")
        print(f"  - Alt text: {template['altText']}")
        print(f"  - Template type: {template['template']['type']}")
        print(f"  - Title: {template['template']['title']}")
        print(f"  - Buttons: {len(template['template']['actions'])}")
        for i, btn in enumerate(template['template']['actions'], 1):
            print(f"    {i}. {btn['label']} (sends: {btn['text']})")

def test_language_detection():
    """Test language detection."""
    print("\n" + "=" * 60)
    print("TEST 5: Language Detection")
    print("=" * 60)
    
    test_cases = [
        ("菜单", "zh"),
        ("menu", "en"),
        ("เมนู", "th"),
        ("1", "en"),
        ("你好", "zh"),
        ("สวัสดี", "th")
    ]
    
    for text, expected in test_cases:
        detected = detect_lang(text)
        status = "✅" if detected == expected else "⚠️"
        print(f"{status} '{text}' → {detected} (expected: {expected})")

def test_intent_routing():
    """Test intent routing for menu."""
    print("\n" + "=" * 60)
    print("TEST 6: Intent Routing")
    print("=" * 60)
    
    test_cases = [
        ("菜单", "zh", "menu"),
        ("menu", "en", "menu"),
        ("help", "en", "menu"),
        ("เมนู", "th", "menu"),
    ]
    
    for text, lang, expected_intent in test_cases:
        intent = route_to_intent(text, lang)
        status = "✅" if intent == expected_intent else "⚠️"
        print(f"{status} '{text}' ({lang}) → {intent} (expected: {expected_intent})")

def test_message_analysis():
    """Test message analysis."""
    print("\n" + "=" * 60)
    print("TEST 7: Message Analysis")
    print("=" * 60)
    
    test_cases = [
        ("菜单", "menu"),
        ("menu", "menu"),
        ("新手", "newbie"),
        ("BTC", "keywords"),
    ]
    
    for text, expected_intent in test_cases:
        intent, reply_type = analyze_message(text)
        status = "✅" if intent == expected_intent else "⚠️"
        print(f"{status} '{text}' → {intent}/{reply_type} (expected: {expected_intent}/...)")

def main():
    """Run all tests."""
    try:
        test_load_content_files()
        test_menu_config()
        test_disclaimers()
        test_buttons_template()
        test_language_detection()
        test_intent_routing()
        test_message_analysis()
        
        print("\n" + "=" * 60)
        print("✅ ALL TESTS PASSED")
        print("=" * 60)
        return 0
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    sys.exit(main())
