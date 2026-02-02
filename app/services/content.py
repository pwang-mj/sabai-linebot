import json
import logging
from pathlib import Path
from typing import Optional

# Content Management
CONTENT_DIR = Path(__file__).parent.parent.parent / "content"
_CONTENT_CACHE = {}

def load_content_file(lang: str) -> dict:
    """Load content file with caching."""
    if lang in _CONTENT_CACHE:
        return _CONTENT_CACHE[lang]
    path = CONTENT_DIR.joinpath(f"{lang}.json")
    if not path.exists():
        logging.warning(f"content file missing for lang={lang}: {path}")
        _CONTENT_CACHE[lang] = {}
        return {}
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
            _CONTENT_CACHE[lang] = data or {}
            return _CONTENT_CACHE[lang]
    except Exception:
        logging.exception(f"failed to load content file: {path}")
        _CONTENT_CACHE[lang] = {}
        return {}

def load_menu_file() -> dict:
    """Load menu.json."""
    path = CONTENT_DIR.joinpath("menu.json")
    if "menu" in _CONTENT_CACHE:
        return _CONTENT_CACHE["menu"]
    
    if not path.exists():
        _CONTENT_CACHE["menu"] = {}
        return {}
        
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
            _CONTENT_CACHE["menu"] = data or {}
            return _CONTENT_CACHE["menu"]
    except Exception:
        logging.exception(f"failed to load menu file")
        return {}

def render(intent: str, lang: str) -> Optional[str]:
    """Render content for intent from content/{lang}.json or menu.json."""
    data = load_content_file(lang)
    text = data.get(intent)
    if text:
        return text
    
    # Fallback to menu.json (e.g. for menu_welcome_zh)
    menu_data = load_menu_file()
    text = menu_data.get(intent)
    if text:
        return text
        
    return None
