"""
Asset Analyzer Module
Orchestrates symbol detection, intel fetching, and template routing.
Provides analyze() as the main entry point for asset queries.
"""

import logging
from typing import Dict, Optional, List, Any

from .asset_intel import detect_symbol, fetch_coin_intel
from .template_router import route

logger = logging.getLogger(__name__)


class AssetAnalyzer:
    """Analyzes user text for asset queries and returns templates + intel."""
    
    @staticmethod
    def analyze(user_text: str) -> Optional[Dict[str, Any]]:
        """
        Analyze user input for cryptocurrency symbol query.
        
        Supports both "BTC" and "BTC 私钥管理" formats.
        Returns dict with keys:
          - symbol: str (e.g., 'BTC')
          - intel: dict (name, categories, market_cap_rank, id) or None if fetch failed
          - templates: list[str] (template IDs like ['T06', 'T03'])
        
        Returns None if not a symbol query.
        """
        user_text = (user_text or "").strip()
        if not user_text:
            return None
        
        # Detect if this is a symbol query (may include context like "BTC 私钥管理")
        symbol = detect_symbol(user_text)
        if not symbol:
            logger.debug(f"analyze: '{user_text}' is not a symbol query")
            return None
        
        logger.info(f"analyze: detected symbol '{symbol}' in '{user_text}'")
        
        # Fetch coin intel (may be None if not found)
        intel = fetch_coin_intel(symbol)
        if intel is None:
            logger.warning(f"analyze: {symbol} intel fetch failed; falling back to conservative route")
        
        # Route to templates (pass full user_text to route, not just symbol)
        # This allows context keywords like "私钥", "杠杆", etc. to be analyzed
        templates = route(symbol, intel, user_text)
        
        result = {
            "symbol": symbol,
            "intel": intel,
            "templates": templates
        }
        
        logger.info(f"analyze result: symbol={symbol} templates={templates} intel_name={intel.get('name') if intel else 'None'}")
        return result


def analyze(user_text: str) -> Optional[Dict[str, Any]]:
    """Convenience function to call AssetAnalyzer.analyze()."""
    return AssetAnalyzer.analyze(user_text)

analyze_asset_query = analyze
