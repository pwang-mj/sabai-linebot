import logging
from app.state import get_user_state
from app.services.content import render
from app.config import ONBOARDING_CONTINUE_TRIGGERS, DISCLAIMER

ONBOARDING_STEPS = {
    # Removed hardcoded steps in favor of render() usage, keeps consistency with previous refactor.
}

def handle_onboarding(user_id: str, text: str, intent: str, request_id: str = None) -> tuple:
    """Handle onboarding flow. Returns (reply_text, should_continue_onboarding)."""
    state = get_user_state(user_id)
    t_raw = (text or "").strip()
    lang = state.get("lang", "zh")

    # If user explicitly requests menu, let caller handle menu (but mark onboarding complete)
    if intent == "menu":
        state["onboarding_step"] = 0
        state["onboarding_completed"] = True
        if request_id:
            logging.info(f"[{request_id}] user_id={user_id} onboarding_abort_to_menu")
        return None, False

    # Start onboarding
    current_step = state["onboarding_step"]
    if current_step == 0 and state.get("first_seen"):
        state["first_seen"] = False
        state["onboarding_step"] = 1
        if request_id:
            logging.info(f"[{request_id}] user_id={user_id} onboarding_start step=1")
        
        msg = render("onboarding_1", lang) or "Welcome! Type 'next' to continue."
        return msg, True

    # Continue triggers
    if t_raw.lower() in ONBOARDING_CONTINUE_TRIGGERS and current_step in {1, 2}:
        next_step = current_step + 1
        if request_id:
            logging.info(f"[{request_id}] user_id={user_id} onboarding_step step={next_step}")
            
        if next_step == 3:
            state["onboarding_step"] = 0
            state["onboarding_completed"] = True
            if request_id:
                logging.info(f"[{request_id}] user_id={user_id} onboarding_complete step=3")
            
            msg = render("onboarding_3", lang) or "Onboarding complete!"
            return msg, False
        else:
            state["onboarding_step"] = next_step
            msg = render(f"onboarding_{next_step}", lang) or f"Step {next_step}"
            return msg, True

    # Abort if input is not a continue trigger
    if current_step in {1, 2}:
        state["onboarding_step"] = 0
        state["onboarding_completed"] = True
        return None, False

    return None, False
