import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Build info
VERSION = "1.0.1"
BUILD_TIME = "2026-01-13"

# LINE API
LINE_CHANNEL_SECRET = os.getenv("LINE_CHANNEL_SECRET", "")
LINE_ACCESS_TOKEN = os.getenv("LINE_ACCESS_TOKEN", "")
REPLY_API = "https://api.line.me/v2/bot/message/reply"

# Onboarding
ONBOARDING_CONTINUE_TRIGGERS = {"继续", "continue", "next", "ต่อไป"}

# Disclaimer
DISCLAIMER = (
    "\n⚠️ Disclaimer: I am an AI assistant. My responses are for educational purposes "
    "only and do NOT constitute financial advice. Crypto investments carry high risks. "
    "Always DYOR (Do Your Own Research)."
)
