// MusicChain Debug Simple - Placeholder
// This file was missing and causing 404 errors
console.log("🎵 mc_debug_simple.js loaded (placeholder)");

// Simple debug utilities
const MCDebugSimple = {
    log: function(message, data) {
        console.log(`[MC Debug] ${message}`, data || '');
    },
    
    error: function(message, error) {
        console.error(`[MC Error] ${message}`, error || '');
    },
    
    warn: function(message, data) {
        console.warn(`[MC Warn] ${message}`, data || '');
    }
};

// Export for use in other modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = MCDebugSimple;
} else {
    window.MCDebugSimple = MCDebugSimple;
}
