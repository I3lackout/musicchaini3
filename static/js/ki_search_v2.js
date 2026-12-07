// Multi-KI IX Search Engine v2.0
// Advanced Interaction Intelligence Layer
// Features: Query Parser, Incremental Indexing, Heat Scoring, Anti-Manipulation, Performance Optimization

class KISearchEngine {
    constructor() {
        this.index = new Map(); // uid -> doc
        this.list = []; // materialized array for searching
        this.cursors = { stream: 0, library: 0, live: 0, advertising: 0, feed: 0, trading: 0, blockchain: 0 };
        this.invertedIndex = new Map(); // token -> Set(uids)
        this.riskState = {
            byListener: new Map(),
            byListenerTrack: new Map()
        };
        this.isLoaded = false;
        this.isLoading = false;
        this.overlay = null;
        this.searchInput = null;
        this.resultsContainer = null;
        this.lastQuery = '';
        this.searchTimeout = null;
        this.pollingInterval = null;
        
        // Performance constants
        this.MAX_CANDIDATES = 2000;
        this.MAX_RESULTS = 200;
        this.DEBOUNCE_MS = 120;
        this.POLL_INTERVAL_MS = 2500;
        
        // Heat scoring constants
        this.TAU = 259200; // 3 days in seconds
        this.WR = 0.7; // resource weight
        this.WP = 0.3; // playtime weight

        this.tierWeights = {
            pearl: 0.8,
            iron: 1.0,
            bronze: 1.1,
            silver: 1.2,
            gold: 1.4,
            platinum: 1.6,
            emerald: 1.8,
            diamond: 2.0,
            saphir: 2.2,
            sapphire: 2.2
        };
        
        this.init();
    }

    // ========================================
    // API INDEXING FUNCTIONS
    // ========================================

    async fetchIndex(module) {
        try {
            const res = await fetch(`/api/ki-index/${module}`, { credentials: 'same-origin' });
            if (!res.ok) {
                return { items: [], cursor: 0, deleted: [] };
            }
            const payload = await res.json();
            if (Array.isArray(payload)) {
                return { items: payload, cursor: 0, deleted: [] };
            }
            return payload || { items: [], cursor: 0, deleted: [] };
        } catch (e) {
            console.warn(`⚠️ KI: fetchIndex failed for ${module}:`, e);
            return { items: [], cursor: 0, deleted: [] };
        }
    }
    
    async fetchAllIndexes() {
        console.log('🌐 KI: Fetching indexes from API...');
        
        try {
            const [
                streamRes,
                libraryRes,
                liveRes,
                adsRes,
                tradingRes,
                blockchainRes
            ] = await Promise.all([
                this.fetchIndex('stream'),
                this.fetchIndex('library'),
                this.fetchIndex('live'),
                this.fetchIndex('advertising'),
                this.fetchIndex('trading'),
                this.fetchIndex('blockchain')
            ]);

            const streamDocs = [...streamRes.items || []];
            const libraryDocs = [...libraryRes.items || []];
            const liveDocs = [...liveRes.items || []];
            const adsDocs = [...adsRes.items || []];
            const tradingDocs = [...tradingRes.items || []];
            const blockchainDocs = [...blockchainRes.items || []];

            // Derive "musicchain" + "musicchain-stream" sources from stream IX events
            const derivedMusicchainDocs = streamDocs.map((doc) => {
                const m = doc.meta || {};
                const ix2 = m.ix2 || m.ix_id || '';
                const ix5 = m.ix5 || (ix2 ? `IX5::L::track_listen::${ix2}` : '');
                const uid = ix5 || `musicchain:ix2:${ix2}`;
                return {
                    ...doc,
                    uid,
                    source: 'musicchain',
                    route: `/musicchain?listen_id=${encodeURIComponent(String(ix2))}`
                };
            });

            const derivedMusicchainStreamDocs = streamDocs.map((doc) => {
                const m = doc.meta || {};
                const ix2 = m.ix2 || m.ix_id || '';
                const ix5 = m.ix5 || (ix2 ? `IX5::L::track_listen::${ix2}` : '');
                const uid = `musicchain-stream:${ix5 || doc.uid}`;
                return {
                    ...doc,
                    uid,
                    source: 'musicchain-stream',
                    route: `/musicchain?listen_id=${encodeURIComponent(String(ix2))}`
                };
            });

            const allDocs = [
                ...streamDocs,
                ...derivedMusicchainDocs,
                ...derivedMusicchainStreamDocs,
                ...libraryDocs,
                ...liveDocs,
                ...adsDocs,
                ...tradingDocs,
                ...blockchainDocs
            ];
            
            this.list = allDocs;

            // ✅ Populate canonical index map (needed for candidate selection)
            this.index.clear();
            for (const doc of this.list) {
                this.preprocessDoc(doc);
                this.index.set(doc.uid, doc);
            }

            this.buildInvertedIndex();
            
            console.log(`📊 KI: Loaded ${allDocs.length} items from API`);
            console.log(`  - Stream: ${streamRes.items?.length || 0}`);
            console.log(`  - Library: ${libraryRes.items?.length || 0}`);
            console.log(`  - Live: ${liveRes.items?.length || 0}`);
            console.log(`  - Ads: ${adsRes.items?.length || 0}`);
            console.log(`  - Trading: ${tradingRes.items?.length || 0}`);
            console.log(`  - Blockchain: ${blockchainRes.items?.length || 0}`);
            
        } catch (error) {
            console.error('❌ KI: Failed to fetch indexes:', error);
            this.list = [];
        }
    }

    async init() {
        console.log('🔍 Initializing Multi-KI IX Search Engine v2.0...');
        
        // Create overlay
        this.createOverlay();
        
        // Setup keyboard shortcuts
        this.setupKeyboardShortcuts();
        
        // Check if we're on musicchain page or demo page for DOM indexing
        const isMusicchainPage = window.location.pathname.includes('/musicchain');
        const isDemoPage = window.location.pathname.includes('/ki-search-demo');
        
        // DOM indexing is only authoritative on real MusicChain page.
        // Demo page contains mock rows; use API indexing there.
        if (isMusicchainPage) {
            console.log('🎯 KI: MusicChain page detected - using DOM indexing + API merge');

            // First fetch full API indexes so non-MusicChain sources (library/feed/trading/blockchain/etc)
            // are available on the MusicChain page too.
            await this.fetchAllIndexes();
            const apiDocs = Array.isArray(this.list) ? this.list : [];

            // Then index the MusicChain DOM tables and override any API-derived docs with DOM-authoritative docs.
            const streamDocs = this.indexStreamFromTable();
            const liveDocs = this.indexLiveFromTable();
            const adsDocs = this.indexAdsFromTable();

            const musicchainStreamDocs = streamDocs.map((doc) => ({
                ...doc,
                uid: `musicchain-stream:${doc.uid}`,
                source: "musicchain-stream",
                route: `/musicchain?listen_id=${encodeURIComponent(doc.meta.ix2)}`
            }));

            const merged = new Map();
            for (const doc of apiDocs) {
                if (!doc || !doc.uid) continue;
                merged.set(doc.uid, doc);
            }
            for (const doc of [...streamDocs, ...musicchainStreamDocs, ...liveDocs, ...adsDocs]) {
                if (!doc || !doc.uid) continue;
                merged.set(doc.uid, doc);
            }

            this.list = [...merged.values()];

            // ✅ Populate the canonical index map too
            this.index.clear();
            for (const doc of this.list) {
                this.preprocessDoc(doc);
                this.index.set(doc.uid, doc);
            }

            // ✅ Now inverted index will work
            this.buildInvertedIndex();

            console.log(`📊 KI: Ready with ${this.list.length} total events`);
            this.isLoaded = true;
        } else {
            console.log('🌐 KI: Using API indexing (deferred)');
            const isSearchPage = window.location.pathname.startsWith('/search');
            if (!isSearchPage) {
                setTimeout(() => {
                    this.fetchAllIndexes().then(() => { this.isLoaded = true; });
                }, 2000);
            }
        }

        // NOTE: loadIndex() fetches per-module and rebuilds this.index/list.
        // In API mode we already did a unified fetch (plus derived sources).
        // Calling loadIndex() would overwrite derived sources (musicchain/musicchain-stream).
        
        // Start incremental indexing (disabled for now to prevent network errors)
        // this.startIncrementalIndexing();
        
        console.log('✅ Multi-KI IX Search Engine ready');
    }

