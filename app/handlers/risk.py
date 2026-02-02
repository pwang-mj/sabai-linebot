def detect_scam_keywords(text: str) -> bool:
    """Check for high-risk scam keywords."""
    t = text.lower()
    scam_keywords = {
        "私钥", "private key", "助记词", "seed phrase", "mnemonics",
        "授权", "approve", "claim", "airdrop", "空投"
    }
    return any(k in t for k in scam_keywords)

def detect_derivative_keywords(text: str) -> bool:
    """Check for derivative/leverage trading keywords."""
    t = text.lower()
    deriv_keywords = {
        "合约", "contract", "future", "long", "short", "做多", "做空",
        "杠杆", "leverage", "margin", "liquidation", "爆仓"
    }
    return any(k in t for k in deriv_keywords)
