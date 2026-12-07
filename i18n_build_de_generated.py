#!/usr/bin/env python3
"""Build static/i18n/de/generated.json from English generated keys (page content DE)."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EN_GEN = ROOT / "static" / "i18n" / "en" / "generated.json"
OUT = ROOT / "static" / "i18n" / "de" / "generated.json"

PREFIXES = (
    "analytics.",
    "advertising_analytics.",
    "shop.",
    "stream.",
    "feed.",
    "trading_market.",
    "test_pilot.",
    "in_depth_score_board.",
    "TInteractions.",
    "PInteractions.",
    "SInteractions.",
    "uploaded_tracks.",
    "advertising.",
    "advertising_active.",
    "search.",
)

# Full-string overrides (English → Deutsch) for high-visibility copy.
OVERRIDES: dict[str, str] = {
    "📈 Analytics Charts": "📈 Analytics-Diagramme",
    "🎵 Track Overview": "🎵 Track-Übersicht",
    "📀 Upload Stats": "📀 Upload-Statistik",
    "Total uploaded tracks:": "Hochgeladene Tracks gesamt:",
    "FUEL Balance:": "FUEL-Bestand:",
    "GAS Balance:": "GAS-Bestand:",
    "🎧 Listening Stats": "🎧 Hör-Statistik",
    "Received Listenings:": "Erhaltene Wiedergaben:",
    "Given Listeneds:": "Gegebene Wiedergaben:",
    "Received Playtime:": "Erhaltene Spielzeit:",
    "Given Playtime:": "Gegebene Spielzeit:",
    "💝 TIA Interactions": "💝 TIA-Interaktionen",
    "🔄 More TIA Actions": "🔄 Weitere TIA-Aktionen",
    "🤝 PIA Interactions": "🤝 PIA-Interaktionen",
    "Received:": "Erhalten:",
    "Given:": "Gegeben:",
    "💎 Resource Values Overview": "💎 Ressourcen-Übersicht",
    "🏆 Total TIA Resources": "🏆 TIA-Ressourcen gesamt",
    "TInterAction Counts Overview": "TInterAction-Anzahl Übersicht",
    "Total Resource Flow": "Gesamter Ressourcenfluss",
    "Listening & Listened Resources": "Hör- & Gehör-Ressourcen",
    "PIA Resource Distribution (Given vs Received)": "PIA-Ressourcen (Gegeben vs. Erhalten)",
    "SIA Resource Distribution (Viewer vs Host)": "SIA-Ressourcen (Zuschauer vs. Host)",
    "AIA Resource Distribution (Creator vs Viewer)": "AIA-Ressourcen (Creator vs. Zuschauer)",
    "📊 PIA Resources Details": "📊 PIA-Ressourcen Details",
    "📡 SIA Resources Details": "📡 SIA-Ressourcen Details",
    "📺 AIA Resources Details": "📺 AIA-Ressourcen Details",
    "No live-session stream interactions recorded yet.": "Noch keine Live-Session-Stream-Interaktionen.",
    "No creator advertising campaigns with views yet.": "Noch keine Creator-Werbekampagnen mit Aufrufen.",
    "No ad views recorded as viewer yet.": "Noch keine Werbeaufrufe als Zuschauer.",
    "👀 Viewer Campaigns (AIA earned watching ads)": "👀 Zuschauer-Kampagnen (AIA durch Werbung)",
    "Advertising Analytics →": "Werbe-Analytics →",
    "SInteractions →": "S-Interaktionen →",
    "Money-Balance:": "Geld-Bestand:",
    "Price:": "Preis:",
    "Buy Now": "Jetzt kaufen",
    "Bonus TInteractions:": "Bonus T-Interaktionen:",
    "Bonus PInteractions:": "Bonus P-Interaktionen:",
    "MusicChain-Coins:": "MusicChain-Coins:",
    "💎🤑 McCC-Bundle 🤑💎": "💎🤑 McCC-Bundle 🤑💎",
    "💥⛽ FUEL-Bundle ⛽💥": "💥⛽ FUEL-Bundle ⛽💥",
    "⚡🛢️ GAS-Bundle 🛢️⚡": "⚡🛢️ GAS-Bundle 🛢️⚡",
    "🧪 MusicChain Test Pilot Program": "🧪 MusicChain Test-Pilot-Programm",
    "Benefits": "Vorteile",
    "Submit contribution": "Beitrag einreichen",
    "Test Missions": "Test-Missionen",
    "Quick survey": "Kurze Umfrage",
    "Feature Request Board": "Feature-Wunschliste",
    "Your recent contributions": "Deine letzten Beiträge",
    "Join mission": "Mission beitreten",
    "Submit survey": "Umfrage absenden",
    "Submit idea": "Idee einreichen",
    "Start typing to explore the MusicChain 🌍": "Tippe, um MusicChain zu erkunden 🌍",
    "Ad Analytics": "Werbe-Analytics",
    "Creator": "Creator",
    "Viewer": "Zuschauer",
    "AIA Exchange — Viewer": "AIA-Tausch — Zuschauer",
    "AIA Exchange — Creator": "AIA-Tausch — Creator",
    "No creator-side data in this range.": "Keine Creator-Daten in diesem Zeitraum.",
    "No viewer-side data in this range.": "Keine Zuschauer-Daten in diesem Zeitraum.",
    "Engagement Overview": "Engagement-Übersicht",
    "Resource Flow Overview": "Ressourcenfluss-Übersicht",
    "Interaction Type Frequency": "Interaktionstyp-Häufigkeit",
    "Resource Flow (McCC / Fuel / Gas)": "Ressourcenfluss (McCC / Fuel / Gas)",
    "Uploaded Tracks": "Hochgeladene Tracks",
    "Track Interactions": "Track-Interaktionen",
    "Profile Interactions": "Profil-Interaktionen",
    "Session Interactions": "Session-Interaktionen",
    "Advertising Analytics": "Werbe-Analytics",
    "✨ Community Engagements": "✨ Community-Engagements",
    "Rolling totals for the last 31 calendar days.": "Rollierende Summen der letzten 31 Kalendertage.",
    "🧪 MusicChain Test Pilot Program": "🧪 MusicChain Test-Pilot-Programm",
    "Report bugs, try missions early, vote on ideas — earn XP, badges, and small ITC/McCC rewards.": "Melde Bugs, teste Missionen früh, stimme über Ideen ab — verdiene XP, Abzeichen und kleine ITC/McCC-Belohnungen.",
    "Your recent contributions": "Deine letzten Beiträge",
    "Feature Request Board": "Feature-Wunschliste",
    "Submit idea": "Idee einreichen",
    "Submit survey": "Umfrage absenden",
    "Quick survey": "Kurze Umfrage",
    "🧪 Test Missions": "🧪 Test-Missionen",
    "Early access — features 3–14 days before release": "Früher Zugang — Features 3–14 Tage vor Release",
    "Small ITC/McCC after completed testing rounds": "Kleine ITC/McCC nach abgeschlossenen Testrunden",
    "Test Pilot badge & cosmetic themes": "Test-Pilot-Abzeichen & kosmetische Themes",
    "Reputation score & invite-only experiments": "Reputation & nur-auf-Einladung-Experimente",
}

WORD_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bTotal\b"), "Gesamt"),
    (re.compile(r"\bResources\b"), "Ressourcen"),
    (re.compile(r"\bResource\b"), "Ressource"),
    (re.compile(r"\bListening\b"), "Hören"),
    (re.compile(r"\bListened\b"), "Gehört"),
    (re.compile(r"\bListenings\b"), "Wiedergaben"),
    (re.compile(r"\bListeneds\b"), "Gehörte"),
    (re.compile(r"\bLikenings\b"), "Likes"),
    (re.compile(r"\bLikeds\b"), "Geliked"),
    (re.compile(r"\bBoostings\b"), "Boosts"),
    (re.compile(r"\bBoosteds\b"), "Geboostet"),
    (re.compile(r"\bDownloadings\b"), "Downloads"),
    (re.compile(r"\bDownloadeds\b"), "Heruntergeladen"),
    (re.compile(r"\bCommentings\b"), "Kommentare"),
    (re.compile(r"\bCommenteds\b"), "Kommentiert"),
    (re.compile(r"\bFollowings\b"), "Folge ich"),
    (re.compile(r"\bFolloweds\b"), "Gefolgt"),
    (re.compile(r"\bCampaign\b"), "Kampagne"),
    (re.compile(r"\bViews\b"), "Aufrufe"),
    (re.compile(r"\bSeconds\b"), "Sekunden"),
    (re.compile(r"\bOverall\b"), "Gesamt"),
    (re.compile(r"\bAction\b"), "Aktion"),
    (re.compile(r"\bInteraction\b"), "Interaktion"),
    (re.compile(r"\bSummary\b"), "Zusammenfassung"),
    (re.compile(r"\bToday\b"), "Heute"),
    (re.compile(r"\bPlaytime\b"), "Spielzeit"),
    (re.compile(r"\bLogins\b"), "Logins"),
    (re.compile(r"\bClaims\b"), "Claims"),
    (re.compile(r"\bTrades\b"), "Trades"),
    (re.compile(r"\bShop\b"), "Shop"),
    (re.compile(r"\bPurchases\b"), "Käufe"),
]


def translate_value(en: str) -> str:
    if en in OVERRIDES:
        return OVERRIDES[en]
    out = en
    for pat, repl in WORD_RULES:
        out = pat.sub(repl, out)
    return out


def main() -> int:
    en = json.loads(EN_GEN.read_text(encoding="utf-8"))
    de: dict[str, str] = {}
    for key, value in en.items():
        if not any(key.startswith(p) for p in PREFIXES):
            continue
        de[key] = translate_value(value)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(dict(sorted(de.items())), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(de)} DE keys → {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
