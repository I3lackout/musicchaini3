/**
 * KI-IX search — allowed routes (sidebar button visible everywhere; overlay only here).
 * Loaded on all pages before sidebar_kai_integration.js.
 */
(function () {
    const KI_SEARCH_ALLOWED_PREFIXES = [
        '/musicchain',
        '/stream',
        '/library',
        '/live_session',
        '/advertising',
        '/trading_market',
        '/trading-market',
        '/trading/trading-market',
        '/trading/market',
        '/I3lockchain_view',
        '/I3lockchain',
    ];

    function isKiSearchAllowedPage(path) {
        const p = path || window.location.pathname;
        return KI_SEARCH_ALLOWED_PREFIXES.some(
            (prefix) => p === prefix || p.startsWith(prefix + '/')
        );
    }

    function showKiSearchUnavailableHint() {
        const msg =
            'KI-IX search opens on MusicChain, Stream, Library, Live, Advertising, Trading Market, or I3lockchain-View.';
        if (typeof window.KAI_TOAST === 'function') {
            window.KAI_TOAST(msg, 'info');
            return;
        }
        if (window.SidebarKAIIntegration && typeof window.SidebarKAIIntegration.showNotification === 'function') {
            window.SidebarKAIIntegration.showNotification(msg, 'info');
            return;
        }
        window.alert(msg);
    }

    window.KI_SEARCH_ALLOWED_PREFIXES = KI_SEARCH_ALLOWED_PREFIXES;
    window.isKiSearchAllowedPage = isKiSearchAllowedPage;
    window.showKiSearchUnavailableHint = showKiSearchUnavailableHint;
})();
