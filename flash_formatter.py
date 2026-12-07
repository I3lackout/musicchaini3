"""Format flash messages for display, adding interactive links for claims."""

from markupsafe import Markup


def format_flash_message(message, category="info"):
    if not message:
        return ""
    msg_str = str(message)
    # If it's an eligible claim flash message, ensure it links directly to /cash
    if (
        "Daily Claim available" in msg_str or "3-Day Generation available" in msg_str
    ) and "/cash" not in msg_str:
        msg_str = (
            f'<a href="/cash" style="color: inherit; text-decoration: underline; font-weight: bold;" '
            f'title="Go to Cash & Claim">{msg_str}</a>'
        )
    return Markup(msg_str)
