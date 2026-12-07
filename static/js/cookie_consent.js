/**
 * MusicChain cookie consent — banner, modal, localStorage + backend sync.
 */
(function () {
    const STORAGE_KEY = "mc_cookie_prefs";
    const LEGACY_KEY = "cookiePrefs";

    function csrfToken() {
        return document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") || "";
    }

    function parseStored(raw) {
        if (!raw) return null;
        try {
            return JSON.parse(raw);
        } catch {
            return null;
        }
    }

    function normalizePrefs(data) {
        data = data || {};
        return {
            essential: true,
            functional: Boolean(data.functional),
            analytics: Boolean(data.analytics),
            social: Boolean(data.social),
            consent_at: data.consent_at || new Date().toISOString(),
            version: data.version || 1,
        };
    }

    function readLocalPrefs() {
        return (
            parseStored(localStorage.getItem(STORAGE_KEY)) ||
            parseStored(localStorage.getItem(LEGACY_KEY))
        );
    }

    function writeLocalPrefs(prefs) {
        const normalized = normalizePrefs(prefs);
        localStorage.setItem(STORAGE_KEY, JSON.stringify(normalized));
        localStorage.removeItem(LEGACY_KEY);
        return normalized;
    }

    function dispatchConsent(prefs) {
        window.MCCookieConsent = window.MCCookieConsent || {};
        window.MCCookieConsent.prefs = prefs;
        document.dispatchEvent(
            new CustomEvent("mc:cookie-consent", { detail: { preferences: prefs } })
        );
    }

    async function saveBackend(prefs) {
        try {
            const response = await fetch("/save-cookie-prefs", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrfToken(),
                },
                body: JSON.stringify(prefs),
                credentials: "include",
            });
            if (!response.ok) {
                console.warn("Cookie prefs backend save failed", response.status);
            }
        } catch (err) {
            console.warn("Could not save cookie prefs to backend", err);
        }
    }

    async function loadBackendPrefs() {
        try {
            const response = await fetch("/cookies/get", { credentials: "include" });
            if (!response.ok) return null;
            return await response.json();
        } catch {
            return null;
        }
    }

    function applyToForm(prefs) {
        const functional = document.getElementById("functional");
        const analytics = document.getElementById("analytics");
        const social = document.getElementById("social");
        if (functional) functional.checked = Boolean(prefs.functional);
        if (analytics) analytics.checked = Boolean(prefs.analytics);
        if (social) social.checked = Boolean(prefs.social);
    }

    function readFromForm() {
        return normalizePrefs({
            functional: document.getElementById("functional")?.checked,
            analytics: document.getElementById("analytics")?.checked,
            social: document.getElementById("social")?.checked,
        });
    }

    function setVisible(el, show) {
        if (!el) return;
        el.hidden = !show;
        const blockIds = new Set([
            "cookie-consent-banner",
            "cookie-settings",
            "cookie-consent-backdrop",
        ]);
        if (blockIds.has(el.id)) {
            el.style.display = show ? "block" : "none";
        }
        if (el.id === "cookie-settings" || el.id === "cookie-consent-backdrop") {
            el.setAttribute("aria-hidden", show ? "false" : "true");
        }
    }

    function hasStoredConsent(prefs) {
        return Boolean(prefs && prefs.consent_at);
    }

    window.MCCookieConsent = {
        getPrefs() {
            return normalizePrefs(readLocalPrefs() || {});
        },
        hasConsent(category) {
            const prefs = readLocalPrefs();
            if (!hasStoredConsent(prefs)) return category === "essential";
            if (category === "essential") return true;
            return Boolean(prefs[category]);
        },
        openSettings() {
            const settings = document.getElementById("cookie-settings");
            const backdrop = document.getElementById("cookie-consent-backdrop");
            setVisible(backdrop, true);
            setVisible(settings, true);
        },
        savePrefs(prefs) {
            const normalized = writeLocalPrefs(prefs);
            dispatchConsent(normalized);
            saveBackend(normalized);
            return normalized;
        },
    };

    document.addEventListener("DOMContentLoaded", async function () {
        const banner = document.getElementById("cookie-consent-banner");
        const settings = document.getElementById("cookie-settings");
        const backdrop = document.getElementById("cookie-consent-backdrop");
        const acceptAllBtn = document.getElementById("accept-all");
        const rejectBtn = document.getElementById("reject-non-essential");
        const manageBtn = document.getElementById("manage-cookies");
        const saveBtn = document.getElementById("save-cookies");
        const closeBtn = document.getElementById("close-settings");

        if (!banner || !settings) return;

        let prefs = readLocalPrefs();
        if (!hasStoredConsent(prefs)) {
            const remote = await loadBackendPrefs();
            if (remote && remote.consent_at) {
                prefs = writeLocalPrefs(remote);
            }
        }

        if (hasStoredConsent(prefs)) {
            applyToForm(prefs);
            dispatchConsent(normalizePrefs(prefs));
            setVisible(banner, false);
        } else {
            setVisible(banner, true);
        }

        function closeModal() {
            setVisible(settings, false);
            setVisible(backdrop, false);
        }

        function commitPrefs(nextPrefs) {
            const normalized = window.MCCookieConsent.savePrefs(nextPrefs);
            applyToForm(normalized);
            closeModal();
            setVisible(banner, false);
        }

        acceptAllBtn?.addEventListener("click", () => {
            commitPrefs({ functional: true, analytics: true, social: true });
        });

        rejectBtn?.addEventListener("click", () => {
            commitPrefs({ functional: false, analytics: false, social: false });
        });

        manageBtn?.addEventListener("click", () => {
            window.MCCookieConsent.openSettings();
        });

        saveBtn?.addEventListener("click", () => {
            commitPrefs(readFromForm());
        });

        closeBtn?.addEventListener("click", closeModal);
        backdrop?.addEventListener("click", closeModal);

        document.querySelectorAll("[data-open-cookie-settings]").forEach((el) => {
            el.addEventListener("click", (e) => {
                e.preventDefault();
                window.MCCookieConsent.openSettings();
            });
        });

        const params = new URLSearchParams(window.location.search);
        if (params.get("manage") === "1") {
            window.MCCookieConsent.openSettings();
        }
    });
})();
