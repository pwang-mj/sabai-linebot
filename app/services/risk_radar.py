"""
Risk Radar Module
Implements the 'Risk Traffic Light System' MVP.
Aggregates external info (RSS), classifies events, and calculates risk levels.
"""

import json
import logging
import time
import requests
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Dict, Any, Optional, Set
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from deep_translator import GoogleTranslator

logger = logging.getLogger(__name__)

# --- Data Structures ---

class RiskLevel(Enum):
    RED = "RED"       # Critical Risk / High Uncertainty
    YELLOW = "YELLOW" # Caution / Watchlist
    GREEN = "GREEN"   # Low Risk Detected (Stable)
    GRAY = "GRAY"     # Insufficient Info

class EventType(Enum):
    SECURITY = "SECURITY"
    REGULATORY = "REGULATORY"
    EXCHANGE = "EXCHANGE"
    PROJECT = "PROJECT"
    MARKET_HYPE = "MARKET_HYPE"
    UNKNOWN = "UNKNOWN"

@dataclass
class RiskEvent:
    id: str  # Unique ID (e.g., hash of url)
    title: str
    summary: str
    url: str
    source_name: str
    published_at: float  # Unix timestamp
    event_type: EventType
    severity: int  # 1-10
    matched_keywords: List[str]

    def to_dict(self):
        return {
            "title": self.title,
            "url": self.url,
            "source": self.source_name,
            "type": self.event_type.value,
            "severity": self.severity,
            "time": time.strftime("%Y-%m-%d %H:%M", time.localtime(self.published_at))
        }

@dataclass
class RiskAssessment:
    symbol: str
    light: RiskLevel
    score: float
    reasons: List[str]
    events: List[RiskEvent]
    sources_checked: int
    updated_at: float

# --- Configuration & Caching ---

CONFIG_PATH = Path(__file__).parent.parent.parent / "content" / "radar_sources.json"
FEED_CACHE = {}  # {source_url: {"items": [...], "timestamp": float}}
FEED_CACHE_TTL = 300  # 5 minutes (Optimized for Real-Time)
MAX_THREADS = 5

# Translation Cache: {(text, target_lang): translated_text}
TRANSLATION_CACHE = {}

def _translate_text(text: str, target_lang: str) -> str:
    """Translate text with simple memory caching."""
    if not text or target_lang == "en":  # No translation needed for English (source is English)
        return text
    
    # Check cache
    cache_key = (text, target_lang)
    if cache_key in TRANSLATION_CACHE:
        return TRANSLATION_CACHE[cache_key]
    
    try:
        # Check for Thai special code "th" or Chinese "zh-CN"
        # GoogleTranslator uses 'zh-CN' for simplified Chinese usually, but let's check input
        lang_code = target_lang
        if target_lang == "zh":
            lang_code = "zh-CN"
            
        translated = GoogleTranslator(source='auto', target=lang_code).translate(text)
        if translated:
            TRANSLATION_CACHE[cache_key] = translated
            return translated
    except Exception as e:
        print(f"Translation failed for '{text[:20]}...': {e}")
        # Return original on failure
        return text
    
    return text

def _load_config() -> Dict[str, Any]:
    try:
        if not CONFIG_PATH.exists():
            logger.error(f"Config file not found: {CONFIG_PATH}")
            return {}
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Failed to load radar config: {e}")
        return {}

CONFIG = _load_config()

# --- Helper Functions ---

def _clean_text(text: str) -> str:
    """Remove HTML tags and extra whitespace."""
    if not text:
        return ""
    # Remove HTML tags using regex (simple version for MVP)
    text = re.sub(r'<[^>]+>', '', text)
    return " ".join(text.split())

