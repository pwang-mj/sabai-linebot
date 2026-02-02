from typing import Dict, Any

# In-Memory State Management
# Structure: {user_id: {"first_seen": bool, "onboarding_step": int, "last_intent": str, "lang": str, ...}}
USER_STATE: Dict[str, Dict[str, Any]] = {}

def get_user_state(user_id: str) -> Dict[str, Any]:
    """Get or create user state."""
    if user_id not in USER_STATE:
        USER_STATE[user_id] = {
            "first_seen": True,
            "onboarding_step": 0,
            "onboarding_completed": False,
            "last_intent": None,
            "lang": "zh",
            "last_menu": False,
        }
    return USER_STATE[user_id]
