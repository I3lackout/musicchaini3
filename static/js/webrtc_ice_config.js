/**
 * Shared WebRTC ICE/TURN config for live sessions.
 * Reads <meta name="webrtc-ice-config"> from the page, or fetches /api/live_session/ice-config.
 */
(function (global) {
    const FALLBACK = {
        iceTransportPolicy: "all",
        bundlePolicy: "max-bundle",
        rtcpMuxPolicy: "require",
        iceServers: [
            { urls: "stun:stun.l.google.com:19302" },
            { urls: "stun:stun1.l.google.com:19302" },
            {
                urls: [
                    "turn:openrelay.metered.ca:80",
                    "turn:openrelay.metered.ca:443",
                    "turn:openrelay.metered.ca:443?transport=tcp",
                    "turns:openrelay.metered.ca:443?transport=tcp",
                ],
                username: "openrelayproject",
                credential: "openrelayproject",
            },
        ],
    };

    let cached = null;
    let fetchPromise = null;

    function parseConfigText(raw) {
        if (raw === null || raw === undefined) return null;
        if (typeof raw === "object") return raw;

        const text = String(raw).trim();
        if (!text) return null;

        try {
            return JSON.parse(text);
        } catch (e) {
            console.warn("[ICE] Invalid webrtc-ice-config payload", e);
            // Try a tolerant fallback for Python-style dicts (single quotes, True/None)
            try {
                let normalized = text;
                if (normalized.startsWith("{") && normalized.indexOf("'") !== -1) {
                    normalized = normalized
                        .replace(/None/g, "null")
                        .replace(/True/g, "true")
                        .replace(/False/g, "false");
                    normalized = normalized.replace(/'/g, '"');
                    return JSON.parse(normalized);
                }
            } catch (err2) {
                console.warn("[ICE] Fallback parse failed", err2);
            }
            return null;
        }
    }

    function readMetaConfig() {
        if (typeof document === "undefined") return null;

        const scriptTag = document.getElementById("webrtc-ice-config-data");
        const meta = document.querySelector('meta[name="webrtc-ice-config"]');
        const candidates = [scriptTag?.textContent, meta?.content];

        for (const candidate of candidates) {
            const parsed = parseConfigText(candidate);
            if (parsed) {
                return parsed;
            }
        }

        return null;
    }

    function normalize(config) {
        if (!config || !Array.isArray(config.iceServers)) return { ...FALLBACK };
        return {
            iceTransportPolicy: config.iceTransportPolicy || "all",
            bundlePolicy: config.bundlePolicy || "max-bundle",
            rtcpMuxPolicy: config.rtcpMuxPolicy || "require",
            iceServers: config.iceServers,
        };
    }

    function getSync() {
        if (cached) return cached;
        const parsed = readMetaConfig();
        cached = normalize(parsed) || { ...FALLBACK };
        if (typeof console !== "undefined") {
            console.log("[ICE] Config loaded", JSON.stringify(cached, null, 2));
        }
        return cached;
    }

    function buildPeerConfig(overrides) {
        const base = getSync();
        const forceRelay =
            (typeof global !== "undefined" && global.WEBRTC_FORCE_RELAY === true) ||
            (typeof localStorage !== "undefined" && localStorage.getItem("WEBRTC_FORCE_RELAY") === "1");
        const cfg = {
            ...base,
            ...(overrides || {}),
        };
        if (forceRelay) cfg.iceTransportPolicy = "relay";
        return cfg;
    }

    async function loadAsync() {
        if (cached) return cached;
        if (fetchPromise) return fetchPromise;

        const meta = readMetaConfig();
        if (meta) {
            cached = normalize(meta);
            return cached;
        }

        fetchPromise = fetch("/api/live_session/ice-config", { credentials: "same-origin" })
            .then((r) => (r.ok ? r.json() : null))
            .then((data) => {
                cached = normalize(data) || { ...FALLBACK };
                return cached;
            })
            .catch((err) => {
                console.warn("[ICE] fetch failed, using fallback", err);
                cached = { ...FALLBACK };
                return cached;
            })
            .finally(() => {
                fetchPromise = null;
            });

        return fetchPromise;
    }

    global.MusicChainIceConfig = {
        getSync,
        loadAsync,
        buildPeerConfig,
        parseConfigText,
        FALLBACK,
    };
})(typeof window !== "undefined" ? window : globalThis);