    // ========================================
    // 1) ADVANCED QUERY SYNTAX PARSER
    // ========================================
    
    tokenizeQuery(query) {
        const tokens = [];
        let i = 0;
        
        while (i < query.length) {
            if (query[i] === '"') {
                // Handle quoted phrases
                let j = i + 1;
                while (j < query.length && query[j] !== '"') j++;
                if (j < query.length) {
                    tokens.push({ type: 'phrase', value: query.slice(i + 1, j) });
                    i = j + 1;
                } else {
                    // Unclosed quote, treat as regular text
                    tokens.push({ type: 'word', value: query.slice(i) });
                    break;
                }
            } else if (/\s/.test(query[i])) {
                // Skip whitespace
                i++;
            } else {
                // Regular word or filter
                let j = i;
                while (j < query.length && !/\s/.test(query[j])) j++;
                tokens.push({ type: 'word', value: query.slice(i, j) });
                i = j;
            }
        }
        return tokens;
    }

    parseFilter(token) {
        const s = token.value;
        
        // Range: field:from..to
        const rangeMatch = s.match(/^(\w+):(.+)\.\.(.+)$/);
        if (rangeMatch) {
            return { 
                field: rangeMatch[1], 
                op: 'range', 
                a: rangeMatch[2], 
                b: rangeMatch[3] 
            };
        }
        
        // Comparator: field>=value, field<value, etc.
        const cmpMatch = s.match(/^(\w+)(>=|<=|!=|=|>|<)(.+)$/);
        if (cmpMatch) {
            return { 
                field: cmpMatch[1], 
                op: cmpMatch[2], 
                value: cmpMatch[3] 
            };
        }
        
        // Field equals: field:value
        const colonMatch = s.match(/^(\w+):(.+)$/);
        if (colonMatch) {
            return { 
                field: colonMatch[1], 
                op: ':', 
                value: colonMatch[2] 
            };
        }
        
        return null;
    }

    parseQuery(query) {
        const tokens = this.tokenizeQuery(query);
        const ast = { terms: [], filters: [], not: [], orGroups: [] };
        
        for (const token of tokens) {
            const value = token.value.trim();
            const isNot = value.startsWith('-') || value.toLowerCase().startsWith('not ');
            const raw = isNot ? value.replace(/^-/, '').replace(/^not\s+/i, '') : value;
            
            const filter = this.parseFilter({ value: raw });
            if (filter) {
                (isNot ? ast.not : ast.filters).push(filter);
            } else {
                (isNot ? ast.not : ast.terms).push({ 
                    type: token.type, 
                    value: raw.toLowerCase() 
                });
            }
        }
        
        return ast;
    }

    // ========================================
    // 2) REAL-TIME INCREMENTAL INDEXING
    // ========================================
    
    async loadIndex() {
        if (this.isLoading || this.isLoaded) return;
        
        this.isLoading = true;
        console.log('📥 Loading initial KI Index...');
        
        try {
            const modules = Object.keys(this.cursors);
            
            for (const module of modules) {
                try {
                    const response = await fetch(`/api/ki-index/${module}`);
                    if (response.ok) {
                        const data = await response.json();
                        const itemCount = (data.items || data || []).length;
                        console.log(`✅ Loaded ${itemCount} items from ${module}`);
                        this.processModuleData(module, data);
                    } else {
                        console.log(`⚠️ Failed to load ${module}: HTTP ${response.status}`);
                        this.processModuleData(module, { items: [] });
                    }
                } catch (error) {
                    console.log(`⚠️ Failed to load ${module}: ${error.message}`);
                    this.processModuleData(module, { items: [] });
                }
            }
            
            console.log(`🎯 KI Index loaded: ${this.index.size} total items`);
            
        } catch (error) {
            console.error('❌ Failed to load KI Index:', error);
        } finally {
            this.isLoading = false;
        }
    }

    processModuleData(module, data) {
        // Handle both direct data array and API response structure
        const items = data.items || data || [];
        
        for (const doc of items) {
            this.preprocessDoc(doc);
            this.index.set(doc.uid, doc);
        }
        this.list = Array.from(this.index.values());
    }

    async pollModule(module) {
        try {
            const since = this.cursors[module] || 0;
            const response = await fetch(`/api/ki-index/${module}?since_ts=${since}`);
            
            if (!response.ok) return;
            
            const payload = await response.json();
            
            // Apply upserts
            for (const doc of payload.items || []) {
                this.preprocessDoc(doc);
                this.index.set(doc.uid, doc);
            }
            
            // Apply deletes
            for (const uid of (payload.deleted || [])) {
                this.index.delete(uid);
            }
            
            // Update cursor
            this.cursors[module] = payload.cursor || since;
            
            // Rebuild list and inverted index periodically
            this.rebuildSearchStructures();
            
        } catch (error) {
            console.warn(`⚠️ Failed to poll ${module}:`, error);
        }
    }

    startIncrementalIndexing() {
        const modules = Object.keys(this.cursors);
        this.pollingInterval = setInterval(() => {
            modules.forEach(module => this.pollModule(module));
        }, this.POLL_INTERVAL_MS);
    }

    rebuildSearchStructures() {
        this.list = Array.from(this.index.values());
        if (Math.random() < 0.1) { // Rebuild inverted index 10% of the time
            this.buildInvertedIndex();
        }
    }

    // ========================================
    // 3) IX HEAT SCORING FORMULA
    // ========================================
    
    tierWeight(tier) {
        const t = String(tier || '').toLowerCase();
        // 7-tier system: Pearl(0.8), Iron(1.0), Bronze(1.1), Silver(1.2), Gold(1.4), Platinum(1.6), Emerald(1.8), Diamond(2.0), Saphir(2.2)
        if (t.includes('pearl')) return 0.8;
        if (t.includes('iron')) return 1.0;
        if (t.includes('bronze')) return 1.1;
        if (t.includes('silver')) return 1.2;
        if (t.includes('gold')) return 1.4;
        if (t.includes('platinum')) return 1.6;
        if (t.includes('emerald')) return 1.8;
        if (t.includes('diamond')) return 2.0;
        if (t.includes('saphir')) return 2.2;
        return 1.0; // Iron/default
    }

