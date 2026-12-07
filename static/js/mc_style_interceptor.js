// MusicChain Style Interceptor
(function() {
    'use strict';
    
    console.log('🎵 MusicChain Style Interceptor initialized');
    
    // Style interceptor for dynamic styling
    const StyleInterceptor = {
        init: function() {
            this.interceptInlineStyles();
            this.setupStyleObserver();
        },
        
        interceptInlineStyles: function() {
            // Handle inline style modifications safely
            const styleElements = document.querySelectorAll('[style]');
            styleElements.forEach(element => {
                if (!element.closest('#mc-mini-player-container, #mc-nextup-overlay') && element.style.display === 'none') {
                    // Safe way to handle hidden elements
                    element.classList.add('mc-hidden');
                    element.removeAttribute('style');
                }
            });
        },
        
        setupStyleObserver: function() {
            // Observe style changes
            const observer = new MutationObserver((mutations) => {
                mutations.forEach((mutation) => {
                    if (mutation.type === 'attributes' && mutation.attributeName === 'style') {
                        this.handleStyleChange(mutation.target);
                    }
                });
            });
            
            observer.observe(document.body, {
                attributes: true,
                attributeFilter: ['style'],
                subtree: true
            });
        },
        
        handleStyleChange: function(element) {
            // Convert inline styles to CSS classes where possible
            const style = element.style;
            const cssText = style.cssText;
            
            if (!element.closest('#mc-mini-player-container, #mc-nextup-overlay') && cssText.includes('display: none')) {
                element.classList.add('mc-hidden');
                element.removeAttribute('style');
            }
        },
        
        // Safe style application
        applyStyle: function(element, styles) {
            Object.keys(styles).forEach(property => {
                element.style.setProperty(property, styles[property]);
            });
        }
    };
    
    // Initialize when DOM is ready
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => StyleInterceptor.init());
    } else {
        StyleInterceptor.init();
    }
    
    // Export for global access
    window.MCStyleInterceptor = StyleInterceptor;
})();
