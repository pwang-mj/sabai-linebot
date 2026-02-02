"""
Asset Intelligence Module
Fetches coin metadata from CoinGecko, with TTL caching (6 hours default).
Extracts: name, categories, market_cap_rank.
Does NOT fetch price, market_data, community_data, developer_data.
"""

import logging
import requests
import time
from typing import Optional, Dict, Any

# Configuration
COINGECKO_BASE_URL = "https://api.coingecko.com/api/v3"
CACHE_TTL_SECONDS = 6 * 3600  # 6 hours
CACHE = {}  # {symbol: {"data": {...}, "timestamp": float}}
SEARCH_CACHE = {}  # {query: {"coin_id": str, "timestamp": float}}

logger = logging.getLogger(__name__)


def _get_cached_search(query: str) -> Optional[str]:
    """Return cached coin_id if valid, else None."""
    if query in SEARCH_CACHE:
        entry = SEARCH_CACHE[query]
        if time.time() - entry["timestamp"] < CACHE_TTL_SECONDS:
            return entry["coin_id"]
        else:
            del SEARCH_CACHE[query]
    return None


def _set_cached_search(query: str, coin_id: str) -> None:
    """Cache a search result."""
    SEARCH_CACHE[query] = {"coin_id": coin_id, "timestamp": time.time()}


def _get_cached_intel(symbol: str) -> Optional[Dict[str, Any]]:
    """Return cached intel if valid, else None."""
    if symbol in CACHE:
        entry = CACHE[symbol]
        if time.time() - entry["timestamp"] < CACHE_TTL_SECONDS:
            return entry["data"]
        else:
            del CACHE[symbol]
    return None


def _set_cached_intel(symbol: str, data: Dict[str, Any]) -> None:
    """Cache intel data."""
    CACHE[symbol] = {"data": data, "timestamp": time.time()}


def search_coin(query: str) -> Optional[str]:
    """
    Search for a coin by symbol or name.
    Returns coin_id (e.g., 'bitcoin') or None if not found.
    
    Prioritizes exact symbol match, then tries partial match.
    """
    query = (query or "").strip().upper()
    if not query:
        return None
    
    # Check search cache first
    cached_id = _get_cached_search(query)
    if cached_id:
        logger.debug(f"search_coin: {query} found in cache -> {cached_id}")
        return cached_id
    
    try:
        logger.debug(f"search_coin: fetching {query} from CoinGecko")
        url = f"{COINGECKO_BASE_URL}/search"
        params = {"query": query}
        r = requests.get(url, params=params, timeout=5)
        r.raise_for_status()
        data = r.json()
        
        coins = data.get("coins", [])
        if not coins:
            logger.warning(f"search_coin: no results for {query}")
            return None
        
        # Try exact symbol match first
        for coin in coins:
            if coin.get("symbol", "").upper() == query:
                coin_id = coin.get("id")
                if coin_id:
                    _set_cached_search(query, coin_id)
                    logger.info(f"search_coin: {query} -> {coin_id} (exact match)")
                    return coin_id
        
        # Fallback to first result
        coin_id = coins[0].get("id")
        if coin_id:
            _set_cached_search(query, coin_id)
            logger.info(f"search_coin: {query} -> {coin_id} (first match)")
            return coin_id
        
        logger.warning(f"search_coin: {query} results have no id")
        return None
        
    except Exception as e:
        logger.exception(f"search_coin failed for {query}: {e}")
        return None


def fetch_coin_intel(symbol: str) -> Optional[Dict[str, Any]]:
    """
    Fetch coin metadata from CoinGecko.
    
    Returns dict with keys:
      - name: str
      - categories: list[str] (may be empty)
      - market_cap_rank: int or None
      - id: str (coin id)
    
    Returns None if not found or API error.
    """
    symbol = (symbol or "").strip().upper()
    if not symbol:
        return None
    
    # Check cache first
    cached = _get_cached_intel(symbol)
    if cached:
        logger.debug(f"fetch_coin_intel: {symbol} found in cache")
        return cached
    
    # Search for coin id
    coin_id = search_coin(symbol)
    if not coin_id:
        logger.warning(f"fetch_coin_intel: {symbol} not found in search")
        return None
    
    try:
        logger.debug(f"fetch_coin_intel: fetching {coin_id} from CoinGecko")
        url = f"{COINGECKO_BASE_URL}/coins/{coin_id}"
        params = {
            "localization": "false",
            "tickers": "false",
            "market_data": "false",  # no price
            "community_data": "false",
            "developer_data": "false",
            "sparkline": "false"
        }
        r = requests.get(url, params=params, timeout=5)
        r.raise_for_status()
        data = r.json()
        
        intel = {
            "name": data.get("name", "Unknown"),
            "categories": data.get("categories", []) or [],
            "market_cap_rank": data.get("market_cap_rank"),
            "id": coin_id
        }
        
        _set_cached_intel(symbol, intel)
        logger.info(f"fetch_coin_intel: {symbol} (id={coin_id}) cached, rank={intel['market_cap_rank']}, cat={intel['categories'][:2]}")
        return intel
        
    except Exception as e:
        logger.exception(f"fetch_coin_intel failed for {coin_id}: {e}")
        return None


def detect_symbol(text: str) -> Optional[str]:
    """
    Detect if text starts with a cryptocurrency symbol (e.g., BTC, ETH, PEPE, $BTC).
    
    Returns uppercase symbol (e.g., 'BTC') or None.
    Handles cases like "btc私钥" by extracting leading ASCII letters only.
    Filters out common English words to avoid false positives.
    """
    import re
    
    text = (text or "").strip()
    if not text:
        return None
    
    # Common words that are NOT crypto symbols (e.g., "hello", "menu", "help")
    COMMON_WORDS = {
        "HELLO", "WORLD", "HELP", "MENU", "YES", "NO", "OK", "NOW", "JUST",
        "ABOUT", "WHAT", "WHEN", "WHERE", "WHY", "HOW", "PLEASE", "THANKS",
        "GOOD", "GREAT", "NICE", "COOL", "BAD", "WRONG", "THANKS", "SORRY"
    }
    
    # Remove leading "$" if present
    if text.startswith("$"):
        text = text[1:]
    
    # Extract leading ASCII letters/numbers (before any non-ASCII character or space)
    # This handles cases like "btc私钥" -> "btc", "BTC help" -> "BTC", "$ETH_USDT" -> "ETH"
    match = re.match(r"^([A-Za-z0-9]{1,10})", text)
    if not match:
        return None
    
    symbol = match.group(1).upper()
    
    # Filter out common words
    if symbol not in COMMON_WORDS:
        # Ignore pure numeric strings (e.g. "1", "123") to prevent conflicts with menu selection
        if symbol.isdigit():
            return None
        return symbol
    
    return None
