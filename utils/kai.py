import json
from flask import flash

def kai_flash(text, title="KAI", level="info", cta=None, sound=None, ttl=6):
    """
    Flash a KAI-styled message
    
    Args:
        text: Main message content
        title: Message title (default: "KAI")
        level: Message level - info, success, warning, error
        cta: Call to action dict - {"label": "text", "url": "url"}
        sound: Sound effect - "brbbb" or None
        ttl: Time to live in seconds (default: 6)
    """
    payload = {
        "title": title,
        "text": text,
        "level": level,
        "cta": cta,
        "sound": sound,
        "ttl": ttl
    }
    # Flash category = "kai" to render with the KAI component
    flash(json.dumps(payload), "kai")
