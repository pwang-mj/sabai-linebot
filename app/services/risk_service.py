from app.services.risk_radar import analyze_risk_light, RiskAssessment
from app.services.content import load_content_file, render
import time

def format_risk_report(assessment: RiskAssessment, lang: str = "en") -> str:
    """
    Format the RiskAssessment object into a readable string for the user.
    Uses localized strings from content/{lang}.json.
    """
    # Load UI strings directly or use render if keys are unique, 
    # but risk_radar_ui is a nested dict which render might not support deep access easily 
    # unless we flattened it or render supports "risk_radar_ui.title".
    # simpler to load the dict.
    content = load_content_file(lang)
    ui = content.get("risk_radar_ui", {})
    reasons_map = content.get("risk_reasons", {})

    # 1. Header
    out = [ui.get("title", f"——— 📡 Risk Radar ({assessment.symbol}) ———")]
    
    # 2. Traffic Light
    light_emoji = {
        "RED": "🔴", 
        "YELLOW": "🟡", 
        "GREEN": "🟢", 
        "GRAY": "⚪"
    }.get(assessment.light.value, "⚪")
    
    out.append(f"{ui.get('signal', 'Signal')}: {light_emoji} {assessment.light.value}")
    
    # 3. Reasons
    # Map raw reasons to localized text
    if assessment.reasons:
        localized_reasons = []
        for r in assessment.reasons:
            localized_reasons.append(reasons_map.get(r, r))
        out.append(f"{ui.get('reason', 'Reason')}: {', '.join(localized_reasons)}")
    
    # 4. Recent Events
    if assessment.events:
        out.append(f"\n{ui.get('events', 'Recent Events')}:")
        for event in assessment.events:
            # Date formatting
            date_str = time.strftime("%Y-%m-%d", time.localtime(event.published_at))
            # Format: - [Source] Title (Date)
            # Source boost check? 
            icon = "🗞️"
            if event.event_type.name == "SECURITY": icon = "🚨"
            elif event.event_type.name == "REGULATORY": icon = "⚖️"
            
            out.append(f"{icon} [{event.source_name}] {event.title} ({date_str})")
        
        out.append(f"\n{ui.get('source', '')}")
    else:
        # If green/gray and no events, show safe message
        if assessment.light.value == "GREEN":
            out.append(f"\n{reasons_map.get('RISK_GENERIC_GREEN', '✅ No major risks detected')}")
        elif assessment.light.value == "GRAY":
            out.append(f"\n{reasons_map.get('RISK_GENERIC_GRAY', '⚪ data insufficient')}")

    return "\n".join(out)

__all__ = ["analyze_risk_light", "format_risk_report"]