def _parse_rss(content: bytes) -> List[Dict[str, Any]]:
    """Parse RSS 2.0 or Atom XML content."""
    items = []
    try:
        root = ET.fromstring(content)
        # Check if RSS (has 'channel') or Atom (has 'entry')
        if root.tag.endswith('rss'):
            channel = root.find('channel')
            if channel is not None:
                for item in channel.findall('item'):
                    title = item.find('title')
                    link = item.find('link')
                    desc = item.find('description') # or content:encoded
                    pub_date = item.find('pubDate')
                    
                    items.append({
                        "title": title.text if title is not None else "",
                        "link": link.text if link is not None else "",
                        "summary": desc.text if desc is not None else "",
                        # Simple pubDate parser could be added here, for now use current time if parsing fails
                        "pub_date": pub_date.text if pub_date is not None else ""
                    })
        elif root.tag.endswith('feed'): # Atom
            for entry in root.findall('{http://www.w3.org/2005/Atom}entry'):
                title = entry.find('{http://www.w3.org/2005/Atom}title')
                link = entry.find('{http://www.w3.org/2005/Atom}link')
                summary = entry.find('{http://www.w3.org/2005/Atom}summary')
                if summary is None:
                    summary = entry.find('{http://www.w3.org/2005/Atom}content')
                
                href = link.attrib.get('href') if link is not None else ""
                
                items.append({
                    "title": title.text if title is not None else "",
                    "link": href,
                    "summary": summary.text if summary is not None else "",
                    "pub_date": "" # Atom date parsing omitted for brevity in MVP
                })
    except Exception as e:
        logger.warning(f"XML parse error: {e}")
    return items

def _parse_cryptopanic(content: bytes) -> List[Dict[str, Any]]:
    """Parse CryptoPanic JSON API response."""
    items = []
    try:
        data = json.loads(content)
        results = data.get("results", [])
        for post in results:
            title = post.get("title", "")
            # CryptoPanic provides 'domain' as source
            domain = post.get("domain", "cryptopanic.com")
            url = post.get("url", "") # This is CP link, usually redirects
            # Use created_at
            pub_date = post.get("created_at", "")
            
            # Panic score?
            is_important = post.get("votes", {}).get("important", 0) > 0
            
            items.append({
                "title": title,
                "link": url,
                "summary": f"[Source: {domain}] {title}", # CP often has no summary, just title
                "pub_date": pub_date,
                "extra_weight": 2 if is_important else 0 # Boost specific events
            })
    except Exception as e:
        logger.warning(f"CryptoPanic parse error: {e}")
    return items

def _parse_binance(content: bytes) -> List[Dict[str, Any]]:
    """Parse Binance Announcements JSON API."""
    items = []
    try:
        data = json.loads(content)
        # Binance API structure: data -> catalogs -> articles
        # But the public endpoint usually returns list in data
        articles = data.get("data", {}).get("catalogs", [])
        
        # Flatten if needed, or simply extract from 'articles' key if using article list endpoint
        # For endpoint: /bapi/composite/v1/public/cms/article/list/query?type=1...
        # structure is data.catalogs[].articles[]
        
        raw_articles = []
        if isinstance(data.get("data"), list):
             raw_articles = data.get("data")
        elif "catalogs" in data.get("data", {}):
             for cat in data.get("data", {}).get("catalogs", []):
                 raw_articles.extend(cat.get("articles", []))
        
        for art in raw_articles:
            title = art.get("title", "")
            code = art.get("code", "")
            # Release time: releaseDate (ms)
            ts = art.get("releaseDate", 0)
            
            items.append({
                "title": f"[Binance] {title}",
                "link": f"https://www.binance.com/en/support/announcement/{code}",
                "summary": title,
                "pub_date": ts, # timestamp
                "extra_weight": 3 # Official source boost
            })
    except Exception as e:
        logger.warning(f"Binance parse error: {e}")
    return items


