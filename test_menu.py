#!/usr/bin/env python3
"""
Test menu functionality with detailed logging
"""

import json
import logging
import sys
from unittest.mock import Mock, patch

# Setup logging to see details
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

# Mock requests before importing main
sys.modules['requests'] = Mock()

from main import (
    build_buttons_template,
    route_to_intent,
    analyze_message,
    detect_lang
)

def test_menu_flow():
    print("\n" + "=" * 70)
    print("🧪 TEST: Menu Flow (输入'菜单')")
    print("=" * 70)
    
    test_text = "菜单"
    request_id = "test-req-001"
    
    # Step 1: Detect language
    print(f"\n1️⃣  detect_lang('{test_text}'):")
    lang = detect_lang(test_text)
    print(f"   → {lang}")
    
    # Step 2: Route to intent
    print(f"\n2️⃣  route_to_intent('{test_text}', '{lang}'):")
    intent = route_to_intent(test_text, lang)
    print(f"   → {intent}")
    
    # Step 3: Analyze message
    print(f"\n3️⃣  analyze_message('{test_text}'):")
    analyzed_intent, reply_type = analyze_message(test_text)
    print(f"   → intent={analyzed_intent}, reply_type={reply_type}")
    
    # Step 4: Build template
    print(f"\n4️⃣  build_buttons_template('{lang}'):")
    try:
        template = build_buttons_template(lang, request_id)
        print(f"   ✅ Template built successfully")
        print(f"   - Type: {template['type']}")
        print(f"   - AltText: {template['altText']}")
        print(f"   - Template type: {template['template']['type']}")
        print(f"   - Title: {template['template']['title']}")
        print(f"   - Buttons: {len(template['template']['actions'])}")
        
        # Print full template as JSON for inspection
        print(f"\n   Full template JSON:")
        print(json.dumps(template, indent=2, ensure_ascii=False))
        
    except Exception as e:
        print(f"   ❌ ERROR: {type(e).__name__}: {str(e)}")
        import traceback
        traceback.print_exc()
        import pytest
        pytest.fail(f"build_buttons_template raised {type(e).__name__}: {e}")
    
    print("\n" + "=" * 70)
    print("✅ MENU TEST PASSED")
    print("=" * 70)
    assert True

if __name__ == "__main__":
    success = test_menu_flow()
    sys.exit(0 if success else 1)
