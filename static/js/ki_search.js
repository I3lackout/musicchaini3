// Multi-KI IX Search Engine
// Unified search registry for MusicChain modules

class KISearchEngine {
    constructor() {
        this.index = [];
        this.isLoaded = false;
        this.isLoading = false;
        this.overlay = null;
        this.searchInput = null;
        this.resultsContainer = null;
        this.lastQuery = '';
        this.searchTimeout = null;
        
        this.init();
    }

    async init() {
        console.log('🔍 Initializing KI Search Engine...');
        
        // Create overlay UI
        this.createOverlay();
        
        // Setup keyboard shortcuts
        this.setupKeyboardShortcuts();
        
        // Load initial index
        await this.loadIndex();
        
        console.log('✅ KI Search Engine ready');
    }

    createOverlay() {
        // Create main overlay container
        this.overlay = document.createElement('div');
        this.overlay.id = 'ki-search-overlay';
        this.overlay.className = 'ki-search-overlay';
        this.overlay.innerHTML = `
            <div class="ki-search-modal">
                <div class="ki-search-header">
                    <div class="ki-search-title">
                        <span class="ki-search-icon">🔍</span>
                        Multi-KI IX Search
                    </div>
                    <button class="ki-search-close" onclick="kiSearch.close()">×</button>
                </div>
                <div class="ki-search-body">
                    <input 
                        type="text" 
                        class="ki-search-input" 
                        placeholder="Search tracks, IX events, artists... (Ctrl+Space)"
                        autocomplete="off"
                    />
                    <div class="ki-search-filters">
                        <button class="ki-filter-btn active" data-source="">All</button>
                        <button class="ki-filter-btn" data-source="stream">Stream</button>
                        <button class="ki-filter-btn" data-source="library">Library</button>
                        <button class="ki-filter-btn" data-source="live">Live</button>
                        <button class="ki-filter-btn" data-source="advertising">Ads</button>
                        <button class="ki-filter-btn" data-source="trading">Trading</button>
                        <button class="ki-filter-btn" data-source="blockchain">Blockchain</button>
                    </div>
                    <div class="ki-search-results"></div>
                </div>
            </div>
        `;
        
        // Add to page
        document.body.appendChild(this.overlay);
        
        // Get references
        this.searchInput = this.overlay.querySelector('.ki-search-input');
        this.resultsContainer = this.overlay.querySelector('.ki-search-results');
        
        // Setup event listeners
        this.setupEventListeners();
    }

