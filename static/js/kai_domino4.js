// KAI DOMINO #4: KI-District Engine
(function() {
    'use strict';
    
    // Cache DOM elements
    const toggle = document.getElementById('kai4-toggle');
    const panel = document.getElementById('kai4-panel');
    const queryInput = document.getElementById('kai4-query');
    const goButton = document.getElementById('kai4-go');
    const chips = document.querySelectorAll('.kai4-chip');
    
    // Target URLs for each chip
    const targetUrls = {
        'stream': '/stream',
        'library': '/library',
        'live': '/live_session',
        'ads': '/advertising',
        'feed': '/feed',
        'trading': '/trading-market'
    };
    
    // State
    let isPanelOpen = false;
    let activeChip = 'stream';
    
    // Initialize
    function init() {
        if (!toggle || !panel) return;
        
        // Event listeners
        toggle.addEventListener('click', togglePanel);
        goButton.addEventListener('click', handleSearch);
        queryInput.addEventListener('keydown', handleKeyDown);
        
        // Chip selection
        chips.forEach(chip => {
            chip.addEventListener('click', () => selectChip(chip));
        });
        
        // Close panel when clicking outside
        document.addEventListener('click', handleOutsideClick);
        
        // Keyboard accessibility
        toggle.addEventListener('keydown', handleToggleKeyDown);
        panel.addEventListener('keydown', handlePanelKeyDown);
    }
    
    // Toggle panel open/close
    function togglePanel() {
        isPanelOpen = !isPanelOpen;
        updatePanelState();
    }
    
    function updatePanelState() {
        const isVisible = isPanelOpen;
        panel.hidden = !isVisible;
        toggle.setAttribute('aria-expanded', isVisible.toString());
        
        if (isVisible) {
            queryInput.focus();
        }
    }
    
    // Handle search
    function handleSearch() {
        const query = queryInput.value.trim();
        if (!query) return;
        
        const parsedQuery = parseQuery(query);
        const targetUrl = targetUrls[activeChip];
        const searchUrl = buildSearchUrl(targetUrl, parsedQuery);
        
        // Navigate to search URL
        window.location.href = searchUrl;
    }
    
    // Parse KAI DOMINO query syntax
    function parseQuery(query) {
        const result = {
            user: null,
            tag: null,
            slug: null,
            q: null
        };
        
        // Check for @user
        const userMatch = query.match(/^@(\w+)/);
        if (userMatch) {
            result.user = userMatch[1];
            return result;
        }
        
        // Check for #tag
        const tagMatch = query.match(/^#(\w+)/);
        if (tagMatch) {
            result.tag = tagMatch[1];
            return result;
        }
        
        // Check for slug (simple heuristic - no spaces, contains hyphens)
        if (query.includes('-') && !query.includes(' ')) {
            result.slug = query;
            return result;
        }
        
        // Free text search
        result.q = query;
        return result;
    }
    
    // Build search URL with query parameters
    function buildSearchUrl(baseUrl, parsedQuery) {
        const url = new URL(baseUrl, window.location.origin);
        const params = new URLSearchParams();
        
        if (parsedQuery.user) {
            params.set('user', parsedQuery.user);
        }
        if (parsedQuery.tag) {
            params.set('tag', parsedQuery.tag);
        }
        if (parsedQuery.slug) {
            params.set('slug', parsedQuery.slug);
        }
        if (parsedQuery.q) {
            params.set('q', parsedQuery.q);
        }
        
        // Add query string to URL
        const queryString = params.toString();
        if (queryString) {
            return `${baseUrl}?${queryString}`;
        }
        
        return baseUrl;
    }
    
    // Handle keyboard events
    function handleKeyDown(e) {
        if (e.key === 'Enter') {
            handleSearch();
        } else if (e.key === 'Escape') {
            closePanel();
        }
    }
    
    function handleToggleKeyDown(e) {
        if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            togglePanel();
        } else if (e.key === 'Escape' && isPanelOpen) {
            closePanel();
        }
    }
    
    function handlePanelKeyDown(e) {
        if (e.key === 'Escape') {
            e.preventDefault();
            closePanel();
        }
    }
    
    // Handle outside click
    function handleOutsideClick(e) {
        if (!isPanelOpen) return;
        
        const isClickInside = panel.contains(e.target) || toggle.contains(e.target);
        if (!isClickInside) {
            closePanel();
        }
    }
    
    // Close panel
    function closePanel() {
        isPanelOpen = false;
        updatePanelState();
    }
    
    // Chip selection
    function selectChip(chip) {
        // Remove active class from all chips
        chips.forEach(c => c.classList.remove('is-active'));
        
        // Add active class to selected chip
        chip.classList.add('is-active');
        
        // Update active chip
        activeChip = chip.getAttribute('data-target');
        
        // Focus input for better UX
        queryInput.focus();
    }
    
    // Initialize when DOM is ready
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