def _fetch_feed(source: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Fetch and parse a single RSS feed with caching."""
    url = source.get("url")
    if not url:
        return []
        
    # Check cache
    if url in FEED_CACHE:
        entry = FEED_CACHE[url]
        if time.time() - entry["timestamp"] < FEED_CACHE_TTL:
            return entry["items"]
            
    try:
        # User-Agent is sometimes required
        headers = {"User-Agent": "Mozilla/5.0"}
        resp = requests.get(url, headers=headers, timeout=10)
        resp.raise_for_status()
        
        stype = source.get("type", "rss")
        if stype == "rss":
            items = _parse_rss(resp.content)
        elif stype == "json_cryptopanic":
            items = _parse_cryptopanic(resp.content)
        elif stype == "json_binance":
            items = _parse_binance(resp.content)
        else:
            items = []
            
        # Update cache
        FEED_CACHE[url] = {
            "items": items,
            "timestamp": time.time()
        }
        return items
    except Exception as e:
        logger.warning(f"Failed to fetch feed {source.get('name')}: {e}")
        return []

def _symbol_matches(text: str, symbol: str) -> bool:
    """
    Check if symbol corresponds to the text.
    Simple MVP: Word boundary match, specific common pairs.
    """
    text = text.lower()
    symbol = symbol.lower()
    
    # Exact word match
    if re.search(r'\b' + re.escape(symbol) + r'\b', text):
        return True
    
    # Common mappings (Hardcoded for MVP)
    mappings = {
        "btc": ["bitcoin"],
        "eth": ["ethereum"],
        "sol": ["solana"],
        "bnb": ["binance coin"],
        "usdt": ["tether"],
        "xrp": ["ripple"],
        "doge": ["dogecoin"],
        "ada": ["cardano"]
    }
    
    if symbol in mappings:
        for alias in mappings[symbol]:
            if alias in text:
                return True
                
    return False

def _analyze_event(item: Dict[str, Any], source: Dict[str, Any], symbol: str, config: Dict[str, Any]) -> Optional[RiskEvent]:
    """Classify an RSS item into a RiskEvent if relevant to symbol."""
    title = _clean_text(item.get("title", ""))
    summary = _clean_text(item.get("summary", ""))
    full_text = f"{title} {summary}"
    
    if not _symbol_matches(full_text, symbol):
        return None
        
    # Keyword classification
    keywords = config.get("keywords", {})
    best_type = EventType.PROJECT # Default if matched but no specific keyword
    
    # Default severity from keyword match
    max_severity = 0
    matched_words = []
    
    # Check for extra_weight from source (e.g. Binance/Important CP)
    source_boost = item.get("extra_weight", 0)

    
    found_any_keyword = False
    
    for k_type, k_data in keywords.items():
        weight = k_data.get("weight", 0)
        words = k_data.get("words", [])
        
        for w in words:
            # Use word boundary to avoid partial matches (e.g. "shack" matching "hack")
            pattern = r'(?i)\b' + re.escape(w) + r'\b'
            if re.search(pattern, full_text):
                found_any_keyword = True
                matched_words.append(w)
                # Keep highest severity category
                if weight > max_severity:
                    max_severity = weight
                    try:
                        best_type = EventType(k_type)
                    except ValueError:
                        pass
    
    # If symbol matches but no keywords match:
    # If source_boost is high (Official/Important), treat as PROJECT event with boost
    if not found_any_keyword:
        if source_boost >= 3: # Binance or official
             best_type = EventType.EXCHANGE
             max_severity = 5 + source_boost
             matched_words.append("official_source")
        else:
             best_type = EventType.MARKET_HYPE # Fallback
             max_severity = 2 + source_boost # Low severity + boost
    else:
        # Add boost to keyword severity
        max_severity += source_boost
        
    # Cap severity at 10
    max_severity = min(10, max_severity)

        
    return RiskEvent(
        id=str(abs(hash(item.get("link", "") + title))),
        title=title,
        summary=summary[:200] + "..." if len(summary) > 200 else summary,
        url=item.get("link", ""),
        source_name=source.get("name", "Unknown"),
        published_at=time.time(), # Mock time for MVP rss parser
        event_type=best_type,
        severity=max_severity,
        matched_keywords=list(set(matched_words))
    )

# --- Main Logic ---

def analyze_risk_light(symbol: str, lang: str = "en") -> RiskAssessment:
    """
    Core function: Analyzes risk for a given symbol based on aggregated feeds.
    Translate titles if lang != 'en'.
    """
    symbol = symbol.upper()
    if not CONFIG:
        return RiskAssessment(symbol, RiskLevel.GRAY, 0, ["Configuration error"], [], 0, time.time())
    
    sources = [s for s in CONFIG.get("sources", []) if s.get("enabled")]
    if not sources:
        return RiskAssessment(symbol, RiskLevel.GRAY, 0, ["No sources enabled"], [], 0, time.time())
        
    # Fetch all feeds (Threaded)
    items_by_source = []
    with ThreadPoolExecutor(max_workers=MAX_THREADS) as executor:
        future_to_source = {executor.submit(_fetch_feed, s): s for s in sources}
        for future in as_completed(future_to_source):
            src = future_to_source[future]
            try:
                items = future.result()
                if items:
                    items_by_source.append((src, items))
            except Exception as e:
                logger.error(f"Error fetching {src.get('name')}: {e}")
                
    if not items_by_source:
        return RiskAssessment(symbol, RiskLevel.GRAY, 0, ["Data sources unreachable"], [], 0, time.time())

    # Analyze events
    relevant_events = []
    for src, items in items_by_source:
        for item in items:
            # Check last 3 days only? For MVP, assume feed is recent
            event = _analyze_event(item, src, symbol, CONFIG)
            if event:
                relevant_events.append(event)
                
    # Sort events by severity (desc) then specific risk type logic
    relevant_events.sort(key=lambda x: x.severity, reverse=True)
    top_events = relevant_events[:3] # Keep top 3 for display
    
    # Calculate Risk Light
    light = RiskLevel.GREEN # Default if events found but low risk
    reasons = []
    score = 0
    
    thresholds = CONFIG.get("risk_thresholds", {})
    red_thresh = thresholds.get("RED", 8)
    yellow_thresh = thresholds.get("YELLOW", 5)
    
    max_sev = 0
    if relevant_events:
        max_sev = max(e.severity for e in relevant_events)
        
        # Rule-based Light Determination
        has_security = any(e.event_type == EventType.SECURITY and e.severity >= 8 for e in relevant_events)
        has_regulatory_high = any(e.event_type == EventType.REGULATORY and e.severity >= 9 for e in relevant_events)
        
        has_exchange = any(e.event_type == EventType.EXCHANGE and e.severity >= 6 for e in relevant_events)
        has_regulatory_med = any(e.event_type == EventType.REGULATORY and e.severity >= 5 for e in relevant_events)
        has_project_med = any(e.event_type == EventType.PROJECT and e.severity >= 6 for e in relevant_events)
        
        if has_security:
            light = RiskLevel.RED
            reasons.append("RISK_SECURITY_CRITICAL")
        elif has_regulatory_high:
            light = RiskLevel.RED
            reasons.append("RISK_REGULATORY_MAJOR")
        elif has_exchange:
            light = RiskLevel.YELLOW
            reasons.append("RISK_EXCHANGE_ALERT")
        elif has_regulatory_med:
            light = RiskLevel.YELLOW
            reasons.append("RISK_REGULATORY_NOTICE")
        elif has_project_med:
            light = RiskLevel.YELLOW
            reasons.append("RISK_PROJECT_CRITICAL")
        else:
            light = RiskLevel.GREEN
            # reasons.append("✅ No major negative events found in last 24h") 
            # Logic below handles generic green
            
    else:
        # No events found -> GRAY (if not enough sources checked) or GREEN (if checked many sources and found nothing)?
        # For MVP, if we checked sources but found NOTHING relative to this symbol, it usually means it's quiet.
        # However, for obscure coins, it means 'Gray'.
        # Let's use a simple heuristic: if major coin (in mapping), assume Green. If unknown, Gray.
        # Load from config to avoid hardcoding
        known_coins = set(CONFIG.get("known_major_coins", ["BTC", "ETH", "SOL", "BNB"])) 
        if symbol in known_coins:
            light = RiskLevel.GREEN
            reasons.append("RISK_SAFE_GREEN")
        else:
            light = RiskLevel.GRAY
            reasons.append("RISK_SAFE_GRAY")

    # Translate titles for the top events before returning
    if top_events and lang != "en":
        for i, event in enumerate(top_events):
            translated_title = _translate_text(event.title, lang)
            # Create a shallow copy with new title to avoid modifying cache objects if they were shared (though currently they are fresh objects from _analyze_event)
            # But wait, relevant_events are created in _analyze_event which returns a NEW RiskEvent.
            # So modifying top_events[i] is safe for this request, but let's be clean.
            # We can just update the title since RiskEvent is a dataclass (mutable by default unless frozen=True)
            # RiskEvent is not frozen.
            event.title = translated_title

    return RiskAssessment(
        symbol=symbol,
        light=light,
        score=float(max_sev * 10), # Simple score
        reasons=reasons,
        events=top_events,
        sources_checked=len(items_by_source),
        updated_at=time.time()
    )

if __name__ == "__main__":
    # Test stub
    logging.basicConfig(level=logging.INFO)
    print("Testing Risk Radar...")
    res = analyze_risk_light("BTC")
    print(f"Result for BTC: {res.light.value} - {res.reasons}")
    for e in res.events:
        print(f" - [{e.event_type.name}] {e.title} ({e.source_name})")