    ixHeat(doc, penalty = 1.0, diversity = 1.0) {
        const m = doc.meta || {};
        const mccc = Math.abs(+m.mccc || 0);
        const fuel = +m.fuel || 0;
        const gas = Math.abs(+m.gas || 0);
        const play = +m.playtime || 0;
        const ts = +(m.timestamp || doc.timestamp || 0);
        const tfpsPressure = Number(m.pressure_final);

        // Resource signal (scaled so micro-amounts still contribute meaningfully)
        const alpha = 10.0, beta = 4.0, gamma = 2.0;
        const R = alpha * mccc + beta * Math.abs(fuel) + gamma * gas;

        // Engagement density
        const P = Math.log1p(Math.max(0, play));

        // Recency decay (items with no timestamp get baseline 0.1 instead of fake 1.0)
        const nowTs = Math.floor(Date.now() / 1000);
        const rec = ts > 0 ? Math.exp(-Math.max(0, nowTs - ts) / this.TAU) : 0.1;

        // Heat calculation + TFPS field pressure when available
        const ixSignal = rec * this.tierWeight(m.tier) *
                   (this.WR * Math.log1p(Math.max(0, R)) + this.WP * P) *
                   diversity * penalty;
        if (Number.isFinite(tfpsPressure) && tfpsPressure > 0) {
            return Math.max(ixSignal, tfpsPressure);
        }
        return ixSignal;
    }

    // ========================================
    // 4) ANTI-MANIPULATION DETECTION LAYER
    // ========================================
    
    updateRisk(doc) {
        const m = doc.meta || {};
        const listener = (m.listener || '').toLowerCase();
        const trackId = m.track_id;
        const ts = +m.timestamp || Date.now() / 1000;
        const play = +m.playtime || 0;
        
        if (!listener) return { risk: 0, flags: [] };
        
        const windowSec = 600; // 10 minutes
        
        // Update listener timestamps
        const listenerTimes = this.riskState.byListener.get(listener) || [];
        listenerTimes.push(ts);
        while (listenerTimes.length && listenerTimes[0] < ts - windowSec) {
            listenerTimes.shift();
        }
        this.riskState.byListener.set(listener, listenerTimes);
        
        // Update listener-track combinations
        const key = `${listener}|${trackId}`;
        const trackPlays = this.riskState.byListenerTrack.get(key) || [];
        trackPlays.push({ ts, play });
        while (trackPlays.length && trackPlays[0].ts < ts - windowSec) {
            trackPlays.shift();
        }
        this.riskState.byListenerTrack.set(key, trackPlays);
        
        let risk = 0;
        const flags = [];
        
        // Burst detection
        if (listenerTimes.length > 25) {
            risk += 0.35;
            flags.push('burst_10min');
        }
        
        // Repeated low playtime
        const lowPlays = trackPlays.filter(x => x.play < 12).length;
        if (trackPlays.length >= 8 && lowPlays / trackPlays.length > 0.7) {
            risk += 0.40;
            flags.push('repeat_low_playtime');
        }
        
        // Uniform intervals
        if (listenerTimes.length >= 10) {
            const diffs = [];
            for (let i = 1; i < listenerTimes.length; i++) {
                diffs.push(listenerTimes[i] - listenerTimes[i - 1]);
            }
            const avg = diffs.reduce((a, b) => a + b, 0) / diffs.length;
            const variance = diffs.reduce((a, b) => a + Math.pow(b - avg, 2), 0) / diffs.length;
            if (avg > 0 && variance < 2.0) {
                risk += 0.25;
                flags.push('uniform_intervals');
            }
        }
        
        risk = Math.min(1, risk);
        return { risk, flags };
    }

    calculateRiskScore(doc) {
        return this.updateRisk(doc);
    }

    // ========================================
    // 5) PERFORMANCE OPTIMIZATION
    // ========================================

    cleanText(val, fallback = '') {
        if (val === undefined || val === null) return fallback;
        const s = String(val).trim();
        if (!s || s.toLowerCase() === 'null' || s.toLowerCase() === 'undefined' || s.toLowerCase() === 'none') {
            return fallback;
        }
        return s;
    }

