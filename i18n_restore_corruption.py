#!/usr/bin/env python3
"""Restore template text corrupted by auto-i18n strip/patch scripts."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "templates"
GEN = ROOT / "static" / "i18n" / "en" / "generated.json"

CHART_HEADINGS = {
    "cashBalanceChart": "💰 Resource Balances Overview",
    "cashClaimChart": "⚙️ Daily vs 3-Day Rewards",
    "cashConversionChart": "🔄 Conversion Ratios",
    "tradeVolumeChart": "💰 Resource Volume (Gave vs Received)",
    "tradeCountChart": "🔄 Trades by Resource Type",
    "tradeEfficiencyChart": "⚖️ Trade Efficiency vs McCC Parity",
    "tradeEquivChart": "📊 McCC-Equivalent Flow (McCC / FUEL / GAS)",
    "tradeUserChart": "🧱 User Participation (Recent)",
}

SECTION_H2 = {
    "cash.html": "📊 Cash Analytics Dashboard",
    "trading_market.html": "📈 Trading Analytics Dashboard",
}

ROOT_TEMPLATE_ALIASES: dict[str, str] = {
    "live_session_view_original.html": "live_session_view.html",
    "live_session_create_new.html": "live_session_create.html",
}

ROOT_PAIRS: list[tuple[Path, Path]] = [
    (TEMPLATES / name, ROOT / name)
    for name in [
        "cash.html",
        "dashboard.html",
        "trading_market.html",
        "I3lockchain_view.html",
        "in_depth_score_board.html",
        "advertising_create.html",
        "advertising.html",
        "artists.html",
        "analytics/analytics_dashboard.html",
    ]
    if (ROOT / name).is_file()
]

CORRUPT_LITERALS = frozenset({
    "H2Resources",
    "Heading C Itc",
    "Musicchain Updated",
    "Musicchain Notes",
    "Aia Value Text Success",
    "Aia Value Text Warning",
    "Hint",
    "Submit",
    "Btn Create Data Action Create Playlist",
    "Btn Btn Primary Type Submit",
})

CORRUPT_INNER = re.compile(
    r"^(Id |P C |Font Size |Card Title|Btnbtn Success|Mb \d|Text Center |Tier Title|Id Newsletter|H2Resources|Heading C Itc|Musicchain |Aia Value |Hint$|Btn Create |Btn Btn )",
    re.I,
)

FONT_LABEL_BLOB = "Font Size 19 Px Mono P C Green"
CARD_TITLE_BLOB = "Card Title Font Size 23 Px Mono P C Orange"
CARD_TITLE_ORANGE = "Card Title P C Orange Font Size 23 Px Mono"

SEQUENTIAL_TAG_PAIRS = [
    (
        re.compile(r"(<h2(?:\s[^>]*)?>)([^<]*)(</h2>)", re.I),
        re.compile(r"<h2(?:\s[^>]*)?>([^<]*)</h2>", re.I),
    ),
    (
        re.compile(r"(<h3(?:\s[^>]*)?>)([^<]*)(</h3>)", re.I),
        re.compile(r"<h3(?:\s[^>]*)?>([^<]*)</h3>", re.I),
    ),
]

SUBMIT_LABELS_BY_REL: dict[str, list[str]] = {
    "2fa_setup.html": ["Activate 2FA"],
    "2fa_verify.html": ["Login"],
    "I3lockchain_view.html": ["Go"],
    "Video.html": ["Search", "Cancel"],
    "ad_settings.html": ["💾 Save Settings"],
    "advertising_create.html": ["🚀 Create Campaign", "🔄 Convert & Host"],
    "auth/google_choose_username.html": ["Continue"],
    "blockchain_overview.html": ["⛏️ Mine Pentablock Now"],
    "blog.html": ["Subscribe"],
    "economic_history/inclusion_proof_explorer.html": ["🔍 Lookup Proof"],
    "feature_request.html": ["Submit Feature Request"],
    "forgot_password.html": ["Send Reset Link"],
    "gift/send_gift.html": ["🎁 Send Gift"],
    "i3/i3_users_directory.html": ["Filter"],
    "iX3.html": ["Deploy", "Submit Hashes", "Delegate", "Route via Tunnel", "Distribute", "Request Exchange"],
    "index_new.html": ["🔍 Search"],
    "itc_exchange.html": ["Convert Resources to ITC", "Request OTC Quote"],
    "ix3_contracts.html": ["Deploy", "Submit Hashes", "Delegate", "Distribute"],
    "ix3_musicchain_trade.html": ["Create offer", "Accept", "Cancel"],
    "ix3_overview.html": ["Route via Tunnel", "Request Exchange", "Execute Swap"],
    "ki_district_theater.html": ["🎭 Generate Show"],
    "listenigs.html": ["Search 🔍"],
    "live_session_create.html": ["🎥 Create Live Session"],
    "live_session_create_new.html": ["🎥 Create Live Session", "🎥 Create Live Session"],
    "live_session_settings.html": ["💾 Save Settings"],
    "on_chain/onchain_governance.html": ["Submit Idea"],
    "onchain_governance.html": ["Submit Idea"],
    "promotion.html": ["Save my launchpad profile"],
    "resend_verification.html": ["Resend Verification Email"],
    "reset_password.html": ["Change Password"],
    "stalk_hub.html": ["Start stalking", "Stop stalking"],
    "test_pilot/index.html": ["Submit contribution", "Submit survey", "Submit idea"],
    "theater.html": ["🎭 Generate Show"],
    "trading_market.html": ["Create Offer", "Cancel", "Accept"],
    "upload.html": ["Upload"],
    "upload_track.html": ["🚀 Upload Track", "🔄 Convert & Host"],
}

SUBMIT_FORM_FALLBACKS: list[tuple[str, str]] = [
    (r"url_for\(['\"]logout", "Log Out"),
    (r"url_for\(['\"]forgot_password", "Send Reset Link"),
    (r"url_for\(['\"]reset_password", "Reset Password"),
    (r"url_for\(['\"]resend_verification", "Resend Verification Email"),
    (r"url_for\(['\"]report_bug", "Submit Bug Report"),
    (r"url_for\(['\"]feature_request", "Submit Feature Request"),
    (r"url_for\(['\"]reactivate", "Reactivate account"),
    (r"url_for\(['\"]upload['\"]", "Upload"),
    (r"url_for\(['\"]promotion", "Submit Promotion"),
    (r"url_for\(['\"]theater", "Enter Theater"),
    (r"url_for\(['\"]stalk_hub", "Submit"),
    (r"url_for\(['\"]2fa", "Verify"),
    (r"url_for\(['\"]google_choose_username", "Continue"),
    (r"url_for\(['\"]inclusion_proof", "Lookup Proof"),
    (r"url_for\(['\"]blockchain_overview", "Refresh"),
    (r"url_for\(['\"]blog", "Post Comment"),
    (r"url_for\(['\"]edit_track", "Save Track"),
    (r"url_for\(['\"]live_session_create", "Create Session"),
    (r"url_for\(['\"]live_session_settings", "Save Settings"),
    (r"url_for\(['\"]i3_users_directory", "Search"),
    (r"url_for\(['\"]itc_exchange", "💱 Exchange"),
    (r"url_for\(['\"]onchain_governance", "Submit Proposal"),
    (r"url_for\(['\"]twofa_activate", "Activate 2FA"),
    (r"url_for\(['\"]twofa_verify", "Login"),
    (r"url_for\(['\"]create_advertising_campaign", "🚀 Create Campaign"),
    (r"url_for\(['\"]I3lockchain_view", "Go"),
    (r"Enter your email", "Send Reset Link"),
    (r'name="code"', "Activate 2FA"),
    (r'\bid="giftForm"', "🎁 Send Gift"),
    (r'\bid="mediaImportForm"', "🔄 Convert & Host"),
    (r'\bclass="theater-controls"', "🎭 Generate Show"),
    (r'name="transfer_freebies"', "🎁 Transfer My Freebies 🎁"),
    (r'\bid="createPlaylistForm"', "Create Playlist"),
    (r'\bid="editPlaylistForm"', "Save Changes"),
    (r'\bid="exchange-form"', "💱 Exchange"),
    (r'\bid="crypto-topup-form"', "Generate Payment QR"),
    (r'\bid="cash-claim-form"', "Claim 1/3-Day(s)"),
    (r'\bid="tp-join-form"', "Join Mission"),
    (r'\bid="tp-feedback-form"', "Send Feedback"),
    (r'\bid="tp-vote-form"', "Vote"),
    (r'\bclass="tp-btn"', "Submit"),
    (r'\bclass="btn-promotion-submit"', "Submit Promotion"),
    (r'\bclass="btnbtn-success"', "Submit"),
]

# Shared overlay / tracker controls (same ids across track, tracks, library, user, …).
BUTTON_ID_FALLBACKS: dict[str, str] = {
    "mc-viz-close": "X",
    "mc-viz-mode": "Mode: Bars",
    "resource-tracker-close": "×",
    "playtime-resources-btn": "⏱️ Calculate Playtime Resources",
    "ix_id_toggle": "IX-ID: OFF",
    "closeAutomationPanel": "×",
    "closeEmojiPicker": "×",
    "closeGiftModal": "×",
    "kai-outer-send": "Send",
    "kai-member-send": "Send",
    "toggleMute": "🔇 Mute",
    "toggleVideo": "📹 Video",
    "toggleCamera": "📷 Camera",
    "toggleMicrophone": "🎤 Microphone",
    "switchToWebcam": "📷 Webcam",
}

SUBMIT_ID_FALLBACKS: dict[str, str] = {
    "submitButtonComment": "💬 Comment",
    "prooflookupbtn": "🔍 Lookup Proof",
}

SUBMIT_SKIP_GENERIC = re.compile(
    r'<button\b[^>]*type=["\']submit["\'][^>]*>\s*Submit\s*</button>',
    re.I,
)

BTN_BY_URL = [
    (r"url_for\('itc_exchange'\)", "🚀 Upgrade Now 🚀"),
    (r"url_for\('purchases'\)", "📘 Purchases 📘"),
    (r"url_for\('recommendation'\)", "💥 Use Free Interactions 💥"),
    (r"url_for\('start'", "📈 Analytics 📈"),
]

SEND_GIFT_LABELS = [
    ("recipient_username", "👤 Recipient Username"),
    ("amount", "Amount"),
    ("currency", "Currency Type"),
    ("track_id", "Track ID"),
    ("track_title", "Track Title"),
    ("download_credit", "McCC Credit Amount"),
    ("membership_tier", "Membership Tier"),
    ("hours", "Hours of Playtime"),
    ("playtime_type", "Playtime Type"),
    ("feature_type", "Feature Type"),
]

SEND_GIFT_HEADINGS = [
    (r'<h2 class="text-center mb-4">Text Center Mb 4</h2>', "🎁 Send a Gift"),
    (
        r'<h4 class="mb-3 font-size-23-px-mono p-c-orange">Mb 3 Font Size 23 Px Mono P C Orange</h4>',
        "🎁 Choose Gift Type",
    ),
    (
        r'(<div class="gift-options" id="resources-options">.*?<h5 class="font-size-23-px-mono p-c-orange">)Font Size 23 Px Mono P C Orange(</h5>)',
        r"\1💰 Resource Gift Details\2",
    ),
    (
        r'(<div class="gift-options" id="track_download-options">.*?<h5 class="font-size-23-px-mono p-c-orange">)Font Size 23 Px Mono P C Orange(</h5>)',
        r"\1🎵 Track Download Gift\2",
    ),
    (
        r'(<div class="gift-options" id="playtime-options">.*?<h5 class="font-size-23-px-mono p-c-orange">)Font Size 23 Px Mono P C Orange(</h5>)',
        r"\1⏰ Playtime Gift\2",
    ),
    (
        r'(<div class="gift-options" id="feature_spotlight-options">.*?<h5 class="font-size-23-px-mono p-c-orange">)Font Size 23 Px Mono P C Orange(</h5>)',
        r"\1🌟 Feature Spotlight Gift\2",
    ),
]

MISC_EXACT = [
    (
        '<p class="p-c-green cash-claim-success" role="status">P C Green Cash Claim Success Role Status</p>',
        '<p class="p-c-green cash-claim-success" role="status">🎉 Claim successful — your balances and cooldowns have been updated.</p>',
    ),
    (">P C White</p>", ">⏳ Claim not available yet ⏳</p>"),
    (">P C Yellow</h2>", ">❗❗ UseFull ❗❗</h2>"),
    (">P C Red</h3>", ">🛒 Shop</h3>"),
    (">P C Yellow</p>", ">Your account or content was removed.</p>"),
    (">P C Green</p>", ">Success.</p>"),
    (
        '<button id="upgrade-btn" disabled>Id Upgrade Btn Disabled</button>',
        '<button id="upgrade-btn" disabled>💸 Upgrade Balance</button>',
    ),
    (
        '<button id="copy-wallet-btn" class="btnbtn-success no-display">Id Copy Wallet Btn Class Btnbtn Success No Display</button>',
        '<button id="copy-wallet-btn" class="btnbtn-success no-display">📋 Copy Wallet Address</button>',
    ),
    (
        '<p class="p-c-white">Convert Rates of McCC into 1 ITC to unlock rare rewards and upgrades!</p>',
        None,
    ),
]


def load_catalog() -> dict[str, str]:
    if not GEN.is_file():
        return {}
    return json.loads(GEN.read_text(encoding="utf-8"))


def fix_chart_headings(text: str) -> tuple[str, int]:
    changes = 0
    for canvas_id, title in CHART_HEADINGS.items():
        for pat_s in [
            rf'(<h3 class="p-c-orange">)P C Orange(</h3>[\s\S]*?<canvas id="{re.escape(canvas_id)}")',
            rf'(<h3>)P C Orange(</h3>[\s\S]*?<canvas id="{re.escape(canvas_id)}")',
        ]:
            text, n = re.subn(pat_s, rf"\1{title}\2", text, flags=re.S)
            changes += n
    return text, changes


def fix_section_h2(text: str, filename: str) -> tuple[str, int]:
    title = SECTION_H2.get(filename)
    if not title:
        return text, 0
    changes = 0
    for old in [
        '<h2 class="p-c-orange">P C Orange</h2>',
        "<h2>P C Orange</h2>",
    ]:
        if old in text:
            text = text.replace(old, f"<h2>{title}</h2>", 1)
            changes += 1
    return text, changes


def fix_btnbtn_success(text: str) -> tuple[str, int]:
    changes = 0
    for url_pat, label in BTN_BY_URL:
        pat = re.compile(
            rf'(<a href="\{{\{{\s*{url_pat}[^}}]*\}}\}}">\s*<button class="btnbtn-success">)Btnbtn Success(</button>)',
            re.S,
        )
        text, n = pat.subn(rf"\1{label}\2", text)
        changes += n
    pat = re.compile(
        r'(<form id="exchange-form"[\s\S]*?<button type="submit"\s*(?:class="[^"]*")?\s*>)Submit(</button>)'
    )
    text, n2 = pat.subn(r"\1💱 Exchange\2", text)
    changes += n2

    pat = re.compile(
        r'(<form id="crypto-topup-form"[\s\S]*?<button type="submit"[^>]*>)Submit(</button>)'
    )
    text, n3 = pat.subn(r"\1Generate Payment QR\2", text)
    changes += n3

    pat = re.compile(
        r'(<form id="cash-claim-form"[\s\S]*?<button type="submit"[^>]*>)Submit(</button>)'
    )
    text, n4 = pat.subn(r"\1Claim 1/3-Day(s)\2", text)
    changes += n4

    pat = re.compile(
        r'(<form method="POST">\s*<input type="hidden" name="csrf_token"[^>]*>\s*<button type="submit" name="transfer_freebies"[^>]*>)Submit(</button>)'
    )
    text, n5 = pat.subn(
        r'\1🎁 Transfer My Freebies 🎁\2', text
    )
    if n5 == 0:
        pat2 = re.compile(
            r'({% if user\.free_pinteractions[\s\S]*?<button type="submit"[^>]*>)Submit(</button>)'
        )
        text, n5 = pat2.subn(r"\1🎁 Transfer My Freebies 🎁\2", text)
    changes += n5
    return text, changes


def fix_white_paragraphs(text: str, catalog: dict[str, str]) -> tuple[str, int]:
    changes = 0
    replacements = [
        (
            r'(<div id="mccc-stats"[^>]*>[\s\S]*?<p class="p-c-white">)P C White(</p>)',
            catalog.get(
                "cash.see_how_your_active_cash_visits_are_passive_earning_mccc",
                "See how your active Cash-Visits are passive earning McCC related to your Membership.",
            ),
        ),
        (
            r'(<div id="itc-upgrade"[^>]*>[\s\S]*?<h3>🎉 4\. Convert McCC to ITC 🎉</h3>\s*<p class="p-c-white">)P C White(</p>)',
            catalog.get(
                "cash.convert_rates_of_mccc_into_1_itc_to_unlock_rare_rewards",
                "Convert Rates of McCC into 1 ITC to unlock rare rewards and upgrades!",
            ),
        ),
        (
            r'(<h3>ℹ️📝 5\. Purchase-History 📝ℹ️</h3>\s*<p class="p-c-white">)P C White(</p>)',
            catalog.get(
                "cash.take_a_look_at_your_top_ups_purchases",
                "Take a Look at your Top-Ups & Purchases",
            ),
        ),
    ]
    for pat_s, repl in replacements:
        text, n = re.subn(pat_s, rf"\1{repl}\2", text, count=1)
        changes += n
    return text, changes


def fix_send_gift(text: str) -> tuple[str, int]:
    changes = 0
    for pat_s, repl in SEND_GIFT_HEADINGS:
        if pat_s.startswith("("):
            text, n = re.subn(pat_s, repl, text, count=1, flags=re.S)
        else:
            n = 1 if pat_s in text else 0
            if n:
                text = text.replace(pat_s, repl)
        changes += n

    bare_headings = [
        ("Text Center Mb 4", "🎁 Send a Gift"),
        ("Mb 3 Font Size 23 Px Mono P C Orange", "🎁 Choose Gift Type"),
    ]
    for old, new in bare_headings:
        text, n = replace_sequential_inner(text, old, [new])
        changes += n

    h5_titles = [
        "💰 Resource Gift Details",
        "🎵 Track Download Gift",
        "⏰ Playtime Gift",
        "🌟 Feature Spotlight Gift",
    ]
    text, n = replace_sequential_inner(text, "Font Size 23 Px Mono P C Orange", h5_titles)
    changes += n

    text, n = fix_bare_labels_by_name(text, SEND_GIFT_LABELS)
    changes += n

    for field_id, label in SEND_GIFT_LABELS:
        pat = re.compile(
            rf'(<label class="font-size-19-px-mono p-c-green">){re.escape(FONT_LABEL_BLOB)}(</label>\s*<(?:input|select)[^>]*\bid="{field_id}")',
            re.S,
        )
        text, n = pat.subn(rf"\1{label}\2", text, count=1)
        changes += n

    text, n = re.subn(
        r'(<div class="text-center mt-4">\s*<button(?:\s[^>]*)?>)Submit(</button>)',
        r"\1🎁 Send Gift\2",
        text,
        count=1,
        flags=re.I,
    )
    changes += n
    return text, changes


def fix_duplicate_class(text: str) -> tuple[str, int]:
    text, n = re.subn(
        r'class="tier-title"\s+class="([^"]+)"',
        r'class="tier-title \1"',
        text,
    )
    return text, n


def sync_tier_titles_from_root(text: str, rel: Path) -> tuple[str, int]:
    root_copy = ROOT / rel.name
    if rel.name != "dashboard.html" or not root_copy.is_file():
        return text, 0
    root_text = root_copy.read_text(encoding="utf-8", errors="replace")
    root_titles = re.findall(
        r'<h2 class="tier-title[^"]*"[^>]*>([^<]+)</h2>', root_text
    )
    corrupt = re.findall(r'<h2 class="tier-title[^"]*"[^>]*>([^<]+)</h2>', text)
    changes = 0
    for old, new in zip(corrupt, root_titles):
        if old == new or "Tier Title" not in old:
            continue
        text = text.replace(f">{old}<", f">{new}<", 1)
        changes += 1
    return text, changes


def fix_dashboard_misc(text: str, catalog: dict[str, str]) -> tuple[str, int]:
    changes = 0
    pairs = [
        (">P C Red</h2>", f">{catalog.get('dashboard.tier_upgrade_requirements', '📈🔓 Tier Upgrade Requirements 🔓📈')}</h2>"),
        (">P C Yellow</h3>", ">📊 User Activity</h3>"),
        (">P C Green</h3>", ">✅ Completed</h3>"),
    ]
    for old, new in pairs:
        if old in text:
            text = text.replace(old, new, 1)
            changes += 1
    return text, changes


def inner_is_corrupt_literal(inner: str) -> bool:
    s = inner.strip()
    if not s:
        return False
    if s in CORRUPT_LITERALS:
        return True
    return bool(CORRUPT_INNER.match(s))


def sync_sequential_tag_inners_from_root(text: str, root_text: str) -> tuple[str, int]:
    changes = 0
    for tpl_pat, root_pat in SEQUENTIAL_TAG_PAIRS:
        root_inners = [m.group(1).strip() for m in root_pat.finditer(root_text)]
        if not root_inners:
            continue
        idx = 0

        def repl(m: re.Match, root_inners=root_inners) -> str:
            nonlocal idx, changes
            inner = m.group(2).strip()
            aligned = idx < len(root_inners)
            if aligned:
                good = root_inners[idx]
                idx += 1
            else:
                good = ""
            if inner_is_corrupt_literal(inner) and good and not inner_is_corrupt_literal(good):
                changes += 1
                return m.group(1) + good + m.group(3)
            return m.group(0)

        text = tpl_pat.sub(repl, text)
    return text, changes


def normalize_button_inner(raw: str) -> str:
    return re.sub(r"\s+", " ", raw).strip()


def extract_form_button_labels(form_html: str) -> list[str]:
    labels: list[str] = []
    for m in re.finditer(r"<button\b[^>]*>(.*?)</button>", form_html, re.S | re.I):
        inner = normalize_button_inner(m.group(1))
        if inner and not inner_is_corrupt_literal(inner):
            labels.append(inner)
    return labels


def sync_forms_submit_from_root(text: str, root_text: str) -> tuple[str, int]:
    if not root_text:
        return text, 0
    root_forms = re.findall(r"<form\b[^>]*>.*?</form>", root_text, re.S | re.I)
    if not root_forms:
        return text, 0
    changes = 0
    form_idx = 0
    form_pat = re.compile(r"(<form\b[^>]*>)(.*?)(</form>)", re.S | re.I)

    def fix_form(m: re.Match) -> str:
        nonlocal form_idx, changes
        if form_idx >= len(root_forms):
            return m.group(0)
        root_labels = extract_form_button_labels(root_forms[form_idx])
        form_idx += 1
        if not root_labels:
            return m.group(0)
        body = m.group(2)
        btn_idx = 0

        def fix_btn(bm: re.Match) -> str:
            nonlocal btn_idx, changes
            inner = normalize_button_inner(bm.group(2))
            if not inner_is_corrupt_literal(inner):
                return bm.group(0)
            if btn_idx < len(root_labels):
                label = root_labels[btn_idx]
                btn_idx += 1
                changes += 1
                return bm.group(1) + label + bm.group(3)
            return bm.group(0)

        new_body = re.sub(
            r"(<button\b[^>]*>)(.*?)(</button>)",
            fix_btn,
            body,
            flags=re.S | re.I,
        )
        return m.group(1) + new_body + m.group(3)

    text = form_pat.sub(fix_form, text)
    return text, changes


def fix_submit_buttons_for_file(text: str, rel: Path, root_text: str) -> tuple[str, int]:
    changes = 0
    text, n = sync_forms_submit_from_root(text, root_text)
    changes += n
    text, n = fix_generic_submit_buttons(text)
    changes += n

    rel_key = rel.as_posix()
    fallback = SUBMIT_LABELS_BY_REL.get(rel_key) or SUBMIT_LABELS_BY_REL.get(rel.name, [])
    if not fallback:
        return text, changes

    idx = 0
    pat = re.compile(r"(<button(?:\s[^>]*)?>)\s*Submit\s*(</button>)", re.I)

    def repl(m: re.Match) -> str:
        nonlocal idx, changes
        if idx < len(fallback):
            label = fallback[idx]
            idx += 1
            changes += 1
            return m.group(1) + label + m.group(2)
        return m.group(0)

    text = pat.sub(repl, text)
    return text, changes


def replace_sequential_inner(text: str, corrupt: str, replacements: list[str]) -> tuple[str, int]:
    changes = 0
    for repl in replacements:
        pat = re.compile(rf">(\s*{re.escape(corrupt)}\s*)<")
        if not pat.search(text):
            break
        text = pat.sub(f">{repl}<", text, count=1)
        changes += 1
    return text, changes


def fix_bare_labels_by_name(
    text: str,
    field_labels: list[tuple[str, str]],
) -> tuple[str, int]:
    changes = 0
    for field, label in field_labels:
        pat = re.compile(
            rf"(<label(?:\s[^>]*)?>){re.escape(FONT_LABEL_BLOB)}(</label>\s*<(?:input|select|textarea)[^>]*\bname=\"{re.escape(field)}\")",
            re.S | re.I,
        )
        text, n = pat.subn(rf"\1{label}\2", text, count=1)
        changes += n
    return text, changes


def fix_generic_submit_buttons(text: str) -> tuple[str, int]:
    changes = 0
    for pattern, label in SUBMIT_FORM_FALLBACKS:
        pat = re.compile(
            r"(<form\b[^>]*>.*?)(<button\b([^>]*)>)\s*Submit\s*(</button>)",
            re.S | re.I,
        )

        def repl(m: re.Match, pattern=pattern, label=label) -> str:
            if re.search(pattern, m.group(1), re.I):
                return m.group(1) + m.group(2) + label + m.group(4)
            return m.group(0)

        text, n = pat.subn(repl, text)
        changes += n

    bare_pat = re.compile(
        r"(<form\b[^>]*>.*?)(<button>)\s*Submit\s*(</button>)",
        re.S | re.I,
    )
    for pattern, label in SUBMIT_FORM_FALLBACKS:
        def repl_bare(m: re.Match, pattern=pattern, label=label) -> str:
            if re.search(pattern, m.group(1), re.I):
                return m.group(1) + m.group(2) + label + m.group(3)
            return m.group(0)

        text, n = bare_pat.subn(repl_bare, text)
        changes += n
    return text, changes


def fix_musicchainithree(text: str, catalog: dict[str, str]) -> tuple[str, int]:
    if "H2Resources" not in text and "Musicchain Updated" not in text and "Musicchain Notes" not in text:
        return text, 0
    changes = 0
    titles = [
        catalog.get("musicchainiThree.musicchain_balance", "⛓️ MusicChain-Balance 💰"),
        catalog.get("musicchainiThree.total_in_system", "🌍 Total in System"),
        catalog.get(
            "musicchainiThree.seed_a_node_amp_community_isystem3",
            "🌱 Seed-a-Node & Community (Isystem3)",
        ),
        catalog.get(
            "musicchainiThree.subblock_chain_seed_a_node_amp_test_pilot",
            "🟧 Subblock chain (Seed-a-Node & Test Pilot)",
        ),
        catalog.get("musicchainiThree.musicchain_balance_records", "📈 MusicChain Balance Records"),
        catalog.get("musicchainiThree.passive_chunk_totals", "🎯 Passive Chunk Totals"),
    ]
    text, n = replace_sequential_inner(text, "H2Resources", titles)
    changes += n
    pairs = [
        ("Musicchain Notes", "Note: {{ musicchain_notes }}"),
        (
            "Musicchain Updated",
            "Last sync: {{ musicchain_last_update.strftime('%Y-%m-%d %H:%M UTC') if musicchain_last_update else '-' }}",
        ),
    ]
    for old, new in pairs:
        pat = re.compile(rf"(<p(?:\s[^>]*)?>)\s*{re.escape(old)}\s*(</p>)", re.I)
        text, n = pat.subn(rf"\1{new}\2", text)
        changes += n
    return text, changes


def fix_aia_placeholders(text: str) -> tuple[str, int]:
    changes = 0
    for old, new in [
        (
            "Aia Value Text Success",
            '{{ "%.2f"|format(viewer_aia) }} AIA',
        ),
        (
            "Aia Value Text Warning",
            '{{ "%.2f"|format(creator_aia) }} AIA',
        ),
    ]:
        pat = re.compile(rf"(<p(?:\s[^>]*)?>)\s*{re.escape(old)}\s*(</p>)", re.I)
        text, n = pat.subn(rf"\1{new}\2", text)
        changes += n

    if "advertising_exchange" in text or "card-exchange" in text:
        hints = [
            "Earned by watching ads.",
            "Earned when others view your ads.",
        ]
        hint_idx = 0
        hint_pat = re.compile(r"(<p(?:\s[^>]*)?>)\s*Hint\s*(</p>)", re.I)

        def hint_repl(m: re.Match) -> str:
            nonlocal hint_idx, changes
            if "advertising_exchange" in text and hint_idx < len(hints):
                label = hints[hint_idx]
                hint_idx += 1
                changes += 1
                return m.group(1) + label + m.group(2)
            if "card-exchange" in text:
                changes += 1
                return (
                    m.group(1)
                    + "Need at least {{ min_required|int }} AIA to exchange."
                    + m.group(2)
                )
            return m.group(0)

        text = hint_pat.sub(hint_repl, text)
    elif "sia-action-panel" in text:
        text, n = re.subn(
            r"(<p(?:\s[^>]*)?>)\s*Hint\s*(</p>)",
            r"\1Tap an action to send live energy. Costs &amp; rewards scale with your tier automatically.\2",
            text,
            count=1,
            flags=re.I,
        )
        changes += n
    return text, changes


def fix_stream_page(text: str) -> tuple[str, int]:
    """Repair stream.html headline and section headings corrupted by auto-i18n."""
    if "stream" not in text.lower() and "Headline-Stream" not in text:
        return text, 0
    changes = 0

    text, n = re.subn(
        r'(<h1\b[^>]*\bid="Headline-Stream"[^>]*>)\s*🌊🌀\s*\{\{\s*title\s*\}\}\s*🌀🌊\s*(</h1>)',
        r"\1🌊🌀 {{ title | default('MusicChain - Stream', true) }} 🌀🌊\2",
        text,
        flags=re.I,
    )
    changes += n

    text, n = re.subn(
        r'(<h1\b[^>]*>)\s*Headline\s+Stream\s*(</h1>)',
        r'<h1 id="Headline-Stream">🌊🌀 {{ title | default(\'MusicChain - Stream\', true) }} 🌀🌊</h1>',
        text,
        flags=re.I,
    )
    changes += n

    text, n = replace_sequential_inner(
        text,
        "Heading",
        [
            "⛓️ MusicChain PInteractioning Resources 🌾",
            "💥 Total PInteraction Resources 🌾",
        ],
    )
    changes += n

    text, n = re.subn(
        r'(<h2 class="heading-c-itc">)\s*🌐 Global TInteraction Totals 🌾\s*(</h2>\s*<table[^>]*>.*?<th[^>]*>TIA ID</th>)',
        r"\1TInteractions\2",
        text,
        count=1,
        flags=re.S | re.I,
    )
    changes += n

    text, n = re.subn(
        r'(<strong>\s*<h2 class="itc-c">)\s*Itc C\s*(</h2>)',
        r"\1\n                    {{ interaction_type|capitalize }}s:\n                \2",
        text,
        flags=re.I,
    )
    changes += n

    text, n = re.subn(
        r'(<h2 class="itc-c">)\s*Itc C\s*(</h2>\s*<table[^>]*>.*?<th[^>]*>PIA ID</th>)',
        r"\1PInteractions\2",
        text,
        count=1,
        flags=re.S | re.I,
    )
    changes += n

    if 'class="class="fuel-c-span"' in text:
        text = text.replace('class="class="fuel-c-span"', 'class="fuel-c-span"')
        changes += 1

    return text, changes


SCOREBOARD_GRID_BLOCK = """  <div class="scoreboard-grid">
    <h5 class="scoreboard-metric" id="scoreboard-tracks">Today Uploaded Tracks: {{ today_data['tracks']|default(0) }}</h5>
    <h5 class="scoreboard-metric" id="scoreboard-logins">Today Logins: {{ today_data['logins']|default(0) }}</h5>
    <h5 class="scoreboard-metric" id="scoreboard-interactions">Today Interactions: {{ today_data.get('interaction_total', today_data.get('interactions', 0))|default(0) }}</h5>
    <h5 class="scoreboard-metric" id="scoreboard-claims">Today Claims: {{ today_data['claims']|default(0) }}</h5>
    <h5 class="scoreboard-metric" id="scoreboard-listens">Today Listens: {{ today_data['listens']|default(0) }}</h5>
    <h5 class="scoreboard-metric" id="scoreboard-session-listens">Today Session Listens: {{ today_data.get('session_listens', today_data.get('listens_sessions', 0))|default(0) }}</h5>
    <h5 class="scoreboard-metric" id="scoreboard-trades">Today Trades: {{ today_data['trades']|default(0) }}</h5>
    <h5 class="scoreboard-metric" id="scoreboard-shop">Today Shop Purchases: {{ today_data['shop_purchases']|default(0) }}</h5>
    <h5 class="scoreboard-metric" id="scoreboard-playtime">Today Playtime: {{ today_data['playtime']|format_time }}</h5>
    <h5 class="scoreboard-metric" id="scoreboard-session-playtime">Today Session Playtime: {{ today_data.get('session_playtime', 0)|format_time }}</h5>
    <h5 class="scoreboard-metric" id="scoreboard-live-points">Today Live Points: {{ "%.6f"|format(today_data.get('live_points', 0)|float) }}</h5>
    <h5 class="scoreboard-metric" id="scoreboard-fuel">Today FUEL: {{ "%.9f"|format(today_data['fuel']|default(0)) }}</h5>
    <h5 class="scoreboard-metric" id="scoreboard-gas">Today GAS: {{ "%.9f"|format(today_data['gas']|default(0)) }}</h5>
    <h5 class="scoreboard-metric" id="scoreboard-mccc">Today McCC: {{ "%.9f"|format(today_data['mccc']|default(0)) }}</h5>
    <h5 id="in-depth-score-board-seed-node" class="scoreboard-seed-node">
      Today Seed-a-Node: {{ today_data['seed_node_validations']|default(0) }} validated
      · Network impact (Isystem3):
      <span class="itc-c">+{{ "%.9f"|format(today_data['network_impact_itc']|default(0)) }} ITC</span>
      · 💎 {{ "%.9f"|format(today_data['seed_node_mccc']|default(0)) }} McCC
      · ⛽ {{ "%.9f"|format(today_data['seed_node_fuel']|default(0)) }} FUEL
      · 🛢️ {{ "%.9f"|format(today_data['seed_node_gas']|default(0)) }} GAS
    </h5>
    <h5 id="in-depth-score-board-effectificienty" class="scoreboard-effectificienty">
      Today Effectificienty impact:
      <strong class="scoreboard-eff-score">{{ "%.6f"|format(today_data['effectificienty']|default(0)) }}</strong>
      {% if today_data.get('effectificienty_delta') is not none %}
      <span class="eff-delta {% if today_data.effectificienty_delta > 0 %}eff-delta-up{% elif today_data.effectificienty_delta < 0 %}eff-delta-down{% else %}eff-delta-neutral{% endif %}">
        {%- if today_data.effectificienty_delta > 0 %}+{% endif -%}
        {{ "%.6f"|format(today_data.effectificienty_delta) }}
        {%- if today_data.get('effectificienty_delta_pct') is not none %} ({{ "%.2f"|format(today_data.effectificienty_delta_pct) }}% vs yesterday){% endif -%}
      </span>
      {% endif %}
    </h5>
  </div>"""


def fix_in_depth_score_board(text: str) -> tuple[str, int]:
    if "in-depth-score-board" not in text and "in_depth_score_board" not in text:
        return text, 0
    changes = 0

    text, n = re.subn(
        r"<h1[^>]*>[^<]*Score-Board[^<]*</h1>",
        '<h1 id="Headline-Scoreboard">🌞 {{ title | default(\'MusicChain - In-Depth Scoreboard\', true) }} 🌞</h1>',
        text,
        flags=re.I,
    )
    changes += n

    text, n = re.subn(
        r"(<p class=\"scoreboard-window-meta\">)\s*Scoreboard Window Meta\s*(</p>)",
        r"\1Rolling totals for the last 31 calendar days.\2",
        text,
        flags=re.I,
    )
    changes += n

    corrupt_grid = (
        "In Depth Score Board" in text
        or text.count('id="in-depth-score-board"') > 1
        or text.count("Today Uploaded Tracks:") > 1
    )
    if corrupt_grid:
        grid_pat = re.compile(
            r"<div class=\"scoreboard-grid\">.*?</div>\s*(?=<h5 class=\"scoreboard-itc\"|</div>)",
            re.S,
        )
        text, n = grid_pat.subn(SCOREBOARD_GRID_BLOCK, text, count=1)
        changes += n

    text, n = replace_sequential_inner(text, "In Depth Score Board", [
        "Today Uploaded Tracks: {{ today_data['tracks']|default(0) }}",
        "Today Logins: {{ today_data['logins']|default(0) }}",
        "Today Interactions: {{ today_data.get('interaction_total', today_data.get('interactions', 0))|default(0) }}",
        "Today Claims: {{ today_data['claims']|default(0) }}",
        "Today Listens: {{ today_data['listens']|default(0) }}",
        "Today Session Listens: {{ today_data.get('session_listens', today_data.get('listens_sessions', 0))|default(0) }}",
        "Today Trades: {{ today_data['trades']|default(0) }}",
        "Today Shop Purchases: {{ today_data['shop_purchases']|default(0) }}",
        "Today Playtime: {{ today_data['playtime']|format_time }}",
        "Today Session Playtime: {{ today_data.get('session_playtime', 0)|format_time }}",
        "Today Live Points: {{ \"%.6f\"|format(today_data.get('live_points', 0)|float) }}",
        "Today FUEL: {{ \"%.9f\"|format(today_data['fuel']|default(0)) }}",
        "Today GAS: {{ \"%.9f\"|format(today_data['gas']|default(0)) }}",
        "Today McCC: {{ \"%.9f\"|format(today_data['mccc']|default(0)) }}",
    ])
    changes += n

    return text, changes


CANVAS_CARD_TITLES: dict[str, str] = {
    "interactionCountChart": "TInterAction Counts Overview",
    "resourceFlowChart": "Total Resource Flow",
    "justListenedResourceChart": "Listening & Listened Resources",
    "piaChart": "PIA Resource Distribution (Given vs Received)",
    "siaChart": "SIA Resource Distribution (Viewer vs Host)",
    "aiaChart": "AIA Resource Distribution (Creator vs Viewer)",
    "trackEngagementChart": "Engagement Overview",
    "trackResourceChart": "Resource Flow Overview",
    "uploadedEngagementChart": "Engagement Overview",
    "uploadedResourceChart": "Resource Flow Overview",
    "interactionResourceChart": "Resource Flow (McCC / Fuel / Gas)",
    "sessionInteractionCountChart": "Interaction Type Frequency",
    "sessionInteractionResourceChart": "Resource Flow (McCC / Fuel / Gas)",
    "topChainerResources": "💎 Resource Balances Overview",
    "topChainerActivity": "📊 Activity Overview",
}

ANALYTICS_NAV_ALT_FIXES: list[tuple[str, str]] = [
    ('alt="Analytics-Uploaded_Tracks" title="Analytics-Uploaded_Tracks"', 'alt="Uploaded Tracks" title="Uploaded Tracks"'),
    ('alt="Analytics-TInteractions" title="Analytics-TInteractions"', 'alt="Track Interactions" title="Track Interactions"'),
    ('alt="Analytics-PInteractions" title="Analytics-PInteractions"', 'alt="Profile Interactions" title="Profile Interactions"'),
    ('alt="Analytics-SInteractions" title="Analytics-SInteractions"', 'alt="Session Interactions" title="Session Interactions"'),
    ('alt="Advertising-Analytics" title="Advertising-Analytics"', 'alt="Advertising Analytics" title="Advertising Analytics"'),
]


def fix_card_titles_by_canvas(text: str) -> tuple[str, int]:
    """Repair h6.card-title above canvas elements using canvas id → title map."""
    changes = 0
    if "Card Title Mb 2" not in text and "Card Title Mb 2 Text Glow" not in text:
        return text, 0

    # PInteractions uses interactionCountChart with a different title.
    if "Profile Interaction Analytics" in text:
        text = text.replace(
            '<h6 class="card-title mb-2">Card Title Mb 2</h6>\n          <canvas id="interactionCountChart"',
            '<h6 class="card-title mb-2">Interaction Type Frequency</h6>\n          <canvas id="interactionCountChart"',
            1,
        )
        changes += 1

    for canvas_id, title in CANVAS_CARD_TITLES.items():
        pat = re.compile(
            rf'(<h6 class="card-title mb-2(?: text-glow)?">)\s*Card Title Mb 2(?: Text Glow)?\s*(</h6>\s*(?:<div[^>]*>\s*)*<canvas id="{re.escape(canvas_id)}")',
            re.I | re.S,
        )
        text, n = pat.subn(rf"\1{title}\2", text)
        changes += n

    # advertising_analytics progression cards use Jinja in title
    text, n = re.subn(
        r'<h6 class="card-title mb-2 text-glow">Card Title Mb 2 Text Glow</h6>\s*<canvas id="(creator|viewer)Chart-\{\{ cid \}\}"',
        r'<h6 class="card-title mb-2 text-glow">#{{ cid }} — {{ p.name }}</h6>\n              <canvas id="\1Chart-{{ cid }}"',
        text,
    )
    changes += n

    return text, changes


def fix_analytics_charts_page(text: str, catalog: dict[str, str]) -> tuple[str, int]:
    """Repair analytics.html chart headings, nav tooltips, and empty-state copy."""
    if (
        "analytics-charts-headline" not in text
        and "Card Title Mb 2" not in text
        and "Analytics Charts Headline" not in text
        and "Analytics Chart Sub" not in text
        and "Analytics-Uploaded_Tracks" not in text
        and "Section Title" not in text
    ):
        return text, 0
    changes = 0

    for old, new in ANALYTICS_NAV_ALT_FIXES:
        if old in text:
            text = text.replace(old, new)
            changes += 1

    headline = catalog.get("analytics.analytics_charts", "📈 Analytics Charts")
    if ">Analytics Charts Headline</h2>" in text:
        text = text.replace(">Analytics Charts Headline</h2>", f">{headline}</h2>", 1)
        changes += 1

    empty_states = [
        (
            ">Analytics Chart Sub</p>",
            ">" + catalog.get(
                "analytics.no_live_session_stream_interactions_recorded_yet",
                "No live-session stream interactions recorded yet.",
            ) + "</p>",
        ),
        (
            "<h3 class=\"mt-4\">Mt 4</h3>",
            "<h3 class=\"mt-4\">" + catalog.get(
                "analytics.viewer_campaigns_aia_earned_watching_ads",
                "👀 Viewer Campaigns (AIA earned watching ads)",
            ) + "</h3>",
        ),
    ]
    # Apply creator/viewer empty messages in order when multiple Analytics Chart Sub exist.
    creator_msg = catalog.get(
        "analytics.no_creator_advertising_campaigns_with_views_yet",
        "No creator advertising campaigns with views yet.",
    )
    viewer_msg = catalog.get(
        "analytics.no_ad_views_recorded_as_viewer_yet",
        "No ad views recorded as viewer yet.",
    )
    if text.count(">Analytics Chart Sub</p>") >= 1:
        text = text.replace(">Analytics Chart Sub</p>", f">{creator_msg}</p>", 1)
        changes += 1
    if ">Analytics Chart Sub</p>" in text:
        text = text.replace(">Analytics Chart Sub</p>", f">{viewer_msg}</p>", 1)
        changes += 1

    for old, new in empty_states:
        if old in text and new not in text:
            text = text.replace(old, new, 1)
            changes += 1

    if ">Section Title</h2>" in text:
        text = text.replace(
            ">Section Title</h2>",
            ">" + catalog.get("advertising_analytics.ad_analytics", "Ad Analytics") + "</h2>",
            1,
        )
        changes += 1

    ad_fixes = [
        (
            '<h6 class="card-title mb-2 text-glow">Card Title Mb 2 Text Glow</h6>\n          <div class="stat-row"><span>Exchanges</span><strong>{{ exchange_summary.viewer.count }}</strong>',
            '<h6 class="card-title mb-2 text-glow">AIA Exchange — Viewer</h6>\n          <div class="stat-row"><span>Exchanges</span><strong>{{ exchange_summary.viewer.count }}</strong>',
        ),
        (
            '<h6 class="card-title mb-2 text-glow">Card Title Mb 2 Text Glow</h6>\n          <div class="stat-row"><span>Exchanges</span><strong>{{ exchange_summary.creator.count }}</strong>',
            '<h6 class="card-title mb-2 text-glow">AIA Exchange — Creator</h6>\n          <div class="stat-row"><span>Exchanges</span><strong>{{ exchange_summary.creator.count }}</strong>',
        ),
        (
            'type="button">Nav Link Active Id Creator Tab Data Bs Toggle Tab</button>',
            'type="button">Creator</button>',
        ),
        (
            'type="button">Nav Link Id Viewer Tab Data Bs Toggle Tab Data Bs</button>',
            'type="button">Viewer</button>',
        ),
        (">Text Muted Text Center</p>", ">No creator-side data in this range.</p>"),
    ]
    if ">Form Label</label>" in text:
        text = text.replace(">Form Label</label>", ">Start</label>", 1)
        changes += 1
    for old, new in ad_fixes:
        if old in text:
            text = text.replace(old, new, 1)
            changes += 1
    if ">Form Label</label>" in text:
        text = text.replace(">Form Label</label>", ">End</label>", 1)
        changes += 1
    if ">Form Label</label>" in text:
        text = text.replace(
            ">Form Label</label>",
            ">" + catalog.get("advertising_analytics.campaign_optional", "Campaign (optional)") + "</label>",
            1,
        )
        changes += 1
    if ">No creator-side data in this range.</p>" in text and text.count(">No creator-side data in this range.</p>") > 1:
        text = text.replace(
            ">No creator-side data in this range.</p>",
            ">No viewer-side data in this range.</p>",
            1,
        )
        changes += 1

    text, n = fix_card_titles_by_canvas(text)
    changes += n
    return text, changes


def fix_test_pilot_page(text: str) -> tuple[str, int]:
    """Repair test_pilot/index.html labels corrupted from CSS class slugs."""
    if "tp-page" not in text and "test_pilot" not in text and "Tp Kicker" not in text:
        return text, 0
    changes = 0

    replacements = [
        ('<p class="tp-kicker">Tp Kicker</p>', '<p class="tp-kicker">🧪 MusicChain Test Pilot Program</p>'),
        (
            '<p class="tp-lead">Tp Lead</p>',
            '<p class="tp-lead">Report bugs, try missions early, vote on ideas — earn XP, badges, and small ITC/McCC rewards.</p>',
        ),
        ('<p class="tp-level">Tp Level</p>', '<p class="tp-level">{{ dashboard.level_label }}</p>'),
        (
            '<p class="tp-meta">Tp Meta</p>',
            '<p class="tp-meta">Member since {{ p.member_since_version }} · Badge: {{ p.badge_slug.replace(\'_\', \' \').title() }}</p>',
        ),
        ('<p class="tp-muted">Tp Muted</p>', '<p class="tp-muted">{{ c.participants_label }}</p>'),
        ('<button type="button" class="tp-join-mission"></button>', '<button type="button" class="tp-join-mission">Join mission</button>'),
        ('<button type="button"></button>', '<button type="button" class="tp-vote-btn">👍 {{ idea.vote_count }}</button>'),
    ]
    for old, new in replacements:
        if old in text:
            text = text.replace(old, new)
            changes += 1

    text, n = re.subn(
        r'(<h1\b[^>]*\bid="Headline-Test-Pilot"[^>]*>)\s*(?:Tp Kicker|Headline Test Pilot|Test Pilot)\s*(</h1>)',
        r"\1{{ title | default('MusicChain - Test Pilot', true) }}\2",
        text,
        flags=re.I,
    )
    changes += n

    text, n = re.subn(
        r'(<h1\b[^>]*>)\s*(?:Tp Kicker|Headline Test Pilot)\s*(</h1>)',
        r'<h1 id="Headline-Test-Pilot">{{ title | default(\'MusicChain - Test Pilot\', true) }}</h1>',
        text,
        count=1,
        flags=re.I,
    )
    changes += n

    return text, changes


def fix_shop_bundles(text: str) -> tuple[str, int]:
    """Repair shop.html bundle column headers and bundle names."""
    if "Headline-Shop" not in text and "Coins-Bundle1" not in text and "Mccc C" not in text:
        return text, 0
    changes = 0

    header_fixes = [
        ('<h2 class="mccc-c">Mccc C</h2>', '<h2 class="mccc-c">💎🤑 McCC-Bundle 🤑💎</h2>'),
        ('<h2 class="fuel-c">Fuel C</h2>', '<h2 class="fuel-c">💥⛽ FUEL-Bundle ⛽💥</h2>'),
        ('<h2 class="gas-c">Gas C</h2>', '<h2 class="gas-c">⚡🛢️ GAS-Bundle 🛢️⚡</h2>'),
    ]
    for old, new in header_fixes:
        if old in text:
            text = text.replace(old, new)
            changes += 1

    text, n = re.subn(
        r'(<h3 class="p-c-red">)\s*Shop\s*(</h3>)',
        r"\1{{ bundle.name }}\2",
        text,
        flags=re.I,
    )
    changes += n

    return text, changes


def fix_resource_class_slug_headings(text: str) -> tuple[str, int]:
    """Fix h2/h3 headings where inner text is a corrupted CSS class slug."""
    changes = 0
    slug_map = {
        "mccc-c": "💠 MCCC",
        "fuel-c": "⛽ Fuel",
        "gas-c": "🔥 Gas",
    }
    for cls, label in slug_map.items():
        corrupt = cls.replace("-", " ").title().replace("C", " C")  # mccc-c -> Mccc C
        pat = re.compile(
            rf'(<h[23]\b[^>]*\bclass="[^"]*\b{re.escape(cls)}\b[^"]*"[^>]*>)\s*{re.escape(corrupt)}\s*(</h[23]>)',
            re.I,
        )
        text, n = pat.subn(rf"\1{label}\2", text)
        changes += n
    return text, changes


def fix_bootstrap_class_slug_text(text: str) -> tuple[str, int]:
    """Repair visible Bootstrap utility class names (mb-2 → Mb 2, etc.)."""
    changes = 0
    exact: list[tuple[str, str, int | None]] = [
        (
            "Mb 2 Text Muted Small Font Size 23 Px Mono P C Gre",
            "Created: {{ c.created_at.strftime('%Y-%m-%d %H:%M') if c.created_at else '—' }}",
            None,
        ),
        (">Mb 3</h5>", ">✨ Community Engagements</h5>", None),
        (">Mb 2</h1>", ">🔐 Useri3Lockchain Directory</h1>", None),
        (">Mb 3</h3>", ">Blockchain Events</h3>", None),
        ('<p class="Title-Lib mb-2">Title Lib Mb 2</p>', '<p class="Title-Lib mb-2">{{ campaign.title }}</p>', None),
        ("Text 2Xl Font Bold Mb 4 Text Pink 500", "2FA Setup", None),
        (
            ">Mb 4</p>",
            ">Scan the QR code with your Authenticator app (Google Authenticator, Authy, etc.)</p>",
            None,
        ),
        (">Mb 2</p>", ">Enter the 6-digit code to activate 2FA:</p>", None),
        (
            "Text Sm Mt 4 Text Gray 400",
            "If you have trouble, make sure the time on your device is correct.",
            None,
        ),
        (">No Results</p>", ">Start typing to explore the MusicChain 🌍</p>", None),
    ]
    for old, new, limit in exact:
        if old in text:
            text = text.replace(old, new, limit if limit is not None else -1)
            changes += 1
    if ">Form Label</label>" in text:
        text = text.replace(">Form Label</label>", ">Filter by Role</label>", 1)
        changes += 1
    if ">Form Label</label>" in text:
        text = text.replace(">Form Label</label>", ">Filter by State</label>", 1)
        changes += 1
    return text, changes


def fix_musicchain_user_page(text: str) -> tuple[str, int]:
    """Repair MusicChain_user.html section titles and jump navigation."""
    if "MusicChain_user" not in text and "smooth-jump-nav" not in text:
        return text, 0
    changes = 0
    replacements = [
        (
            "Jump Btn Onclick Smoothjumpto I3Log Section",
            "📜 I3Log",
        ),
        (
            "Jump Btn Onclick Smoothjumpto Description Section",
            "📖 About MusicChain",
        ),
        (
            "Jump Btn Onclick Smoothjumpto Promotion Section",
            "🚀 Promotions",
        ),
        (
            "Jump Btn Onclick Smoothjumpto Smooth Jump Nav",
            "⬆️ Jump Back to Top",
        ),
        (">I3Log Title</h2>", ">📜 MusicChain I3log 📜</h2>"),
        (">Description Title</h2>", ">📖 About MusicChain 📖</h2>"),
        (
            ">Description Text</p>",
            ">🎵 MusicChain is the decentralized music ecosystem — transparent royalties, creator ownership, and on-chain interactions.</p>",
        ),
        (">Promotion Title</h2>", ">🚀 Featured Promotions 🚀</h2>"),
        (">Kai Chat Title</h2>", ">💬 Chat with MusicChain KAI 💬</h2>"),
        (
            ">Kai Chat Message</p>",
            ">KAI chat is coming soon — ask questions, get platform tips, and explore MusicChain with AI assistance.</p>",
        ),
        (">Promotion Item</p>", ">🏆 Top Contributor</p>"),
    ]
    for old, new in replacements:
        if old in text:
            count = text.count(old)
            text = text.replace(old, new)
            changes += count
    if ">Track Title</h3>" in text and "trade in trades" in text:
        text = text.replace(">Track Title</h3>", ">Trade #{{ trade.id }}</h3>", 1)
        changes += 1
    return text, changes


def fix_stream_aia_placeholders(text: str) -> tuple[str, int]:
    text, changes = fix_aia_placeholders(text)
    if "stream" not in text and "AIA Exchange Hub" not in text and "H2Resources" not in text:
        return text, changes
    text, n = replace_sequential_inner(text, "H2Resources", ["🔄 AIA Exchange Hub"])
    changes += n
    text, n = replace_sequential_inner(text, "Heading C Itc", ["📊 AIA Exchange History"])
    changes += n
    return text, changes


def fix_gift_page_headings(text: str) -> tuple[str, int]:
    changes = 0
    title_by_hint = [
        ("send_gift", "🎁 Send a Gift"),
        ("received_gifts", "🎁 Received Gifts"),
        ("sent_gifts", "📤 Sent Gifts"),
    ]
    for hint, title in title_by_hint:
        if hint in text:
            text, n = replace_sequential_inner(text, "Text Center Mb 4", [title])
            changes += n
    return text, changes


def fix_playlists_buttons(text: str) -> tuple[str, int]:
    changes = 0
    pairs = [
        (
            "Btn Create Data Action Create Playlist",
            "+ Create Playlist",
        ),
        (
            '<button type="submit">Submit</button>',
            None,
        ),
    ]
    if "Btn Create Data Action Create Playlist" in text:
        text = text.replace(pairs[0][0], pairs[0][1])
        changes += 1
    if 'id="createPlaylistForm"' in text:
        text, n = re.subn(
            r'(<form[^>]*\bid="createPlaylistForm"[^>]*>.*?<button[^>]*type=["\']submit["\'][^>]*>)\s*Submit\s*(</button>)',
            r"\1Create Playlist\2",
            text,
            count=1,
            flags=re.S,
        )
        changes += n
    if 'id="editPlaylistForm"' in text:
        text, n = re.subn(
            r'(<form[^>]*\bid="editPlaylistForm"[^>]*>.*?<button[^>]*type=["\']submit["\'][^>]*>)\s*Submit\s*(</button>)',
            r"\1Save Changes\2",
            text,
            count=1,
            flags=re.S,
        )
        changes += n
    return text, changes


def line_is_corrupt(line: str) -> bool:
    if "H2Resources" in line or "Heading C Itc" in line:
        return True
    if "Musicchain Updated" in line or "Musicchain Notes" in line:
        return True
    if "Aia Value Text" in line:
        return True
    if ">Hint</p>" in line:
        return True
    if "P C Orange" in line or "P C White" in line or "P C Yellow" in line:
        return True
    if "Btnbtn Success" in line:
        return True
    if "Font Size 19 Px Mono P C Green" in line:
        return True
    if "Card Title" in line and "P C Orange" in line:
        return True
    if re.search(r">Id [A-Za-z]", line):
        return True
    if re.search(r">Tier Title Class", line):
        return True
    if re.search(r">Mb \d+ P C Orange<", line):
        return True
    if SUBMIT_SKIP_GENERIC.search(line):
        return True
    return False


def button_inner_is_corrupt(inner: str) -> bool:
    first = inner.strip().splitlines()[0].strip()
    if not first:
        return False
    return inner_is_corrupt_literal(first)


def extract_button_inners(html: str) -> dict[str, str]:
    labels: dict[str, str] = {}
    for m in re.finditer(r"<button\b([^>]*)>(.*?)</button>", html, re.S | re.I):
        attrs, inner = m.group(1), m.group(2).strip()
        if not inner or button_inner_is_corrupt(inner):
            continue
        id_m = re.search(r'\bid="([^"]+)"', attrs)
        if id_m:
            labels[id_m.group(1)] = inner
    return labels


def submit_button_key(open_tag: str) -> str | None:
    id_m = re.search(r'\bid="([^"]+)"', open_tag)
    if id_m:
        return f"id:{id_m.group(1)}"
    name_m = re.search(r'\bname="([^"]+)"', open_tag)
    if name_m:
        return f"name:{name_m.group(1)}"
    form_m = re.search(r'\bform="([^"]+)"', open_tag)
    if form_m:
        return f"form:{form_m.group(1)}"
    cls_m = re.search(r'\bclass="([^"]+)"', open_tag)
    if cls_m:
        return f"class:{cls_m.group(1)}"
    return None


def extract_submit_labels(html: str) -> dict[str, str]:
    labels: dict[str, str] = {}
    for m in re.finditer(
        r"(<button\b([^>]*type=[\"']submit[\"'][^>]*)>)(.*?)(</button>)",
        html,
        re.S | re.I,
    ):
        open_tag, inner = m.group(1), m.group(3).strip()
        if not inner or inner == "Submit" or button_inner_is_corrupt(inner):
            continue
        key = submit_button_key(m.group(2))
        if key:
            labels[key] = inner
    return labels


def sync_lines_from_root(tpl_path: Path, root_path: Path) -> tuple[str, int]:
    if not root_path.is_file() or not tpl_path.is_file():
        return tpl_path.read_text(encoding="utf-8", errors="replace"), 0
    tpl_lines = tpl_path.read_text(encoding="utf-8", errors="replace").splitlines()
    root_lines = root_path.read_text(encoding="utf-8", errors="replace").splitlines()
    changes = 0
    for i, line in enumerate(tpl_lines):
        if not line_is_corrupt(line):
            continue
        jinja = re.search(r"\{\{.*", line)
        if jinja:
            tail = jinja.group(0)
            for rline in root_lines:
                if tail in rline and not line_is_corrupt(rline):
                    if tpl_lines[i] != rline:
                        tpl_lines[i] = rline
                        changes += 1
                    break
            continue
        # Match by element id when present
        id_m = re.search(r'\bid="([^"]+)"', line)
        if id_m:
            btn_id = id_m.group(1)
            pat = re.compile(rf'\bid="{re.escape(btn_id)}"[^>]*>([^<]+)<')
            for rline in root_lines:
                m = pat.search(rline)
                if m and not CORRUPT_INNER.match(m.group(1).strip()):
                    new_line = pat.sub(lambda mm: mm.group(0).replace(mm.group(1), m.group(1)), line, count=1)
                    if new_line != line:
                        tpl_lines[i] = new_line
                        changes += 1
                    break
    return "\n".join(tpl_lines) + ("\n" if tpl_path.read_text().endswith("\n") else ""), changes


def apply_button_labels_by_id(text: str, labels: dict[str, str]) -> tuple[str, int]:
    changes = 0
    for btn_id, good_label in labels.items():
        pat = re.compile(
            rf'(<button\b[^>]*\bid="{re.escape(btn_id)}"[^>]*>)(.*?)(</button>)',
            re.S | re.I,
        )

        def repl(mm: re.Match, good: str = good_label) -> str:
            inner = mm.group(2).strip()
            if button_inner_is_corrupt(inner):
                return mm.group(1) + good + mm.group(3)
            return mm.group(0)

        text, n = pat.subn(repl, text)
        changes += n
    return text, changes


def sync_buttons_from_root(text: str, root_path: Path) -> tuple[str, int]:
    if not root_path.is_file():
        return text, 0
    root_text = root_path.read_text(encoding="utf-8", errors="replace")
    return apply_button_labels_by_id(text, extract_button_inners(root_text))


def sync_submit_buttons_from_root(text: str, root_path: Path) -> tuple[str, int]:
    if not root_path.is_file():
        return text, 0
    root_text = root_path.read_text(encoding="utf-8", errors="replace")
    submit_labels = extract_submit_labels(root_text)
    if not submit_labels:
        return text, 0
    changes = 0
    pat = re.compile(
        r"(<button\b([^>]*type=[\"']submit[\"'][^>]*)>)(.*?)(</button>)",
        re.S | re.I,
    )

    def repl(m: re.Match) -> str:
        nonlocal changes
        open_tag, inner = m.group(1), m.group(3).strip()
        if not button_inner_is_corrupt(inner):
            return m.group(0)
        key = submit_button_key(m.group(2))
        good = submit_labels.get(key or "")
        if not good:
            return m.group(0)
        changes += 1
        return open_tag + good + m.group(4)

    text = pat.sub(repl, text)
    return text, changes


def humanize_button_id(btn_id: str) -> str:
    spaced = re.sub(r"[-_]+", " ", btn_id)
    spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", spaced)
    return spaced.strip().title()


def fix_remaining_corrupt_id_buttons(text: str) -> tuple[str, int]:
    pat = re.compile(
        r'(<button\b[^>]*\bid="([^"]+)"[^>]*>)\s*Id [^<]+(\s*</button>)',
        re.I,
    )

    def repl(m: re.Match) -> str:
        btn_id = m.group(2)
        label = BUTTON_ID_FALLBACKS.get(btn_id) or humanize_button_id(btn_id)
        return m.group(1) + label + m.group(3)

    text, n = pat.subn(repl, text)
    return text, n


def sync_submit_buttons_sequential(text: str, root_text: str) -> tuple[str, int]:
    root_labels = [
        m.group(2).strip()
        for m in re.finditer(
            r"<button\b([^>]*type=[\"']submit[\"'][^>]*)>(.*?)</button>",
            root_text,
            re.S | re.I,
        )
    ]
    if not root_labels:
        return text, 0
    idx = 0
    changes = 0
    pat = re.compile(
        r"(<button\b([^>]*type=[\"']submit[\"'][^>]*)>)(.*?)(</button>)",
        re.S | re.I,
    )

    def repl(m: re.Match) -> str:
        nonlocal idx, changes
        inner = m.group(3).strip()
        good = root_labels[idx] if idx < len(root_labels) else ""
        idx += 1
        if button_inner_is_corrupt(inner) and good and not button_inner_is_corrupt(good):
            changes += 1
            return m.group(1) + good + m.group(4)
        return m.group(0)

    text = pat.sub(repl, text)
    return text, changes


def apply_button_id_fallbacks(text: str) -> tuple[str, int]:
    text, n = apply_button_labels_by_id(text, BUTTON_ID_FALLBACKS)
    text, n2 = fix_remaining_corrupt_id_buttons(text)
    return text, n + n2


def fix_submit_id_fallbacks(text: str) -> tuple[str, int]:
    changes = 0
    for btn_id, label in SUBMIT_ID_FALLBACKS.items():
        pat = re.compile(
            rf'(<button\b[^>]*\bid="{re.escape(btn_id)}"[^>]*>)\s*Submit(\s*</button>)',
            re.I,
        )
        text, n = pat.subn(rf"\1{label}\2", text)
        changes += n
    return text, changes


def fix_advertising_card_title(text: str) -> tuple[str, int]:
    changes = 0
    for old in [
        f'<h5 class="card-title p-c-orange font-size-23-px-mono">{CARD_TITLE_ORANGE}</h5>',
        f"<h5>{CARD_TITLE_ORANGE}</h5>",
    ]:
        if old in text:
            text = text.replace(old, "<h5>{{ c.emoji }} {{ c.title }}</h5>", 1)
            changes += 1
    return text, changes


def fix_top_chainers_heading(text: str, catalog: dict[str, str]) -> tuple[str, int]:
    title = catalog.get("top_chainers.top_chainers", "🏆 Top Chainers")
    changes = 0
    for old in [
        '<h2 class="p-c-orange">P C Orange</h2>',
        "<h2>P C Orange</h2>",
    ]:
        if old in text:
            text = text.replace(old, f"<h2>{title}</h2>", 1)
            changes += 1
    return text, changes


def fix_upload_track_card_title(text: str, catalog: dict[str, str]) -> tuple[str, int]:
    title = catalog.get(
        "upload_track.import_external_media",
        catalog.get("advertising_create.import_external_media", "🌐 Import External Media"),
    )
    changes = 0
    for old in [
        f'<h3 class="card-title font-size-23-px-mono p-c-orange">{CARD_TITLE_BLOB}</h3>',
        f"<h3>{CARD_TITLE_BLOB}</h3>",
    ]:
        if old in text:
            text = text.replace(old, f"<h3>{title}</h3>", 1)
            changes += 1
    return text, changes


def fix_advertising_create_labels(text: str, catalog: dict[str, str]) -> tuple[str, int]:
    if "advertising_create" not in text and "createAdForm" not in text:
        return text, 0
    changes = 0
    field_labels = [
        ("title", "advertising_create.title"),
        ("ad_type", "advertising_create.ad_type"),
        ("creative", "advertising_create.upload_creative"),
        ("poster_image", "advertising_create.poster_cover_image"),
        ("audio_background", "advertising_create.audio_background_image"),
        ("description", "advertising_create.description"),
        ("ad_genre", "advertising_create.ad_genre"),
        ("ad_subgenre", "advertising_create.ad_subgenre"),
        ("reward_mode", "advertising_create.reward_mode"),
        ("max_views", "advertising_create.max_views"),
        ("reward_mccc", "Reward (McCC/sec)"),
        ("reward_fuel", "Reward (FUEL/sec)"),
        ("reward_gas", "Reward (GAS/sec)"),
        ("budget_mccc", "Budget (McCC)"),
        ("budget_fuel", "Budget (FUEL)"),
        ("budget_gas", "Budget (GAS)"),
    ]
    bare_fields = [
        (field, catalog.get(key, key) if "." in key else key)
        for field, key in field_labels
    ]
    text, n = fix_bare_labels_by_name(text, bare_fields)
    changes += n
    for field, key in field_labels:
        label = catalog.get(key, key) if "." in key else key
        pat = re.compile(
            rf'(<label class="font-size-19-px-mono p-c-green">){re.escape(FONT_LABEL_BLOB)}(</label>\s*<(?:input|select|textarea)[^>]*\bname="{field}")',
            re.S,
        )
        text, n = pat.subn(rf"\1{label}\2", text, count=1)
        changes += n
    import_title = catalog.get("advertising_create.import_external_media", "🌐 Import External Media")
    for old in [
        f'<h3 class="card-title font-size-23-px-mono p-c-orange">{CARD_TITLE_BLOB}</h3>',
        f"<h3>{CARD_TITLE_BLOB}</h3>",
    ]:
        if old in text:
            text = text.replace(old, f"<h3>{import_title}</h3>", 1)
            changes += 1
    return text, changes


def fix_artists_heading(text: str, catalog: dict[str, str]) -> tuple[str, int]:
    title = catalog.get("artists.featured_artists", "🎤 Featured Artists")
    changes = 0
    for old in [
        '<h2 class="mb-4 p-c-orange">Mb 4 P C Orange</h2>',
        "<h2>Mb 4 P C Orange</h2>",
    ]:
        if old in text:
            text = text.replace(old, f"<h2>{title}</h2>", 1)
            changes += 1
    return text, changes


def fix_analytics_headings(text: str, catalog: dict[str, str]) -> tuple[str, int]:
    id_map = {
        "total-users": "analytics_dashboard.total_users",
        "total-tracks": "analytics_dashboard.total_tracks",
        "total-interactions": "analytics_dashboard.total_interactions",
        "new-users-30d": "analytics_dashboard.new_users_30d",
    }
    changes = 0
    for el_id, key in id_map.items():
        label = catalog.get(key, el_id.replace("-", " ").title())
        pat = re.compile(rf'(<h2 id="{el_id}">)Id [^<]+(</h2>)')
        text, n = pat.subn(rf"\1{label}\2", text)
        changes += n
    return text, changes


def fix_standalone_btnbtn(text: str) -> tuple[str, int]:
    count = text.count("Btnbtn Success")
    if not count:
        return text, 0
    text = text.replace(
        '<button class="btnbtn-success">Btnbtn Success</button>',
        '<button class="btnbtn-success">📈 Analytics 📈</button>',
    )
    return text, count


def fix_trading_subtitles(text: str) -> tuple[str, int]:
    pat = re.compile(
        r'<p class="p-c-general" style="font-size: 0\.9rem; margin-bottom: 0\.5rem;">P C General Style Font Size 0 9Rem Margin Bottom 0</p>'
    )
    text, n = pat.subn("", text)
    return text, n


def fix_overlay_control_buttons(text: str) -> tuple[str, int]:
    changes = 0
    fixes = [
        ("resource-tracker-close", "×"),
        ("mc-viz-close", "X"),
        ("mc-viz-mode", "Mode: Bars"),
        ("playtime-resources-btn", "⏱️ Calculate Playtime Resources"),
    ]
    for btn_id, label in fixes:
        pat = re.compile(
            rf'(<button\b[^>]*\bid="{re.escape(btn_id)}"[^>]*>)(.*?)(</button>)',
            re.S | re.I,
        )

        def repl(m: re.Match, label: str = label) -> str:
            inner = normalize_button_inner(m.group(2))
            if inner == label:
                return m.group(0)
            if inner_is_corrupt_literal(inner) or len(inner) > 20:
                return m.group(1) + label + m.group(3)
            return m.group(0)

        text, n = pat.subn(repl, text)
        changes += n
    return text, changes


def fix_library_headline(text: str, catalog: dict[str, str]) -> tuple[str, int]:
    """Legacy wrapper — see fix_page_headlines."""
    return fix_page_headlines(text, catalog)


def _title_jinja(default: str) -> str:
    return "{{ title | default('" + default.replace("'", "\\'") + "', true) }}"


PAGE_TITLE_BY_HEADLINE_ID: dict[str, str] = {
    "Headline-Stream": "MusicChain - Stream",
    "Headline-Feed": "MusicChain - Feed (Top Tracks)",
    "Headline-Shop": "MusicChain - Shop",
    "Headline-Analytics": "MusicChain - Analytics",
    "Headline-Trading-Market": "MusicChain - ⚖️🏦 Trading-Market 🏦⚖️",
    "Headline-Library": "MusicChain - Library",
    "Headline-Live": "MusicChain - 🎥🟢 Live-Session 🟢🎥",
    "Headline-Advertising": "MusicChain - Advertising Discovery",
    "Headline-MusicChain": "MusicChain - MusicChain",
    "Headline-Scoreboard": "MusicChain - In-Depth Scoreboard",
    "Headline-Test-Pilot": "MusicChain - Test Pilot",
}

HEADLINE_DISPLAY_WRAP: dict[str, tuple[str, str]] = {
    "Headline-Stream": ("🌊🌀 ", " 🌀🌊"),
    "Headline-Feed": ("🔥 ", " 🔥"),
    "Headline-Shop": ("🛒🛍️ ", " 🛍️🛒"),
    "Headline-Analytics": ("📊 ", " 📊"),
    "Headline-Library": ("🏛️📚 ", " 📚🏛️"),
    "Headline-Advertising": ("📢 ", " 📢"),
    "Headline-MusicChain": ("⛓️ ", " ⛓️"),
    "Headline-Live": ("🔴 ", " 🔴"),
    "Headline-Scoreboard": ("🌞 ", " 🌞"),
}

PAGE_TITLE_BY_HEADLINE_CLASS: dict[str, str] = {
    "Headline-Track-Blockchain": "MusicChain - Track Blockchain",
    "Headline-I3lockchain": "MusicChain - 🧱📎 I3lockchain 📎🧱",
    "userchain-headline": "MusicChain - 👤🔗 User-Chain 👤🔗",
    "create-live-session": "MusicChain - Create Live Session",
    "advertising-exchange": "MusicChain - Advertising-Exchange",
    "SearchTitle": "MusicChain - Search",
    "Cash": "MusicChain - Cash",
}


def _default_title_for_headline_id(headline_id: str) -> str:
    if headline_id in PAGE_TITLE_BY_HEADLINE_ID:
        return PAGE_TITLE_BY_HEADLINE_ID[headline_id]
    slug = headline_id.removeprefix("Headline-").replace("-", " ")
    return f"MusicChain - {slug}"


def _build_headline_inner(headline_id: str) -> str:
    default = _default_title_for_headline_id(headline_id)
    inner = _title_jinja(default)
    pre, suf = HEADLINE_DISPLAY_WRAP.get(headline_id, ("", ""))
    return pre + inner + suf


def _headline_id_slug_variants(headline_id: str) -> set[str]:
    slug = headline_id.removeprefix("Headline-")
    spaced = slug.replace("-", " ")
    variants = {
        headline_id,
        slug,
        spaced,
        f"Headline {spaced}",
        f"Headline-{slug}",
        _default_title_for_headline_id(headline_id),
    }
    return {v.strip() for v in variants if v.strip()}


HEADLINE_H1_BY_ID: dict[str, str] = {
    hid: _build_headline_inner(hid) for hid in PAGE_TITLE_BY_HEADLINE_ID
}

HEADLINE_H1_BY_CLASS: dict[str, str] = {
    "Headline-Profile-Sub": _title_jinja("MusicChain - Profile"),
    "Headline-Track-Blockchain": _title_jinja(PAGE_TITLE_BY_HEADLINE_CLASS["Headline-Track-Blockchain"]),
    "Headline-I3lockchain": _title_jinja(PAGE_TITLE_BY_HEADLINE_CLASS["Headline-I3lockchain"]),
    "Headline": _title_jinja("MusicChain - Profile"),
    "Shop": _build_headline_inner("Headline-Shop"),
    "analytics3": _build_headline_inner("Headline-Analytics"),
    "analytics": _title_jinja("MusicChain - Analytics"),
    "create-live-session": _title_jinja(PAGE_TITLE_BY_HEADLINE_CLASS["create-live-session"]),
    "advertising-exchange": _title_jinja(PAGE_TITLE_BY_HEADLINE_CLASS["advertising-exchange"]),
    "userchain-headline": _title_jinja(PAGE_TITLE_BY_HEADLINE_CLASS["userchain-headline"]),
    "SearchTitle": _title_jinja(PAGE_TITLE_BY_HEADLINE_CLASS["SearchTitle"]),
    "Cash": "💰 " + _title_jinja(PAGE_TITLE_BY_HEADLINE_CLASS["Cash"]) + " 💰",
}

LIBRARY_HEADLINE_MARKUP = (
    '<h1 id="Headline-Library">' + HEADLINE_H1_BY_ID["Headline-Library"] + "</h1>"
)


def _is_corrupt_headline_inner(inner: str, headline_id: str | None = None) -> bool:
    t = normalize_button_inner(inner).strip()
    if not t or "{{" in t or "_('" in t or "data-i18n" in t:
        return False
    if t in ("Headline", "I3lockchain", "Analytics3", "Searchtitle", "Shop"):
        return True
    if re.match(r"^Headline[- ][A-Za-z0-9]", t):
        return True
    if headline_id and t in _headline_id_slug_variants(headline_id):
        return True
    return False


def _class_corrupt_h1_inner(class_str: str, inner: str) -> bool:
    t = normalize_button_inner(inner).strip()
    if not t or "{{" in t or "_('" in t:
        return False
    for cls in class_str.split():
        if cls not in HEADLINE_H1_BY_CLASS:
            continue
        candidates = {cls, cls.title(), cls.capitalize()}
        if cls in PAGE_TITLE_BY_HEADLINE_CLASS:
            candidates.add(PAGE_TITLE_BY_HEADLINE_CLASS[cls])
        if cls == "analytics3":
            candidates.update({"Analytics3", "Analytics"})
        if cls == "Shop":
            candidates.update({"Shop", "MusicChain - Shop"})
        if cls == "analytics":
            candidates.add("Analytics")
        if cls == "create-live-session":
            candidates.update({"Create Live Session", "Create live session"})
        if cls == "advertising-exchange":
            candidates.update({"Advertising Exchange", "Advertising exchange"})
        if cls == "Headline-Profile-Sub":
            candidates.update({"Headline Profile Sub", "Headline-Profile-Sub"})
        if cls == "Headline":
            candidates.add("Headline")
        if cls == "Headline-Track-Blockchain":
            candidates.update({"Headline Track Blockchain", "Headline-Track-Blockchain"})
        if cls == "Headline-I3lockchain":
            candidates.update({"Headline I3lockchain", "I3lockchain"})
        if t in candidates:
            return True
    return False


def fix_page_headlines(text: str, catalog: dict[str, str]) -> tuple[str, int]:
    changes = 0
    pat = re.compile(r"(<h1\b([^>]*)>)(.*?)(</h1>)", re.S | re.I)

    def repl(m: re.Match) -> str:
        nonlocal changes
        attrs = m.group(2)
        inner = normalize_button_inner(m.group(3))
        class_m = re.search(r'\bclass="([^"]+)"', attrs, re.I)
        id_m = re.search(r'\bid="([^"]+)"', attrs, re.I)
        hid = id_m.group(1) if id_m else None

        corrupt = _is_corrupt_headline_inner(inner, hid)
        if not corrupt and class_m and _class_corrupt_h1_inner(class_m.group(1), inner):
            corrupt = True
        if not corrupt:
            return m.group(0)

        if hid:
            if hid == "Headline-Library":
                changes += 1
                return LIBRARY_HEADLINE_MARKUP
            if hid in HEADLINE_H1_BY_ID:
                changes += 1
                return m.group(1) + HEADLINE_H1_BY_ID[hid] + m.group(4)
            if hid.startswith("Headline-"):
                changes += 1
                return m.group(1) + _build_headline_inner(hid) + m.group(4)

        if class_m:
            for cls in class_m.group(1).split():
                if cls == "Shop":
                    changes += 1
                    return '<h1 id="Headline-Shop">' + HEADLINE_H1_BY_ID["Headline-Shop"] + "</h1>"
                if cls == "analytics3":
                    changes += 1
                    return '<h1 id="Headline-Analytics">' + HEADLINE_H1_BY_ID["Headline-Analytics"] + "</h1>"
                if cls in HEADLINE_H1_BY_CLASS:
                    changes += 1
                    return m.group(1) + HEADLINE_H1_BY_CLASS[cls] + m.group(4)

        if re.search(r'\bclass="[^"]*Headline-I3lockchain', attrs, re.I) and inner.strip() == "I3lockchain":
            changes += 1
            return m.group(1) + "{{ title }}" + m.group(4)

        return m.group(0)

    text, n = pat.subn(repl, text)
    changes += n

    # Also repair library headline when inner is a bad literal but id pattern differs slightly.
    lib_pat = re.compile(r'(<h1\b[^>]*\bid="Headline-Library"[^>]*>)(.*?)(</h1>)', re.S | re.I)

    def lib_repl(m: re.Match) -> str:
        nonlocal changes
        inner = normalize_button_inner(m.group(2))
        if "{{ title }}" in inner:
            return m.group(0)
        if _is_corrupt_headline_inner(inner) or inner in ("Headline Library",) or "_('library.headline')" in inner:
            changes += 1
            return LIBRARY_HEADLINE_MARKUP
        return m.group(0)

    text, n2 = lib_pat.subn(lib_repl, text)
    changes += n2
    return text, changes


def fix_library_resource_panel(text: str, catalog: dict[str, str]) -> tuple[str, int]:
    if "resource-tracker-sidebar" not in text:
        return text, 0
    changes = 0
    title = catalog.get("library.listened_resources", "🪙 Listening Resources")
    pat = re.compile(
        r'(<div class="resource-tracker-header">\s*<h3[^>]*>)(.*?)(</h3>)',
        re.S | re.I,
    )

    def repl(m: re.Match) -> str:
        inner = normalize_button_inner(m.group(2))
        if inner_is_corrupt_literal(inner) or inner in ("🪙 Listened's Resources", "Listened's Resources"):
            return m.group(1) + title + m.group(3)
        return m.group(0)

    text, n = pat.subn(repl, text)
    changes += n
    text, n2 = fix_overlay_control_buttons(text)
    return text, changes + n2


def fix_cash_title(text: str) -> tuple[str, int]:
    if '<h1 class="Cash">Cash</h1>' in text:
        text = text.replace(
            '<h1 class="Cash">Cash</h1>',
            '<h1 class="Cash">💰 {{ title }} 💰</h1>',
            1,
        )
        return text, 1
    return text, 0


def fix_user_profile(text: str, catalog: dict[str, str]) -> tuple[str, int]:
    if 'class="Headline">Headline</h1>' not in text and "Jump Btn Onclick" not in text:
        return text, 0
    changes = 0
    replacements = [
        ('<h1 class="Headline">Headline</h1>', '<h1 class="Headline">{{ title }}</h1>'),
        ('<h2 class="Track-List">Track List</h2>', '<h2 class="Track-List">' + catalog.get("user.pinteractions", "🔥 PInteractions 🔥") + '</h2>'),
        ('<h2 class="trackblocks-title">Trackblocks Title</h2>', '<h2 class="trackblocks-title">🧊 {{ user.username }}\'s Track-Blocks 🧊</h2>'),
        ('<h2 class="followers-title">Followers Title</h2>', '<h2 class="followers-title">👥 {{ user.username }}\'s Followers 👥</h2>'),
        ('<p class="follower-role">Follower Role</p>', """<p class="follower-role">
                        {% if follower.role_in_music_industry %}
                            {{ follower.role_in_music_industry }}
                        {% else %}
                            Music Enthusiast
                        {% endif %}
                    </p>"""),
        ('<p class="biography-I b-b-yellow underlined">Biography I B B Yellow Underlined</p>', '<p class="biography-I b-b-yellow underlined">{{ user.biography | nl2br }}</p>'),
        ('<p class="biography-I underlined">Biography I Underlined</p>', """{% if user.country or user.town %}
        <p class="biography-I underlined">{{ user.country }}{% if user.country and user.town %}, {% endif %}{{ user.town }}</p>
        {% endif %}
        {% if user.label %}
        <p class="biography-I b-b-yellow underlined">{{ user.label }}</p>
        {% endif %}
        <p class="biography-I underlined">
          {% if user.role_in_music_industry %}
            Roles: {{ user.role_in_music_industry | map('title') | join(', ') }}
          {% else %}
            Roles: Not specified
          {% endif %}
        </p>"""),
    ]
    for old, new in replacements:
        if old in text:
            text = text.replace(old, new, 1)
            changes += 1

    jump_back = catalog.get("user.jump_back_to_top", "⬆️ Jump Back to Top")
    for pat in (
        r">Jump Btn Id Jump One[^<]*</button>",
        r">Jump Btn Id Jump Two[^<]*</button>",
        r">Jump Btn Id Jump Three[^<]*</button>",
    ):
        text, n = re.subn(pat, f">{jump_back}</button>", text)
        changes += n

    nav_replacements = [
        ("Jump Btn Onclick Smoothjumpto Tracks Section", catalog.get("user.jump_tracks", "📼 Tracks")),
        ("Jump Btn Onclick Smoothjumpto Trackblocks Section", catalog.get("user.jump_trackblocks", "🧊 TrackBlocks")),
        ("Jump Btn Onclick Smoothjumpto Followers Section", catalog.get("user.jump_followers", "👥 Followers")),
    ]
    for old, new in nav_replacements:
        if old in text:
            text = text.replace(old, new)
            changes += 1

    if "<h3></h3>" in text and "trackblocks-section" in text:
        track_ix = catalog.get("user.track_interactions", "📊 Track-Interactions")
        text = text.replace(
            "<h3></h3>",
            f'<h3 style="color: #f9f871 !important; font-weight: bolder !important;">{track_ix}</h3>',
            1,
        )
        changes += 1

    title = catalog.get("user.user_resources", "🪙 User Resources")
    text, n = re.subn(
        r'(<div class="resource-tracker-header">\s*<h3[^>]*>)(.*?)(</h3>)',
        lambda m: m.group(1) + title + m.group(3)
        if "User Resources" in m.group(2) or inner_is_corrupt_literal(normalize_button_inner(m.group(2)))
        else m.group(0),
        text,
        count=1,
        flags=re.S | re.I,
    )
    changes += n
    return text, changes


def fix_user_blockchain(text: str, catalog: dict[str, str]) -> tuple[str, int]:
    if "userchain-headline" not in text:
        return text, 0
    changes = 0
    if ">Userchain Headline</h1>" in text:
        text = text.replace(">Userchain Headline</h1>", ">{{ title }}</h1>", 1)
        changes += 1
    trust_err = "<p class=\"userchain-trust-error muted\">Userchain Trust Error Muted</p>"
    if trust_err in text:
        text = text.replace(
            trust_err,
            '<p class="userchain-trust-error muted">{{ trust_build_error }}</p>',
            1,
        )
        text = text.replace(
            trust_err,
            '<p class="userchain-trust-error muted">{{ trust_profile.persist_note }}</p>',
            1,
        )
        changes += 1
    if ">Userchain Trust Formula Muted</p>" in text:
        text = text.replace(
            ">Userchain Trust Formula Muted</p>",
            ">{{ trust_profile.trust.formula }}</p>",
            1,
        )
        changes += 1
    history = catalog.get("user_blockchain.trustledger_blocks", "TrustLedger blocks")
    if ">Userchain Trust History Head</h3>" in text:
        text = text.replace(">Userchain Trust History Head</h3>", f">{history}</h3>", 1)
        changes += 1
    unavailable = catalog.get(
        "user_blockchain.trust_profile_is_loading_or_unavailable_for_this_user",
        "Trust profile is loading or unavailable for this user.",
    )
    no_active = catalog.get("user_blockchain.no_active_chunk_trackers", "No active chunk trackers.")
    no_passive = catalog.get("user_blockchain.no_passive_chunk_trackers", "No passive chunk trackers.")
    if '{% if tb.triad_roles %}\n      <p class="muted">Muted</p>' in text:
        text = text.replace(
            '{% if tb.triad_roles %}\n      <p class="muted">Muted</p>',
            '{% if tb.triad_roles %}\n      <p class="muted">{{ tb.triad_roles | join(\', \') }}</p>',
            1,
        )
        changes += 1
    if '{% else %}\n  <p class="muted">Muted</p>' in text:
        text = text.replace(
            '{% else %}\n  <p class="muted">Muted</p>',
            '{% else %}\n  <p class="muted">' + unavailable + '</p>',
            1,
        )
        changes += 1
    text, n = re.subn(
        r'(<div class="userchain-progress-card active-role">[\s\S]*?{% else %}\s*)<p class="muted">Muted</p>',
        rf"\1<p class=\"muted\">{no_active}</p>",
        text,
        count=1,
    )
    changes += n
    text, n = re.subn(
        r'(<div class="userchain-progress-card passive-role">[\s\S]*?{% else %}\s*)<p class="muted">Muted</p>',
        rf"\1<p class=\"muted\">{no_passive}</p>",
        text,
        count=1,
    )
    changes += n
    return text, changes


def root_reference_for(rel: Path) -> Path | None:
    alias = ROOT_TEMPLATE_ALIASES.get(rel.name)
    if alias:
        candidate = ROOT / alias
        if candidate.is_file():
            return candidate
    for candidate in (ROOT / rel.as_posix(), ROOT / rel.name):
        if candidate.is_file():
            return candidate
    return None


def restore_file(path: Path, catalog: dict[str, str], dry_run: bool) -> int:
    rel = path.relative_to(TEMPLATES)
    original = path.read_text(encoding="utf-8", errors="replace")
    text = original
    total = 0

    root_copy = root_reference_for(rel)
    root_text = ""
    if root_copy:
        root_text = root_copy.read_text(encoding="utf-8", errors="replace")
        text, n = sync_lines_from_root(path, root_copy)
        total += n
        text, n = sync_buttons_from_root(text, root_copy)
        total += n
        text, n = sync_submit_buttons_from_root(text, root_copy)
        total += n
        text, n = sync_submit_buttons_sequential(text, root_text)
        total += n
        text, n = sync_sequential_tag_inners_from_root(text, root_text)
        total += n

    text, n = fix_submit_buttons_for_file(text, rel, root_text)
    total += n

    # Overlay buttons share ids across pages; user.html has canonical labels.
    overlay_root = ROOT / "user.html"
    if overlay_root.is_file() and rel.name in {
        "track.html",
        "tracks.html",
        "library.html",
        "favourite_recordings.html",
        "user.html",
    }:
        text, n = sync_buttons_from_root(text, overlay_root)
        total += n

    text, n = apply_button_id_fallbacks(text)
    total += n

    for old, new in MISC_EXACT:
        if new is None:
            continue
        if old in text:
            text = text.replace(old, new)
            total += 1

    steps = [
        fix_cash_title,
        lambda t: fix_section_h2(t, rel.name),
        fix_chart_headings,
        fix_btnbtn_success,
        fix_standalone_btnbtn,
        lambda t: fix_white_paragraphs(t, catalog),
        fix_send_gift,
        fix_duplicate_class,
        lambda t: sync_tier_titles_from_root(t, rel),
        lambda t: fix_dashboard_misc(t, catalog),
        fix_trading_subtitles,
        lambda t: fix_advertising_create_labels(t, catalog),
        lambda t: fix_artists_heading(t, catalog),
        lambda t: fix_analytics_headings(t, catalog),
        lambda t: fix_analytics_charts_page(t, catalog),
        lambda t: fix_top_chainers_heading(t, catalog),
        lambda t: fix_upload_track_card_title(t, catalog),
        fix_submit_id_fallbacks,
        fix_advertising_card_title,
        fix_aia_placeholders,
        lambda t: fix_musicchainithree(t, catalog),
        fix_stream_page,
        fix_stream_aia_placeholders,
        fix_in_depth_score_board,
        fix_test_pilot_page,
        fix_shop_bundles,
        fix_resource_class_slug_headings,
        fix_bootstrap_class_slug_text,
        fix_musicchain_user_page,
        fix_gift_page_headings,
        fix_playlists_buttons,
        fix_overlay_control_buttons,
        lambda t: fix_user_profile(t, catalog),
        lambda t: fix_user_blockchain(t, catalog),
        lambda t: fix_page_headlines(t, catalog),
        lambda t: fix_library_resource_panel(t, catalog),
    ]
    for step in steps:
        text, n = step(text)
        total += n

    if text != original and not dry_run:
        path.write_text(text, encoding="utf-8")
    return total


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--file", type=str, help="Single template under templates/")
    args = parser.parse_args()

    catalog = load_catalog()
    paths = [TEMPLATES / args.file] if args.file else sorted(TEMPLATES.rglob("*.html"))
    changed_files = 0
    total_edits = 0

    for path in paths:
        if not path.is_file():
            print(f"missing: {path}", file=sys.stderr)
            continue
        n = restore_file(path, catalog, args.dry_run)
        if n:
            changed_files += 1
            total_edits += n
            rel = path.relative_to(ROOT)
            mode = "would fix" if args.dry_run else "fixed"
            print(f"{mode} {rel}: {n} repair(s)")

    print(f"\n{'would update' if args.dry_run else 'updated'} {changed_files} file(s), {total_edits} repair(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
