// Live Session View Initialization
// Initialize Live Session when DOM is loaded

// Set user data (will be overridden by template if available)
window.currentUserId = window.currentUserId || 'anonymous';
window.currentUsername = window.currentUsername || 'Anonymous';

document.addEventListener('DOMContentLoaded', function() {
    // Initialize the live session view
    if (typeof LiveSessionView !== 'undefined') {
        new LiveSessionView();
    }
});