    escapeHtml(val) {
        return String(val ?? '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    preprocessDoc(doc) {
        const m = doc.meta || {};

        // Synchronize timestamp from either doc.meta.timestamp or top-level doc.timestamp
        const rawTs = Number(m.timestamp || doc.timestamp || 0);
        const ts = Number.isFinite(rawTs) && rawTs > 0 ? rawTs : 0;

        // Clean display fields so empty/null never leak into UI
        doc.title = this.cleanText(doc.title, this.cleanText(doc.uid, 'Untitled'));
        doc.subtitle = this.cleanText(doc.subtitle, '');
        doc.description = this.cleanText(doc.description, '');

        // Clean string metadata
        m.genre = this.cleanText(m.genre, '');
        m.artist = this.cleanText(m.artist, '');
        m.listener = this.cleanText(m.listener, '');
        m.tier = this.cleanText(m.tier, '');
        m.thermal_state = this.cleanText(m.thermal_state, '');
        m.thermal_label = this.cleanText(m.thermal_label, '');
        m.thermal_badge = this.cleanText(m.thermal_badge, '');
        m.heat_state = this.cleanText(m.heat_state, '');
        m.heat_badge = this.cleanText(m.heat_badge, '');
        m.momentum_label = this.cleanText(m.momentum_label, '');
        m.field_state_label = this.cleanText(m.field_state_label, '');
        m.block_hash = this.cleanText(m.block_hash, '');

        // Cache numeric fields
        m.mccc = Number.isFinite(+m.mccc) ? +m.mccc : 0;
        m.fuel = Number.isFinite(+m.fuel) ? +m.fuel : 0;
        m.gas = Number.isFinite(+m.gas) ? +m.gas : 0;
        m.playtime = Number.isFinite(+m.playtime) ? +m.playtime : 0;
        m.listenings = Number.isFinite(+m.listenings) ? +m.listenings : 0;
        m.timestamp = ts;
        doc.timestamp = ts;

        // Build search token string including thermodynamic labels & block metadata
        doc._tok = [
            doc.title,
            doc.subtitle,
            doc.description,
            ...(doc.tokens || []),
            doc.source,
            doc.kind,
            m.listener,
            m.tier,
            m.genre,
            m.artist,
            m.advertiser,
            m.viewer,
            m.thermal_state,
            m.thermal_label,
            m.heat_state,
            m.momentum_label,
            m.field_state_label,
            m.block_hash,
            m.ix5
        ].filter(Boolean).join(' ').toLowerCase();

        doc.meta = m;
        return doc;
    }

    buildInvertedIndex() {
        this.invertedIndex.clear();
        
        for (const doc of this.index.values()) {
            const words = new Set(doc._tok.split(/\W+/).filter(w => w.length >= 3));
            for (const word of words) {
                if (!this.invertedIndex.has(word)) {
                    this.invertedIndex.set(word, new Set());
                }
                this.invertedIndex.get(word).add(doc.uid);
            }
        }
    }

    getField(doc, field) {
        const m = doc.meta || {};
        switch (field) {
            case 'source': return doc.source || '';
            case 'kind': return doc.kind || '';
            case 'title': return doc.title || '';
            case 'artist': return m.artist || '';
            case 'genre': return m.genre || doc.subtitle || '';
            case 'listener': return m.listener || '';
            case 'tier': return m.tier || '';
            case 'mccc': return m.mccc;
            case 'fuel': return m.fuel;
            case 'gas': return m.gas;
            case 'playtime': return m.playtime;
            case 'listenings': return m.listenings;
            case 'ts':
            case 'timestamp': return m.timestamp || doc.timestamp || 0;
            case 'thermal':
            case 'thermal_state': return m.thermal_state || m.thermal_label || '';
            case 'heat':
            case 'heat_state': return m.heat_state || '';
            case 'pressure':
            case 'pressure_final':
            case 'p_final': return Number.isFinite(Number(m.pressure_final)) ? Number(m.pressure_final) : null;
            case 'momentum': return m.momentum_label || '';
            case 'field_state': return m.field_state || m.field_state_label || '';
            case 'attraction':
            case 'attraction_score': return Number.isFinite(Number(m.attraction_score)) ? Number(m.attraction_score) : null;
            case 'roi': return Number.isFinite(Number(m.roi)) ? Number(m.roi) : null;
            case 'views': return Number.isFinite(Number(m.views ?? m.total_views)) ? Number(m.views ?? m.total_views) : null;
            case 'ix_id': return m.ix_id ?? null;
            case 'track_id': return m.track_id ?? null;
            case 'session_id': return m.session_id ?? null;
            default: return m[field] !== undefined ? m[field] : null;
        }
    }

    evalFilter(doc, filter) {
        const val = this.getField(doc, filter.field);
        if (val === null || val === undefined || val === '') {
            return false;
        }
        if (filter.op === ':') {
            return String(val).toLowerCase().includes(String(filter.value).toLowerCase());
        }
        
        // Range handling
        if (filter.op === 'range') {
            const a = this.normalizeToTs(filter.a);
            const b = this.normalizeToTs(filter.b);
            const x = +val;
            return Number.isFinite(x) && x >= a && x <= b;
        }
        
        const x = typeof val === 'number' ? val : Number(val);
        const y = Number(filter.value);
        
        switch (filter.op) {
            case '>': return Number.isFinite(x) && Number.isFinite(y) && x > y;
            case '<': return Number.isFinite(x) && Number.isFinite(y) && x < y;
            case '>=': return Number.isFinite(x) && Number.isFinite(y) && x >= y;
            case '<=': return Number.isFinite(x) && Number.isFinite(y) && x <= y;
            case '=': return String(val).toLowerCase() === String(filter.value).toLowerCase() || (Number.isFinite(x) && Number.isFinite(y) && x === y);
            case '!=': return !(String(val).toLowerCase() === String(filter.value).toLowerCase() || (Number.isFinite(x) && Number.isFinite(y) && x === y));
            default: return false;
        }
    }

    normalizeToTs(s) {
        if (/^\d{4}-\d{2}-\d{2}$/.test(s)) {
            return Math.floor(new Date(s + 'T00:00:00Z').getTime() / 1000);
        }
        return Number(s) || 0;
    }

    // ========================================
    // SEARCH ENGINE CORE
    // ========================================
    
    async performSearch(query, sourceFilter = '') {
        if (!query.trim()) {
            this.renderResults({});
            return;
        }
        
        // Show loading state
        this.resultsContainer.innerHTML = '<div class="ki-search-loading">🔍 Searching...</div>';
        
        try {
            const ast = this.parseQuery(query);
            const candidates = this.getCandidateSet(ast);
            const scoredResults = this.scoreCandidates(ast, candidates, sourceFilter);
            const groupedResults = this.groupResults(scoredResults);
            
            this.renderResults(groupedResults);
            
        } catch (error) {
            console.error('Search error:', error);
            this.resultsContainer.innerHTML = `
                <div class="ki-search-error">
                    ❌ Search failed: ${error.message}
                </div>
            `;
        }
    }

    getCandidateSet(ast) {
        // Fast candidate selection using inverted index
        const candidateUids = new Set();
        
        // Find documents matching text terms
        if (ast.terms.length > 0) {
            const hasUsableTokens = (s) => {
                if (!s) return false;
                // Keep normal words (>=3), but also keep short numeric-ish tokens like "7h", "20m", "42"
                return s.length >= 3 || (/\d/.test(s) && s.length >= 2);
            };

            const termSets = ast.terms.map(term => {
                const raw = String(term?.value ?? term ?? '');
                const words = raw.split(/\W+/).filter(hasUsableTokens);
                if (words.length === 0) return null;
                
                const sets = words.map(word => this.invertedIndex.get(word) || new Set());
                return sets.reduce((a, b) => {
                    const intersection = new Set();
                    for (const item of a) {
                        if (b.has(item)) intersection.add(item);
                    }
                    return intersection;
                });
            });

            // If all terms had no usable tokens, fall back to scanning all docs
            const usableTermSets = termSets.filter(s => s instanceof Set);
            if (usableTermSets.length === 0) {
                for (const uid of this.index.keys()) {
                    candidateUids.add(uid);
                }
            } else {
                // Intersect all term sets
                const intersection = usableTermSets.reduce((a, b) => {
                    const result = new Set();
                    for (const item of a) {
                        if (b.has(item)) result.add(item);
                    }
                    return result;
                }, new Set(this.index.keys()));

                // If intersection is empty (e.g. short terms not in inverted index), fall back to all docs
                if (intersection.size === 0) {
                    for (const uid of this.index.keys()) {
                        candidateUids.add(uid);
                    }
                } else {
                    for (const uid of intersection) {
                        candidateUids.add(uid);
                    }
                }
            }
        } else {
            // No text terms, start with all documents
            for (const uid of this.index.keys()) {
                candidateUids.add(uid);
            }
        }
        
        // Convert to documents
        const candidates = [];
        for (const uid of candidateUids) {
            const doc = this.index.get(uid);
            if (doc) candidates.push(doc);
        }
        
        return candidates.slice(0, this.MAX_CANDIDATES);
    }

    scoreCandidates(ast, candidates, sourceFilter = '') {
        const scoredResults = [];
        const tierWeights = this.tierWeights || { iron: 1.0 };

        const matchesFilter = (doc, filter) => {
            if (!filter || !filter.field) return true;
            if (filter.field === 'source') {
                return filter.op === ':' ? (doc.source === filter.value) : true;
            }
            if (filter.field === 'tier') {
                const docTier = String(doc.meta?.tier || '').toLowerCase();
                return filter.op === ':' ? (docTier === String(filter.value || '').toLowerCase()) : true;
            }
            return this.evalFilter(doc, filter);
        };
        
        for (const doc of candidates) {
            let score = 0;
            let heat = 0;
            
            // Apply source filter button
            if (sourceFilter && doc.source !== sourceFilter) continue;
            
            // Text term scoring
            if (ast.terms && ast.terms.length > 0) {
                for (const term of ast.terms) {
                    const termLower = String(term?.value ?? term ?? '').toLowerCase();
                    if (!termLower) continue;
                    
                    // Title matches (highest weight)
                    if (doc.title && doc.title.toLowerCase().includes(termLower)) {
                        score += 10;
                    }
                    
                    // Subtitle matches
                    if (doc.subtitle && doc.subtitle.toLowerCase().includes(termLower)) {
                        score += 5;
                    }
                    
                    // Token matches
                    if (doc.tokens) {
                        for (const token of doc.tokens) {
                            if (token.includes(termLower)) {
                                score += 2;
                            }
                        }
                    }
                }
            }
            
            // Filter scoring (boosts, not required)
            if (ast.filters && ast.filters.length > 0) {
                for (const filter of ast.filters) {
                    if (filter.field === 'tier') {
                        const docTier = doc.meta.tier || '';
                        if (filter.op === ':' && docTier.toLowerCase() === filter.value.toLowerCase()) {
                            score += tierWeights[filter.value] || 1;
                        }
                    } else if (filter.field === 'source') {
                        if (filter.op === ':' && doc.source === filter.value) {
                            score += 5;
                        }
                    } else if (filter.field === 'mccc' || filter.field === 'fuel' || filter.field === 'gas') {
                        const fieldValue = doc.meta[filter.field] || 0;
                        if (filter.op === '<' && fieldValue < parseFloat(filter.value)) {
                            score += 3;
                        } else if (filter.op === '>' && fieldValue > parseFloat(filter.value)) {
                            score += 3;
                        } else if (filter.op === ':' && fieldValue === parseFloat(filter.value)) {
                            score += 2;
                        }
                    }
                }
            }
            
            // NOT filters (exclude)
            if (ast.not && ast.not.length > 0) {
                let exclude = false;
                for (const notTerm of ast.not) {
                    // NOT can contain either term objects/strings or filter objects
                    if (notTerm && typeof notTerm === 'object' && notTerm.field) {
                        if (matchesFilter(doc, notTerm)) {
                            exclude = true;
                        }
                    } else {
                        const notLower = String(notTerm?.value ?? notTerm ?? '').toLowerCase();
                        if (notLower) {
                            if (doc.title && doc.title.toLowerCase().includes(notLower)) {
                                exclude = true;
                            }
                            if (doc.tokens) {
                                for (const token of doc.tokens) {
                                    if (String(token).includes(notLower)) {
                                        exclude = true;
                                    }
                                }
                            }
                        }
                    }
                }
                if (exclude) continue;
            }

            // Hard filter enforcement: if filters are present, exclude docs that don't match
            if (ast.filters && ast.filters.length > 0) {
                let ok = true;
                for (const f of ast.filters) {
                    if (!matchesFilter(doc, f)) {
                        ok = false;
                        break;
                    }
                }
                if (!ok) continue;
            }
            
            // Calculate heat score using real timestamp, resources, and TFPS pressure
            const ts = Number(doc.meta.timestamp || doc.timestamp || 0);
            const recencyHeat = ts > 0
                ? Math.max(0, 1 - Math.max(0, Date.now() - ts * 1000) / (1000 * 60 * 60 * 24 * 30))
                : 0;
            const computedHeat = this.ixHeat(doc);
            heat = computedHeat > 0 ? computedHeat : recencyHeat;
            
            // Risk scoring
            const riskData = this.calculateRiskScore(doc);
            
            // Allow filter-only queries to return results
            const hasTextTerms = ast.terms && ast.terms.length > 0;
            const hasFilters = (ast.filters && ast.filters.length > 0) || (ast.not && ast.not.length > 0);
            
            // If it's filter-only, give a base score so results survive
            const base = (!hasTextTerms && hasFilters) ? 1 : 0;
            
            const finalScore = (score + base) * (1 + heat);
            
            if (score > 0 || base > 0) {
                scoredResults.push({
                    doc,
                    score: finalScore,
                    heat,
                    risk: riskData.risk,
                    flags: riskData.flags
                });
            }
        }
        
        return scoredResults.sort((a, b) => b.score - a.score);
    }

    groupResults(scoredResults) {
        const grouped = {};
        
        for (const result of scoredResults) {
            const source = result.doc.source;
            if (!grouped[source]) {
                grouped[source] = [];
            }
            grouped[source].push({
                ...result.doc,
                _score: result.score,
                _heat: result.heat,
                _risk: result.risk,
                _flags: result.flags
            });
        }
        
        return grouped;
    }

    // ========================================
    // UI RENDERING
    // ========================================
    
    createOverlay() {
        this.overlay = document.createElement('div');
        this.overlay.id = 'ki-search-overlay';
        this.overlay.className = 'ki-search-overlay';
        this.overlay.innerHTML = `
            <div class="ki-search-modal">
                <div class="ki-search-header">
                    <div class="ki-search-title">
                        <span class="ki-search-icon">🔍</span>
                        Multi-KI IX Search v2.0
                    </div>
                    <button class="ki-search-close">×</button>
                </div>
                <div class="ki-search-body">
                    <div class="ki-search-help">
                        <code>field:value field>num thermal:hot pressure>0.2 field:from..to "phrase" -not</code>
                    </div>
                    <input 
                        type="text" 
                        class="ki-search-input" 
                        placeholder="Advanced query: tier:gold mccc>0.001 thermal:hot source:library source:musicchain..."
                        autocomplete="off"
                    />
                    <div class="ki-search-filters">
                        <button class="ki-filter-btn active" data-source="">All</button>
                        <button class="ki-filter-btn" data-source="musicchain">MusicChain</button>
                        <button class="ki-filter-btn" data-source="stream">Stream</button>
                        <button class="ki-filter-btn" data-source="musicchain-stream">MusicChain-Stream</button>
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
        
        document.body.appendChild(this.overlay);
        
        this.searchInput = this.overlay.querySelector('.ki-search-input');
        this.resultsContainer = this.overlay.querySelector('.ki-search-results');
        
        this.setupEventListeners();
    }

    setupEventListeners() {
        // Search input with debouncing
        const debouncedSearch = this.debounce((query) => {
            this.performSearch(query, this.getCurrentSourceFilter());
        }, this.DEBOUNCE_MS);
        
        this.searchInput.addEventListener('input', (e) => {
            debouncedSearch(e.target.value);
        });

        // Close button
        this.overlay.querySelector('.ki-search-close').addEventListener('click', () => {
            this.close();
        });

        // Filter buttons
        this.overlay.querySelectorAll('.ki-filter-btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                this.overlay.querySelectorAll('.ki-filter-btn').forEach(b => b.classList.remove('active'));
                e.target.classList.add('active');
                debouncedSearch(this.searchInput.value);
            });
        });

        // Keyboard navigation
        this.searchInput.addEventListener('keydown', (e) => {
            if (e.key === 'Escape') {
                this.close();
            }
        });

        // Close on overlay click
        this.overlay.addEventListener('click', (e) => {
            if (e.target === this.overlay) {
                this.close();
            }
        });
    }

    debounce(fn, ms) {
        let timeout;
        return (...args) => {
            clearTimeout(timeout);
            timeout = setTimeout(() => fn(...args), ms);
        };
    }

    getCurrentSourceFilter() {
        const activeBtn = this.overlay.querySelector('.ki-filter-btn.active');
        return activeBtn ? activeBtn.dataset.source : '';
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
        
        const sourceInfo = {
            stream: { name: 'Stream', icon: '🎵', color: '#00ff88' },
            musicchain: { name: 'MusicChain', icon: '💎', color: '#8b5cf6' },
            'musicchain-stream': { name: 'MusicChain-Stream', icon: '🔗', color: '#06b6d4' },
            library: { name: 'Library', icon: '📚', color: '#00aaff' },
            live: { name: 'Live Sessions', icon: '🔴', color: '#ff4444' },
            advertising: { name: 'Advertising', icon: '📢', color: '#ffaa00' },
            feed: { name: 'Feed', icon: '📰', color: '#aa00ff' },
            trading: { name: 'Trading Market', icon: '💎', color: '#ff00aa' },
            blockchain: { name: 'Blockchain', icon: '⛓️', color: '#00ffaa' }
        };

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
            
            items.slice(0, 10).forEach(item => {
                html += this.renderResultItem(item, info);
            });
            
            html += `
                    </div>
                </div>
            `;
        }

        this.resultsContainer.innerHTML = html;

        // Attach click handlers (avoid inline onclick/global dependency)
        this.resultsContainer.querySelectorAll('.ki-search-item[data-route]').forEach(el => {
            el.addEventListener('click', () => {
                const route = el.getAttribute('data-route');
                if (route) this.navigateTo(route);
            });
        });
    }

    renderResultItem(item, sourceInfo) {
        const meta = item.meta || {};
        const ixData = this.renderIXData(meta, item._heat, item._risk, item._flags);
        const riskIndicator = item._risk > 0.5 ? '🚨' : item._risk > 0.2 ? '⚠️' : '✅';

        const flags = Array.isArray(item._flags) ? item._flags : [];
        const esc = (v) => this.escapeHtml(v);

        // Ensure genre is prominently displayed in subtitle
        let subtitle = this.cleanText(item.subtitle, '');
        const genre = this.cleanText(meta.genre, '');
        if (genre && !subtitle.toLowerCase().includes(genre.toLowerCase())) {
            subtitle = subtitle ? `${genre} • ${subtitle}` : genre;
        }

        // Ensure listenings, playtimes, and views are displayed in description without nulls
        let description = this.cleanText(item.description, '');
        const num = (v) => {
            const x = Number(v);
            return Number.isFinite(x) ? x : 0;
        };
        const listenings = num(meta.listenings);
        const playtime = num(meta.playtime || meta.duration);
        const views = num(meta.views ?? meta.total_views);
        const lowerDesc = description.toLowerCase();
        const hasListenings = lowerDesc.includes('listen');
        const hasPlaytime = lowerDesc.includes('playtime') || lowerDesc.includes('watchtime') || lowerDesc.includes('viewed');
        const hasViews = lowerDesc.includes('view');

        const extraStats = [];
        if (!hasListenings && listenings > 0) {
            extraStats.push(`${listenings} listen${listenings === 1 ? '' : 's'}`);
        }
        if (!hasViews && views > 0) {
            extraStats.push(`${views} view${views === 1 ? '' : 's'}`);
        }
        if (!hasPlaytime && playtime > 0) {
            const mins = Math.floor(playtime / 60);
            const secs = Math.floor(playtime % 60);
            const timeStr = mins > 0 ? `${mins}m ${secs}s` : `${secs}s`;
            extraStats.push(`${timeStr} playtime`);
        }
        if (extraStats.length > 0) {
            description = description ? `${description} • ${extraStats.join(' • ')}` : extraStats.join(' • ');
        }

        const bpmVal = num(meta.bpm ?? item.bpm);
        const moodTag = this.cleanText(meta.mood_tag ?? item.mood_tag, '');
        const thermalState = this.cleanText(meta.thermal_state ?? item.thermal_state, '');
        const aiPills = [];
        if (bpmVal > 0) {
            aiPills.push(`<span class="ki-ai-pill ki-ai-pill--bpm">${esc(Math.round(bpmVal))} BPM</span>`);
        }
        if (thermalState) {
            aiPills.push(`<span class="ki-ai-pill ki-ai-pill--thermal">🔥 ${esc(thermalState.toUpperCase())}</span>`);
        }
        if (moodTag) {
            aiPills.push(`<span class="ki-ai-pill ki-ai-pill--mood">${esc(moodTag)}</span>`);
        }
        const safeTitleForKai = encodeURIComponent(this.cleanText(item.title, 'track'));
        const kaiHref = `/ki-musicchain-district/ring/member?q=${safeTitleForKai}`;
        const itemRoute = item.route || item.url || '';

        return `
            <div class="ki-search-item" data-route="${esc(itemRoute)}">
                <div class="ki-search-item-main">
                    <div class="ki-search-item-title">
                        <span>${esc(this.cleanText(item.title, item.uid || 'Untitled'))}</span>
                        <span class="ki-search-risk-indicator">${riskIndicator}</span>
                    </div>
                    ${subtitle ? `<div class="ki-search-item-subtitle">${esc(subtitle)}</div>` : ''}
                    ${description ? `<div class="ki-search-item-description">${esc(description)}</div>` : ''}
                    ${aiPills.length > 0 ? `<div class="ki-ai-pills-row">${aiPills.join('')}<a class="ki-ai-pill ki-ai-pill--kai" href="${esc(kaiHref)}" onclick="event.stopPropagation()">🤖 Ask KAI</a></div>` : ''}
                    ${flags.length > 0 ? `
                        <div class="ki-search-flags">
                            ${flags.map(flag => `<span class="ki-flag">${esc(flag)}</span>`).join('')}
                        </div>
                    ` : ''}
                </div>
                ${ixData}
            </div>
        `;
    }

    renderIXData(meta, heat, risk, flags) {
        const toNum = (v) => {
            if (v === undefined || v === null || v === '') return null;
            const x = Number(v);
            return Number.isFinite(x) ? x : null;
        };

        const mccc = toNum(meta.mccc ?? meta.stored_mccc ?? meta.reward_mccc);
        const fuel = toNum(meta.fuel);
        const gas = toNum(meta.gas);
        const tier = this.cleanText(meta.tier || meta.artist_tier, '');
        const thermalState = this.cleanText(meta.thermal_state, '');
        const thermalBadge = this.cleanText(meta.thermal_badge, '');
        const heatBadge = this.cleanText(meta.heat_badge, '');
        const pressureFinal = toNum(meta.pressure_final);
        const momentumLabel = this.cleanText(meta.momentum_label, '');
        const fieldStateLabel = this.cleanText(meta.field_state_label, '');
        const h = toNum(heat) ?? 0;
        const r = toNum(risk) ?? 0;

        const hasResources = mccc !== null || fuel !== null || gas !== null || Boolean(tier);
        const hasThermodynamics = Boolean(thermalBadge || heatBadge || pressureFinal !== null);
        if (!meta.ix_id && !hasResources && !hasThermodynamics) {
            return '';
        }

        const formatSignedVal = (val) => {
            if (val === null) return '';
            const prefix = val >= 0 ? '+' : '';
            return `${prefix}${val.toFixed(6)}`;
        };

        const esc = (v) => this.escapeHtml(v);
        const thermoBadges = [];
        if (thermalBadge) {
            const cls = thermalState ? `ki-thermal-${esc(thermalState.toLowerCase())}` : 'ki-thermal-cold';
            const title = meta.thermal_direction ? `Thermal State: ${esc(meta.thermal_direction)}` : 'Thermal State';
            thermoBadges.push(`<span class="ki-thermal ${cls}" title="${title}">${esc(thermalBadge)}</span>`);
        }
        if (heatBadge) {
            const pTxt = pressureFinal !== null ? ` · P ${pressureFinal.toFixed(3)}` : '';
            thermoBadges.push(`<span class="ki-tfps-heat" title="TFPS Field Pressure">${esc(heatBadge)}${pTxt}</span>`);
        }
        if (momentumLabel && momentumLabel !== heatBadge) {
            thermoBadges.push(`<span class="ki-momentum" title="Field Momentum">${esc(momentumLabel)}</span>`);
        } else if (fieldStateLabel && fieldStateLabel !== heatBadge) {
            thermoBadges.push(`<span class="ki-field-state" title="Field State">${esc(fieldStateLabel)}</span>`);
        }

        return `
            <div class="ki-search-ix-data">
                ${tier ? `<span class="ki-tier ki-tier-${esc(tier.toLowerCase())}">${esc(tier)}</span>` : ''}
                ${thermoBadges.length ? `<div class="ki-thermo-row">${thermoBadges.join('')}</div>` : ''}
                ${mccc !== null ? `<span class="ki-mccc" title="MCCC">💎 ${formatSignedVal(mccc)}</span>` : ''}
                ${fuel !== null ? `<span class="ki-fuel" title="Fuel">⛽ ${formatSignedVal(fuel)}</span>` : ''}
                ${gas !== null ? `<span class="ki-gas" title="Gas">🛢️ ${formatSignedVal(gas)}</span>` : ''}
                <div class="ki-heat-score" title="IX Heat">🔥 ${h.toFixed(3)}</div>
                ${r > 0.1 ? `<div class="ki-risk-score">⚠️ ${(r * 100).toFixed(0)}%</div>` : ''}
            </div>
        `;
    }

    // Quick search for example chips
    quickSearch(query) {
        if (!window.kiSearch) {
            console.warn('KI Search not loaded yet');
            return;
        }
        
        // Open search if not already open
        if (!this.overlay.classList.contains('ki-search-open')) {
            this.open();
        }
        
        // Set query and trigger search
        setTimeout(() => {
            this.searchInput.value = query;
            this.performSearch(query, this.getCurrentSourceFilter());
        }, 300);
    }

    navigateTo(route) {
        window.location.href = route;
    }

    setupKeyboardShortcuts() {
        document.addEventListener('keydown', (e) => {
            if ((e.ctrlKey || e.metaKey) && e.code === 'Space') {
                e.preventDefault();
                this.toggle();
            }
        });
    }

    open() {
        this.overlay.classList.add('ki-search-open');
        this.searchInput.focus();
        this.searchInput.select();
        if (!this.isLoaded && !this.isLoading) {
            this.isLoading = true;
            this.fetchAllIndexes().then(() => {
                this.isLoaded = true;
                this.isLoading = false;
                if (this.searchInput && this.searchInput.value.trim()) {
                    this.performSearch(this.searchInput.value, this.getCurrentSourceFilter());
                }
            }).catch(() => {
                this.isLoading = false;
            });
        }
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

    // ========================================
    // DOM-BASED INDEXING FOR IX BREAKDOWN
    // ========================================
    
    // ========================================
    // LIVE & ADS INDEXING FUNCTIONS
    // ========================================
    
    indexLiveFromTable() {
        console.log('🎥 KI: Indexing live sessions from table...');
        
        const rows = document.querySelectorAll("tr.live-session-row");
        const docs = [];
        
        for (const row of rows) {
            const doc = this.buildLiveDocFromRow(row);
            if (doc) {
                docs.push(doc);
            }
        }
        
        console.log(`📊 KI: Indexed ${docs.length} live sessions from table`);
        return docs;
    }
    
    buildLiveDocFromRow(row) {
        try {
            const num = (v) => {
                const x = Number(v);
                return Number.isFinite(x) ? x : 0;
            };
            
            const ixId = row.dataset.ixId;
            const sessionId = row.dataset.sessionId;
            const ix5 = row.dataset.ix5 || (sessionId ? `IX5::LIVE::session::${sessionId}` : '');
            
            const artistCell = row.querySelector(".live-artist-breakdown");
            
            // Extract data from attributes
            const tier = artistCell?.dataset.tier || "Iron";
            const mccc = num(artistCell?.dataset.mccc);
            const fuel = num(artistCell?.dataset.fuel);
            const gas = num(artistCell?.dataset.gas);
            const seconds = num(row.dataset.seconds);
            const timestamp = num(row.dataset.ts);
            
            // Build tokens from visible text
            const tokens = [
                row.dataset.host || "",
                row.dataset.artist || "",
                sessionId || "",
                `session ${sessionId}`
            ].filter(Boolean).map(s => s.toLowerCase());
            
            return {
                uid: ix5 || `live:session:${sessionId}`,
                source: "live",
                kind: "live_session",
                title: `Live Session #${sessionId} — ${row.dataset.host || 'Unknown Host'}`,
                subtitle: `${row.dataset.viewers || 0} viewers`,
                description: `${seconds}s watchtime`,
                tokens: tokens,
                meta: {
                    ix5,
                    ix_id: num(ixId),
                    session_id: sessionId,
                    host: row.dataset.host || "",
                    artist: row.dataset.artist || "",
                    tier,
                    mccc,
                    fuel,
                    gas,
                    playtime: seconds,
                    timestamp,
                    viewers: num(row.dataset.viewers)
                },
                route: `/musicchain?live=${sessionId}`
            };
        } catch (e) {
            console.warn('⚠️ KI: Error building live doc from row:', e);
            return null;
        }
    }
    
    indexAdsFromTable() {
        console.log('📺 KI: Indexing ads from table...');
        
        const rows = document.querySelectorAll("tr.ad-row");
        const docs = [];
        
        for (const row of rows) {
            const doc = this.buildAdDocFromRow(row);
            if (doc) {
                docs.push(doc);
            }
        }
        
        console.log(`📊 KI: Indexed ${docs.length} ads from table`);
        return docs;
    }
    
    buildAdDocFromRow(row) {
        try {
            const num = (v) => {
                const x = Number(v);
                return Number.isFinite(x) ? x : 0;
            };
            
            const ixId = row.dataset.ixId || row.dataset.viewId;
            const viewId = row.dataset.viewId;
            const ix5 = row.dataset.ix5 || (viewId ? `IX5::ADS::view::${viewId}` : '');
            
            const viewerCell = row.querySelector(".ad-viewer-breakdown");
            const advertiserCell = row.querySelector(".ad-advertiser-breakdown");
            
            // Extract data from attributes
            const tier = viewerCell?.dataset.tier || "Iron";
            const mccc = num(viewerCell?.dataset.mccc);
            const fuel = num(viewerCell?.dataset.fuel);
            const gas = num(viewerCell?.dataset.gas);
            const seconds = num(row.dataset.seconds);
            const timestamp = num(row.dataset.ts);
            
            // Build tokens from visible text
            const tokens = [
                row.dataset.viewer || "",
                row.dataset.advertiser || "",
                row.dataset.campaign || "",
                viewId || ""
            ].filter(Boolean).map(s => s.toLowerCase());
            
            return {
                uid: ix5 || `ads:view:${viewId}`,
                source: "advertising",
                kind: "ad_view",
                title: `Ad View #${viewId} — ${row.dataset.advertiser || 'Unknown Advertiser'}`,
                subtitle: row.dataset.campaign || "Unknown Campaign",
                description: `${seconds}s viewed`,
                tokens: tokens,
                meta: {
                    ix5,
                    ix_id: num(ixId),
                    view_id: viewId,
                    viewer: row.dataset.viewer || "",
                    advertiser: row.dataset.advertiser || "",
                    tier,
                    mccc,
                    fuel,
                    gas,
                    playtime: seconds,
                    timestamp,
                    
                    // Store advertiser deltas too
                    advertiser_mccc: num(advertiserCell?.dataset.mccc),
                    advertiser_fuel: num(advertiserCell?.dataset.fuel),
                    advertiser_gas: num(advertiserCell?.dataset.gas),
                    advertiser_tier: advertiserCell?.dataset.tier || "Iron"
                },
                route: `/musicchain?ad=${viewId}`
            };
        } catch (e) {
            console.warn('⚠️ KI: Error building ad doc from row:', e);
            return null;
        }
    }

    indexStreamFromTable() {
        console.log('🔍 KI: Indexing stream data from musicchain table...');
        
        const rows = document.querySelectorAll("tr.ix-id-row:not([data-mock='1'])");
        const docs = [];
        
        for (const row of rows) {
            const doc = this.buildIxDocFromRow(row);
            if (doc) {
                docs.push(doc);
            }
        }
        
        console.log(`📊 KI: Indexed ${docs.length} stream events from table`);
        return docs;
    }
    
    buildIxDocFromRow(row) {
        try {
            // Helper to safely parse numbers
            const num = (v) => {
                const x = Number(v);
                return Number.isFinite(x) ? x : 0;
            };
            
            const ix1 = row.dataset.ix1;
            const ix2 = row.dataset.ix2;
            const ix5 = row.dataset.ix5;
            const trackId = row.dataset.trackId;
            
            const listenerCell = row.querySelector(".listener-breakdown");
            const artistCell = row.querySelector(".artist-breakdown");
            const trackTitleEl = row.querySelector(".track-title .gas-c-span") || row.querySelector(".gas-c-span");
            const genreEl = row.querySelector(".a-c-yellow");
            
            // Extract data from attributes (real numeric values)
            const tier = listenerCell?.dataset.tier || "Iron";
            const mccc = num(listenerCell?.dataset.mccc);
            const fuel = num(listenerCell?.dataset.fuel);
            const gas = num(listenerCell?.dataset.gas);
            const playtime = num(row.dataset.playtime);
            const timestamp = num(row.dataset.ts);
            const listenings = num(row.dataset.listenings);

            const rawGenre = row.dataset.genre || genreEl?.textContent?.replace('🎸', '')?.trim() || "";
            const genre = rawGenre || "Unknown Genre";
            const trackTitle = row.dataset.trackTitle || trackTitleEl?.textContent?.trim() || 'Unknown Track';
            const artist = row.dataset.artist || 'Unknown Artist';
            const listener = row.dataset.listener || 'Unknown Listener';
            
            // Build tokens from visible text and attributes
            const tokens = [
                listener,
                artist,
                trackTitle,
                genre,
                rawGenre,
                tier
            ].filter(Boolean).map(s => s.toLowerCase());
            
            const subtitle = `${genre}${listenings > 0 ? ` • ${listenings} listens` : ''}`;
            const description = `${listener ? `Listened by ${listener} • ` : ''}${playtime}s playtime`;

            return {
                uid: ix5 || `musicchain:ix2:${ix2}`, // Use IX5 as primary UID
                source: "musicchain",
                kind: "ix_event",
                title: `${trackTitle} — ${artist}`,
                subtitle: subtitle,
                description: description,
                tokens: tokens,
                meta: {
                    // IX identity system
                    ix1: num(ix1),           // UI rank (mutable)
                    ix2: ix2,                // Canonical ID (immutable)
                    ix5: ix5,                // Pentablock Core ID (immutable)
                    
                    // Event metadata
                    ix_id: num(ix2),
                    track_id: num(trackId),
                    listener: listener,
                    artist: artist,
                    genre: genre,
                    listenings: listenings,
                    tier,
                    mccc,
                    fuel,
                    gas,
                    playtime,
                    timestamp,
                    
                    // Store creator deltas too
                    artist_mccc: num(artistCell?.dataset.mccc),
                    artist_fuel: num(artistCell?.dataset.fuel),
                    artist_gas: num(artistCell?.dataset.gas),
                    artist_tier: artistCell?.dataset.tier || "Iron",
                    
                    // Store delta values for reference
                    dmccc: num(listenerCell?.dataset.dmccc),
                    dfuel: num(listenerCell?.dataset.dfuel),
                    dgas: num(listenerCell?.dataset.dgas)
                },
                route: `/musicchain?listen_id=${encodeURIComponent(ix2)}`
            };
        } catch (e) {
            console.warn('⚠️ KI: Error building doc from row:', e);
            return null;
        }
    }

    destroy() {
        if (this.pollingInterval) {
            clearInterval(this.pollingInterval);
        }
        if (this.overlay && this.overlay.parentNode) {
            this.overlay.parentNode.removeChild(this.overlay);
        }
    }
}

