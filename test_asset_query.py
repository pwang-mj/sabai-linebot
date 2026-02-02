#!/usr/bin/env python3
"""
Asset Query Tests
Tests the asset detection, intel fetching, and template routing.
"""

import sys
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

from app.services.asset_analyzer import analyze
from app.services.asset_intel import detect_symbol
from app.services.template_router import _check_security_blacklist

logger = logging.getLogger(__name__)


def test_symbol_detection():
    """Test 1: Symbol detection works correctly."""
    print("\n" + "=" * 70)
    print("TEST 1: Symbol Detection")
    print("=" * 70)
    
    test_cases = [
        ("BTC", "BTC"),
        ("$ETH", "ETH"),
        ("pepe", "PEPE"),
        ("SOL", "SOL"),
        ("菜单", None),  # Not a symbol
        ("hello", None),
    ]
    
    all_pass = True
    for input_text, expected in test_cases:
        result = detect_symbol(input_text)
        status = "✅" if result == expected else "❌"
        print(f"{status} detect_symbol('{input_text}') = {result} (expected {expected})")
        if result != expected:
            all_pass = False
    
    assert all_pass


def test_security_blacklist():
    """Test 3: Security blacklist detection."""
    print("\n" + "=" * 70)
    print("TEST 3: Security Blacklist")
    print("=" * 70)
    
    test_cases = [
        ("BTC 私钥管理", True),
        ("ETH approve 风险", True),
        ("SOL 空投合约", True),
        ("比特币行情", False),
        ("以太坊价格", False),
    ]
    
    all_pass = True
    for text, should_block in test_cases:
        is_blocked = _check_security_blacklist(text)
        status = "✅" if is_blocked == should_block else "❌"
        print(f"{status} blacklist('{text}') = {is_blocked} (expected {should_block})")
        if is_blocked != should_block:
            all_pass = False
    
    assert all_pass


def test_btc_query():
    """Test 1: BTC query should return T01 or T04."""
    print("\n" + "=" * 70)
    print("TEST (1): Query BTC - should return T01 (blue-chip)")
    print("=" * 70)
    
    result = analyze("BTC")
    assert result is not None, "analyze('BTC') returned None"
    
    print(f"✅ Result: symbol={result['symbol']}, templates={result['templates']}")
    intel = result['intel']
    if intel:
        print(f"   intel: name={intel['name']}, rank={intel['market_cap_rank']}, cat={intel['categories'][:2]}")
    else:
        print("   intel: (fetch failed, using conservative fallback)")
    
    # BTC should map to T01 (rank <=20) or T04 (fallback)
    main_template = result['templates'][0] if result['templates'] else None
    assert main_template in ["T01", "T04"], f"Template {main_template} unexpected (expected T01 or T04)"


def test_pepe_query():
    """Test 2: PEPE query should return T06 (meme)."""
    print("\n" + "=" * 70)
    print("TEST (2): Query PEPE - should return T06 (meme coin)")
    print("=" * 70)
    
    result = analyze("PEPE")
    assert result is not None, "analyze('PEPE') returned None"
    
    print(f"✅ Result: symbol={result['symbol']}, templates={result['templates']}")
    intel = result['intel']
    if intel:
        print(f"   intel: name={intel['name']}, rank={intel['market_cap_rank']}, cat={intel['categories'][:2]}")
    else:
        print("   intel: (fetch failed)")
    
    # PEPE should map to T06 (meme) or T04 (fallback)
    main_template = result['templates'][0] if result['templates'] else None
    assert main_template in ["T06", "T04"], f"Template {main_template} unexpected"


def test_security_context():
    """Test 3: 私钥/助记词 keywords trigger T07."""
    print("\n" + "=" * 70)
    print("TEST (3): 'BTC 私钥管理' - should force T07 (security)")
    print("=" * 70)
    
    result = analyze("BTC 私钥管理")
    assert result is not None, "analyze returned None"
    
    templates = result['templates']
    print(f"✅ Result: templates={templates}")
    
    assert templates[0] == "T07", f"Expected T07 first, got {templates[0]}"


def test_contract_context():
    """Test 4: 合约/杠杆 keywords add T03."""
    print("\n" + "=" * 70)
    print("TEST (4): 'SOL 合约' - should include T03 (contract)")
    print("=" * 70)
    
    result = analyze("SOL 合约")
    assert result is not None, "analyze returned None"
    
    templates = result['templates']
    print(f"✅ Result: templates={templates}")
    
    assert "T03" in templates, f"Expected T03 in templates, got {templates}"


def test_api_failure_fallback():
    """Test 5: API failure should not crash, return conservative fallback."""
    print("\n" + "=" * 70)
    print("TEST (5): API Failure Fallback - non-existent coin 'XXXFAKE99'")
    print("=" * 70)
    
    # Query a coin that likely doesn't exist
    result = analyze("XXXFAKE99")
    
    assert result is not None, "analyze returned None (should still return result with T04 fallback)"
    
    print(f"✅ Result: symbol={result['symbol']}, templates={result['templates']}")
    
    intel = result['intel']
    if intel is None:
        print("   intel: None (API or search failed as expected)")
    
    templates = result['templates']
    # Should fall back to T04 or T01 (conservative)
    assert templates and templates[0] in ["T04", "T01"], f"Unexpected templates: {templates}"


def main():
    """Run all tests."""
    print("\n" + "╔" + "=" * 68 + "╗")
    print("║ ASSET QUERY TEST SUITE")
    print("╚" + "=" * 68 + "╝")
    
    results = []
    
    # Basic detection tests
    results.append(("Symbol Detection", test_symbol_detection()))
    results.append(("Security Blacklist", test_security_blacklist()))
    
    # Template routing tests (require CoinGecko API)
    print("\n⏳ Running template routing tests (requires CoinGecko API)...")
    results.append(("BTC Query -> T01", test_btc_query()))
    results.append(("PEPE Query -> T06", test_pepe_query()))
    results.append(("Security Context -> T07", test_security_context()))
    results.append(("Contract Context -> T03", test_contract_context()))
    results.append(("API Failure Fallback", test_api_failure_fallback()))
    
    # Summary
    print("\n" + "=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)
    for name, passed in results:
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{status}: {name}")
    
    total = len(results)
    passed = sum(1 for _, p in results if p)
    print(f"\nTotal: {passed}/{total} passed")
    
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
