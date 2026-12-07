"""Canonical I³ Guide Panel copy — layered system understanding (living document hooks)."""

from __future__ import annotations

from typing import Any, Dict, List

GUIDE_LAYERS: List[Dict[str, Any]] = [
    {
        "id": "beginner",
        "title": "Beginner",
        "icon": "🌱",
        "sections": [
            {
                "title": "What is MusicChain?",
                "body": (
                    "MusicChain is a platform where listening to music creates value for creators "
                    "and contributors. The more people interact — listen, upload, improve the system — "
                    "the more the ecosystem grows."
                ),
            },
        ],
    },
    {
        "id": "system",
        "title": "System",
        "icon": "🧱",
        "sections": [
            {
                "title": "Tri-layer economy",
                "body": (
                    "🎧 <strong>Activists</strong> generate attention through listening and engagement.<br>"
                    "🎼 <strong>Creators</strong> generate content — tracks, live sessions, ads.<br>"
                    "🛠 <strong>Contributors</strong> improve the platform — code, design, community.<br><br>"
                    "All activity flows into a shared resource system: McCC, ITC, Fuel, and Gas."
                ),
            },
            {
                "title": "How the system works",
                "body": (
                    "🎧 Activists → attention<br>"
                    "🎼 Creators → content value<br>"
                    "🛠 Contributors → system optimization<br>"
                    "🏦 I³ank → balancing<br>"
                    "⛓ MusicChain Economy"
                ),
            },
        ],
    },
    {
        "id": "economy",
        "title": "Economy",
        "icon": "💎",
        "sections": [
            {
                "title": "A living economy",
                "body": (
                    "The MusicChain economy is not static. It continuously adjusts through reward flows, "
                    "burn mechanisms, resource generation rates, and interaction density. "
                    "Stability is maintained by I³ank."
                ),
                "live_key": "economy",
            },
        ],
    },
    {
        "id": "intelligence",
        "title": "I³ank",
        "icon": "🧠",
        "sections": [
            {
                "title": "System intelligence",
                "body": (
                    "I³ank observes system behaviour, learns patterns, and proposes balancing adjustments. "
                    "It does not own the economy — it stabilises it.<br><br>"
                    "<strong>I¹ Observe → I² Learn → I³ Balance</strong>"
                ),
                "live_key": "i3ank",
            },
        ],
    },
    {
        "id": "advanced",
        "title": "Advanced",
        "icon": "⛓",
        "sections": [
            {
                "title": "Blockchain logic",
                "body": (
                    "Each track exists as a data structure inside a dynamic chain. Playtime contributes to "
                    "McCC generation; engagement modifies resource distribution; system-wide effects influence "
                    "all participants. MusicChain behaves like a thermodynamic system: energy (attention) flows "
                    "through nodes (users and tracks)."
                ),
            },
        ],
    },
    {
        "id": "why",
        "title": "Why it exists",
        "icon": "🔍",
        "sections": [
            {
                "title": "Nothing is passive",
                "body": (
                    "Traditional platforms separate users, creators, and systems. MusicChain merges them into "
                    "one dynamic structure where every participant influences the ecosystem. "
                    "Nothing is passive. Everything has impact."
                ),
            },
        ],
    },
]


def user_role_layers(user) -> List[str]:
    """Short role callouts for the logged-in member."""
    if user is None or not getattr(user, "is_authenticated", False):
        return ["Sign in to see your layer in the loop."]
    layers: List[str] = []
    given = int(getattr(user, "user_total_given_listenings", 0) or 0)
    uploads = int(getattr(user, "total_uploads", 0) or 0)
    if given > 0:
        layers.append(f"🎧 Activist layer — {given:,} listenings given")
    if uploads > 0:
        layers.append(f"🎼 Creator layer — {uploads:,} uploads")
    if getattr(user, "is_admin", False) or getattr(user, "is_contributor", False):
        layers.append("🛠 Contributor layer — platform improvement")
    if not layers:
        layers.append("🎧 Activist layer — start listening to join the loop")
    return layers


def live_status_items(i3ank: Dict[str, Any]) -> List[Dict[str, str]]:
    """Right-rail status derived from I³ank payload."""
    items: List[Dict[str, str]] = []
    integrity = (i3ank.get("ledger") or {}).get("economy_integrity") or {}
    if integrity.get("balanced"):
        items.append({"level": "green", "text": "🟢 Economy stable"})
    elif integrity.get("alert"):
        items.append({"level": "amber", "text": "🟡 Ledger difference detected"})
    else:
        items.append({"level": "green", "text": "🟢 Economy scanning"})

    res = (i3ank.get("observe") or {}).get("resources") or {}
    fuel = res.get("fuel") or {}
    fuel_label = str(fuel.get("label") or "stable").lower()
    if "low" in fuel_label or "stress" in fuel_label or "negative" in fuel_label:
        items.append({"level": "amber", "text": "🟡 Fuel reserve under pressure"})
    else:
        items.append({"level": "green", "text": "🟢 Fuel reserve stable"})

    triad = i3ank.get("triad") or {}
    creators = int(triad.get("creators") or 0)
    activists = int(triad.get("activists") or 0)
    if creators > 0 and activists >= creators:
        items.append({"level": "green", "text": "🟢 Creator growth positive"})
    else:
        items.append({"level": "amber", "text": "🟡 Creator ratio tightening"})

    ehi = (i3ank.get("observe") or {}).get("ecosystem_health_index")
    if ehi is not None:
        items.append({"level": "green", "text": f"📊 Ecosystem health {ehi}%"})

    primary = (i3ank.get("balance") or {}).get("primary") or {}
    if primary.get("action"):
        items.append({"level": "cyan", "text": f"⚖️ I³ank: {primary.get('action')}"})

    for item in (i3ank.get("radio") or [])[:3]:
        items.append({"level": "cyan", "text": f"📻 {item.get('headline', 'Signal')}"})

    return items


def dynamic_insert(live_key: str, i3ank: Dict[str, Any]) -> str:
    if live_key == "economy":
        treasury = (i3ank.get("ledger") or {}).get("treasury") or {}
        if treasury:
            return (
                f"<p class='guide-live-insert'>Live treasury — McCC {treasury.get('mccc', 0):,.2f}, "
                f"Fuel {treasury.get('fuel', 0):,.2f}, Gas {treasury.get('gas', 0):,.2f}.</p>"
            )
    if live_key == "i3ank":
        primary = (i3ank.get("balance") or {}).get("primary") or {}
        if primary.get("action"):
            return (
                f"<p class='guide-live-insert'>Current I³ recommendation: "
                f"<strong>{primary.get('action')}</strong> "
                f"(confidence {int((primary.get('confidence') or 0) * 100)}%).</p>"
            )
    return ""