// Debug sentinel - tells us if file executes
console.log("📦 ki_search_v2.js loaded");

// Initialize when DOM is ready (robust global export)
(function () {
  function boot() {
    try {
      console.log("🧠 KI: booting...");
      console.log("🧠 KI: window object:", typeof window);
      console.log("🧠 KI: KISearchEngine available:", typeof KISearchEngine);
      
      const engine = new KISearchEngine();
      console.log("🧠 KI: engine created:", typeof engine);
      
      window.kiSearch = engine;
      console.log("🧠 KI: assigned to window.kiSearch");
      console.log("🧠 KI: window.kiSearch is now:", typeof window.kiSearch);
      console.log("✅ KI: window.kiSearch ready", window.kiSearch);
      
      // Verify assignment worked
      setTimeout(() => {
        console.log("🧠 KI: verification - window.kiSearch still:", typeof window.kiSearch);
      }, 100);
      
    } catch (e) {
      console.error("❌ KI: boot failed", e);
      console.error("❌ KI: error stack:", e.stack);
    }
  }

  console.log("🧠 KI: boot function defined, readyState:", document.readyState);
  
  if (document.readyState === "loading") {
    console.log("🧠 KI: adding DOMContentLoaded listener");
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    console.log("🧠 KI: DOM already ready, booting immediately");
    boot();
  }
})();