    setupEventListeners() {
        // Search input
        this.searchInput.addEventListener('input', (e) => {
            clearTimeout(this.searchTimeout);
            this.searchTimeout = setTimeout(() => {
                this.performSearch(e.target.value);
            }, 300);
        });

        // Filter buttons
        this.overlay.querySelectorAll('.ki-filter-btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                // Update active state
                this.overlay.querySelectorAll('.ki-filter-btn').forEach(b => b.classList.remove('active'));
                e.target.classList.add('active');
                
                // Re-run search with filter
                this.performSearch(this.searchInput.value, e.target.dataset.source);
            });
        });

        // Close on overlay click
        this.overlay.addEventListener('click', (e) => {
            if (e.target === this.overlay) {
                this.close();
            }
        });

        // Keyboard navigation
        this.searchInput.addEventListener('keydown', (e) => {
            if (e.key === 'Escape') {
                this.close();
            }
        });
    }

    setupKeyboardShortcuts() {
        document.addEventListener('keydown', (e) => {
            // Ctrl+Space or Cmd+Space to open
            if ((e.ctrlKey || e.metaKey) && e.code === 'Space') {
                e.preventDefault();
                this.toggle();
            }
        });
    }

    async loadIndex() {
        if (this.isLoading || this.isLoaded) return;
        
        this.isLoading = true;
        console.log('📥 Loading KI Index...');
        
        try {
            const modules = ['stream', 'library', 'live', 'advertising', 'feed', 'trading', 'blockchain'];
            
            for (const module of modules) {
                try {
                    const response = await fetch(`/api/ki-index/${module}`);
                    if (response.ok) {
                        const data = await response.json();
                        this.index.push(...data);
                        console.log(`✅ Loaded ${data.length} items from ${module}`);
                    }
                } catch (error) {
                    console.warn(`⚠️ Failed to load ${module}:`, error);
                }
            }
            
            this.isLoaded = true;
            console.log(`🎯 KI Index loaded: ${this.index.length} total items`);
            
        } catch (error) {
            console.error('❌ Failed to load KI Index:', error);
        } finally {
            this.isLoading = false;
        }
    }

    async performSearch(query, sourceFilter = '') {
        if (!query.trim()) {
            this.renderResults({});
            return;
        }

        // Show loading state
        this.resultsContainer.innerHTML = '<div class="ki-search-loading">🔍 Searching...</div>';

        try {
            const params = new URLSearchParams({
                q: query,
                ...(sourceFilter && { source: sourceFilter })
            });

            const response = await fetch(`/api/ki-search?${params}`);
            const data = await response.json();
            
            if (data.error) {
                throw new Error(data.error);
            }

            this.renderResults(data.results || {});
            
        } catch (error) {
            console.error('Search error:', error);
            this.resultsContainer.innerHTML = `
                <div class="ki-search-error">
                    ❌ Search failed: ${error.message}
                </div>
            `;
        }
    }

    renderResults(groupedResults) {
        if (!Object.keys(groupedResults).length) {
            this.resultsContainer.innerHTML = `
                <div class="ki-search-empty">
                    📭 No results found
                </div>
            `;
            return;
        }

        let html = '';
        
        // Define source display info
        const sourceInfo = {
            stream: { name: 'Stream', icon: '🎵', color: '#00ff88' },
            library: { name: 'Library', icon: '📚', color: '#00aaff' },
            live: { name: 'Live Sessions', icon: '🔴', color: '#ff4444' },
            advertising: { name: 'Advertising', icon: '📢', color: '#ffaa00' },
            feed: { name: 'Feed', icon: '📰', color: '#aa00ff' },
            trading: { name: 'Trading Market', icon: '💎', color: '#ff00aa' },
            blockchain: { name: 'Blockchain', icon: '⛓️', color: '#00ffaa' }
        };

        // Render each source group
        for (const [source, items] of Object.entries(groupedResults)) {
            const info = sourceInfo[source] || { name: source, icon: '📄', color: '#888' };
            
            html += `
                <div class="ki-search-group">
                    <div class="ki-search-group-header" style="border-left: 3px solid ${info.color}">
                        <span class="ki-search-group-icon">${info.icon}</span>
                        <span class="ki-search-group-name">${info.name}</span>
                        <span class="ki-search-group-count">${items.length}</span>
                    </div>
                    <div class="ki-search-group-items">
            `;
            
            // Render items (limit to 10 per group for performance)
            items.slice(0, 10).forEach(item => {
                html += this.renderResultItem(item, info);
            });
            
            html += `
                    </div>
                </div>
            `;
        }

        this.resultsContainer.innerHTML = html;
    }

    renderResultItem(item, sourceInfo) {
        const meta = item.meta || {};
        const ixData = this.renderIXData(meta);
        
        return `
            <div class="ki-search-item" onclick="kiSearch.navigateTo('${item.route}')">
                <div class="ki-search-item-main">
                    <div class="ki-search-item-title">${item.title}</div>
                    <div class="ki-search-item-subtitle">${item.subtitle}</div>
                    <div class="ki-search-item-description">${item.description}</div>
                </div>
                ${ixData}
            </div>
        `;
    }

    renderIXData(meta) {
        if (!meta.ix_id && meta.mccc === undefined) {
            return '';
        }

        return `
            <div class="ki-search-ix-data">
                ${meta.tier ? `<span class="ki-tier ki-tier-${meta.tier.toLowerCase()}">${meta.tier}</span>` : ''}
                ${meta.mccc !== undefined ? `<span class="ki-mccc">💎 ${meta.mccc.toFixed(6)}</span>` : ''}
                ${meta.fuel !== undefined ? `<span class="ki-fuel">⛽ ${meta.fuel.toFixed(6)}</span>` : ''}
                ${meta.gas !== undefined ? `<span class="ki-gas">🛢️ ${meta.gas.toFixed(6)}</span>` : ''}
            </div>
        `;
    }

    navigateTo(route) {
        window.location.href = route;
    }

    open() {
        this.overlay.classList.add('ki-search-open');
        this.searchInput.focus();
        this.searchInput.select();
    }

    close() {
        this.overlay.classList.remove('ki-search-open');
        this.searchInput.value = '';
        this.resultsContainer.innerHTML = '';
    }

    toggle() {
        if (this.overlay.classList.contains('ki-search-open')) {
            this.close();
        } else {
            this.open();
        }
    }
}

// Initialize when DOM is ready
let kiSearch;

document.addEventListener('DOMContentLoaded', () => {
    kiSearch = new KISearchEngine();
});

// Export for global access
window.kiSearch = kiSearch;
