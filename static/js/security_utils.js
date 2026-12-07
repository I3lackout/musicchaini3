/**
 * Shared HTML escaping for user-controlled strings rendered in the DOM.
 * Loaded from base.html before page-specific scripts.
 */
(function () {
    function escapeHtml(value) {
        return String(value ?? '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    window.escapeHtml = escapeHtml;
    window.McSecurity = window.McSecurity || {};
    window.McSecurity.escapeHtml = escapeHtml;
})();
