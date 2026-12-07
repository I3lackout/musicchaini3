/**
 * Shared CSRF helpers — periodic refresh, meta-tag sync, fetch wrapper with retry.
 * Loaded from base.html before page-specific scripts (library.js, base.js, etc.).
 */
(function () {
    const REFRESH_INTERVAL_MS = 10 * 60 * 1000;
    const REFRESH_URLS = ['/refresh-csrf', '/get-csrf-token'];

    function getMetaEl() {
        return document.querySelector('meta[name="csrf-token"]');
    }

    function applyToken(token) {
        if (!token) return;
        const meta = getMetaEl();
        if (meta) meta.setAttribute('content', token);
        const hidden = document.querySelector('input[name="csrf_token"]');
        if (hidden) hidden.value = token;
    }

    function isCsrfError(status, data) {
        if (status !== 400) return false;
        const msg = String(data?.message || data?.error || '').toLowerCase();
        return msg.includes('csrf');
    }

    async function refreshCsrfToken() {
        for (const url of REFRESH_URLS) {
            try {
                const res = await fetch(url, { credentials: 'same-origin' });
                if (!res.ok) continue;
                const data = await res.json();
                if (data?.csrf_token) {
                    applyToken(data.csrf_token);
                    return data.csrf_token;
                }
            } catch (err) {
                console.warn('[CSRF] refresh failed for', url, err);
            }
        }
        return getMetaEl()?.getAttribute('content') || '';
    }

    async function getCsrfToken() {
        const cached = getMetaEl()?.getAttribute('content');
        if (cached) return cached;
        return refreshCsrfToken();
    }

    async function csrfFetch(url, options = {}, retried = false) {
        const token = await getCsrfToken();
        const headers = {
            ...(options.headers || {}),
            'X-CSRFToken': token,
        };
        if (!headers['Content-Type'] && options.body && typeof options.body === 'string') {
            headers['Content-Type'] = 'application/json';
        }

        const res = await fetch(url, {
            ...options,
            credentials: options.credentials || 'same-origin',
            headers,
        });

        let data;
        try {
            data = await res.json();
        } catch {
            if (!res.ok) {
                const err = new Error(`Request failed (${res.status})`);
                err.status = res.status;
                throw err;
            }
            throw new Error('Expected JSON response');
        }

        if (!res.ok) {
            if (!retried && isCsrfError(res.status, data)) {
                await refreshCsrfToken();
                return csrfFetch(url, options, true);
            }
            const err = new Error(data?.message || data?.error || `Request failed (${res.status})`);
            err.status = res.status;
            err.data = data;
            err.csrf = isCsrfError(res.status, data);
            throw err;
        }

        return data;
    }

    function showCsrfToast(message) {
        const text = message || 'Session token expired. Please try again.';
        if (typeof window.KAI_TOAST === 'function') {
            window.KAI_TOAST(text);
        } else {
            console.error(text);
        }
    }

    function startCsrfAutoRefresh(intervalMs = REFRESH_INTERVAL_MS) {
        if (window._mcCsrfRefreshInterval) return;
        refreshCsrfToken().catch(() => {});
        window._mcCsrfRefreshInterval = setInterval(() => {
            refreshCsrfToken().catch(() => {});
        }, intervalMs);
    }

    window.MCCsrf = {
        applyToken,
        refreshCsrfToken,
        getCsrfToken,
        csrfFetch,
        isCsrfError,
        showCsrfToast,
        startCsrfAutoRefresh,
    };

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => startCsrfAutoRefresh());
    } else {
        startCsrfAutoRefresh();
    }
})();
