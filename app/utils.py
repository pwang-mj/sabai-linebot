def detect_lang(text: str) -> str:
    """Detect language based on characters."""
    for ch in text:
        if "\u0E00" <= ch <= "\u0E7F":
            return "th"
        if "\u4E00" <= ch <= "\u9FFF":
            return "zh"
    # Default to zh since English support is removed/deprioritized or based on previous logic
    # (The previous main.py defaulted to 'zh' in detect_lang)
    return "zh"
