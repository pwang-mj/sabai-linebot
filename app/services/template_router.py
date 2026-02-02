"""
Template Router Module
Rules-based engine to select risk/info templates for asset queries.

Template IDs:
  T01: Blue-chip (BTC, ETH, major assets) - market cap rank <=20
  T03: Contract/Leverage warnings
  T04: Conservative fallback (low cap, info insufficient)
  T05: Stablecoin specific
  T06: Meme coin specific
  T07: CRITICAL SECURITY (private keys, airdrop scams, etc.)
  T08: KOL/influencer-influenced
  T09: Long-term holding/DCA
  T10: Tax/compliance
"""

import logging
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)

# High-risk keywords (trigger T07 - security)
SECURITY_BLACKLIST = {
    "私钥", "助记词", "seed", "private key", "secret",
    "授权", "approve", "allowance",
    "空投", "airdrop", "claim",
    "客服", "官方帮我", "官方指导"
}

# Context keywords for T03 (contract/leverage)
LEVERAGE_KEYWORDS = {
    "合约", "contract", "杠杆", "leverage",
    "爆仓", "liquidation", "futures", "perp"
}

# Context keywords for T01 (buy signal)
BUY_KEYWORDS = {
    "可以买", "值得吗", "要不要", "能不能买", "should i buy",
    "要买", "想买", "适合买", "建议买"
}

# Context keywords for T08 (kol/recommendation)
KOL_KEYWORDS = {
    "老师", "朋友推荐", "群", "带单", "喊单", "kol", "influencer"
}

# Context keywords for T09 (long-term/dca)
LONGTERM_KEYWORDS = {
    "定投", "长期", "dca", "hold long", "买入持有",
    "长期持有", "hodl"
}

# Context keywords for T10 (tax/compliance)
TAX_KEYWORDS = {
    "税", "tax", "合规", "compliance", "vat"
}


def _check_security_blacklist(text: str) -> bool:
    """Return True if text contains dangerous keywords (T07)."""
    text_lower = (text or "").lower()
    for keyword in SECURITY_BLACKLIST:
        if keyword.lower() in text_lower:
            return True
    return False


def _extract_context_templates(text: str) -> List[str]:
    """Extract additional templates based on context keywords (T03, T01, T08, T09, T10)."""
    text_lower = (text or "").lower()
    templates = []
    
    if any(kw.lower() in text_lower for kw in LEVERAGE_KEYWORDS):
        templates.append("T03")
    
    if any(kw.lower() in text_lower for kw in BUY_KEYWORDS):
        templates.append("T01")
    
    if any(kw.lower() in text_lower for kw in KOL_KEYWORDS):
        templates.append("T08")
    
    if any(kw.lower() in text_lower for kw in LONGTERM_KEYWORDS):
        templates.append("T09")
    
    if any(kw.lower() in text_lower for kw in TAX_KEYWORDS):
        templates.append("T10")
    
    # Remove duplicates while preserving order
    seen = set()
    result = []
    for t in templates:
        if t not in seen:
            result.append(t)
            seen.add(t)
    
    return result


def _select_main_template(intel: Dict[str, Any]) -> str:
    """
    Select main template (T01, T04, T05, T06) based on coin metadata.
    
    Logic:
      - stablecoin -> T05
      - meme -> T06
      - market_cap_rank <=20 -> T01
      - market_cap_rank 21-200 -> T04
      - market_cap_rank >200 or None -> T04 (conservative)
    """
    if not intel:
        return "T04"  # fallback
    
    categories = intel.get("categories", []) or []
    rank = intel.get("market_cap_rank")
    
    # Check category
    categories_lower = [c.lower() for c in categories]
    if "stablecoin" in categories_lower:
        return "T05"
    if "meme" in categories_lower:
        return "T06"
    
    # Check market cap rank
    if rank is not None:
        if rank <= 20:
            return "T01"
        elif rank <= 200:
            return "T04"
        else:
            return "T04"
    
    # No rank or info insufficient
    return "T04"


def route(symbol: str, intel: Optional[Dict[str, Any]], user_text: str) -> List[str]:
    """
    Route a symbol query to a list of template IDs.
    
    Priority:
      1. Security blacklist -> [T07]
      2. Coin metadata -> main template (T01/T04/T05/T06)
      3. Context keywords -> additional templates (T03/T01/T08/T09/T10)
      4. Fallback -> [T01]
    
    Returns list of template IDs like ["T06", "T03", "T01"] (no duplicates, ordered).
    """
    symbol = (symbol or "").strip().upper()
    user_text = (user_text or "").strip()
    
    # Priority 1: Security check
    if _check_security_blacklist(user_text):
        logger.info(f"route: {symbol} blocked by security blacklist -> [T07]")
        return ["T07"]
    
    # Priority 2: Main template based on coin metadata
    main = _select_main_template(intel)
    templates = [main]
    
    # Priority 3: Context keywords (may add T03, T01, T08, T09, T10)
    context = _extract_context_templates(user_text)
    for t in context:
        if t not in templates:
            templates.append(t)
    
    # Remove duplicates while preserving order
    seen = set()
    result = []
    for t in templates:
        if t not in seen:
            result.append(t)
            seen.add(t)
    
    # Fallback if empty
    if not result:
        result = ["T01"]
    
    logger.info(f"route: {symbol} intel={intel.get('name') if intel else 'None'} user_text_sample={user_text[:40]}... -> {result}")
    return result
