// Multi-KI IX Search Engine v2.0 - DEBUG VERSION 2025-04-22-20:45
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
        
        this.init();
    }

    // ========================================
    // API INDEXING FUNCTIONS
    // ========================================
    
    async fetchAllIndexes() {
        console.log('?? KI: fetchAllIndexes() called - Fetching indexes from API...');
        
        try {
            // Fetch all modules in parallel
            const [streamRes, libraryRes, liveRes, adsRes, tradingRes, blockchainRes] = await Promise.all([
                fetch('/api/ki-index/stream').then(r => r.ok ? r.json() : { items: [] }),
                fetch('/api/ki-index/library').then(r => r.ok ? r.json() : { items: [] }),
                fetch('/api/ki-index/live').then(r => r.ok ? r.json() : { items: [] }),
                fetch('/api/ki-index/advertising').then(r => r.ok ? r.json() : { items: [] }),
                fetch('/api/ki-index/trading').then(r => r.ok ? r.json() : { items: [] }),
                fetch('/api/ki-index/blockchain').then(r => r.ok ? r.json() : { items: [] })
            ]);
            
            // Transform and combine all documents
            const allDocs = [
                ...(streamRes.items || []).map(doc => ({ ...doc, source: doc.source || 'stream' })),
                ...(libraryRes.items || []).map(doc => ({ ...doc, source: doc.source || 'library' })),
                ...(liveRes.items || []).map(doc => ({ 
                    ...doc, 
                    source: 'live',
                    meta: { ...doc.meta, ...doc.metadata }
                })),
                ...(adsRes.items || []).map(doc => ({ ...doc, source: doc.source || 'advertising' })),
                ...(tradingRes.items || []).map(doc => ({ ...doc, source: doc.source || 'trading' })),
                ...(blockchainRes.items || []).map(doc => { 
                    console.log('?? KI: Transforming blockchain item:', doc);
                    const transformed = { 
                        ...doc, 
                        source: 'blockchain',
                        uid: doc.id || doc.uid,
                        meta: { ...doc.metadata }
                    };
                    console.log('?? KI: Transformed blockchain item:', transformed);
                    return transformed;
                })
            ];
            
            // Populate the canonical index map and preprocess documents
            this.index.clear();
            for (const doc of allDocs) {
                this.preprocessDoc(doc);
                this.index.set(doc.uid, doc);
            }
            
            this.list = allDocs;
            this.buildInvertedIndex();
            
            console.log(`?? KI: Loaded ${allDocs.length} items from API`);
            console.log(`  - Stream: ${streamRes.items?.length || 0}`);
            console.log(`  - Library: ${libraryRes.items?.length || 0}`);
            console.log(`  - Live: ${liveRes.items?.length || 0}`);
            console.log(`  - Ads: ${adsRes.items?.length || 0}`);
            console.log(`  - Trading: ${tradingRes.items?.length || 0}`);
            console.log(`  - Blockchain: ${blockchainRes.items?.length || 0}`);
            
            // Debug: Show what blockchain items look like after transformation
            const blockchainItems = allDocs.filter(doc => doc.source === 'blockchain');
            console.log('?? KI: Blockchain items after transformation:', blockchainItems.length);
            if (blockchainItems.length > 0) {
                console.log('?? KI: Sample blockchain item:', blockchainItems[0]);
            } else {
                console.log('?? KI: WARNING - No blockchain items found!');
            }
            
            // Debug: Show what live items look like after transformation  
            const liveItems = allDocs.filter(doc => doc.source === 'live');
            console.log('?? KI: Live items after transformation:', liveItems.length);
            if (liveItems.length > 0) {
                console.log('?? KI: Sample live item:', liveItems[0]);
            } else {
                console.log('?? KI: WARNING - No live items found!');
            }
            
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
        
        // Always use API indexing to ensure all sources are available
        console.log('?? KI: Using API indexing for all sources');
        console.log('?? KI: About to call fetchAllIndexes...');
        await this.fetchAllIndexes();
        console.log('?? KI: fetchAllIndexes completed');
        
        // Also try DOM indexing if on musicchain/demo pages for additional data
        const isMusicchainPage = window.location.pathname.includes('/musicchain');
        const isDemoPage = window.location.pathname.includes('/ki-search-demo');
        
        if (isMusicchainPage || isDemoPage) {
            console.log(`?? KI: ${isDemoPage ? 'Demo' : 'MusicChain'} page detected - adding DOM indexing`);
            try {
                const streamDocs = this.indexStreamFromTable();
                const liveDocs = this.indexLiveFromTable();
                const adsDocs = this.indexAdsFromTable();
                
                // Merge DOM data with API data, avoiding duplicates
                const domDocs = [...streamDocs, ...liveDocs, ...adsDocs];
                for (const doc of domDocs) {
                    if (!this.index.has(doc.uid)) {
                        this.preprocessDoc(doc);
                        this.index.set(doc.uid, doc);
                    }
                }
                
                this.list = Array.from(this.index.values());
                this.buildInvertedIndex();
                
                console.log(`?? KI: Ready with ${this.list.length} total events (API + DOM)`);
            } catch (error) {
                console.warn('?? KI: DOM indexing failed, using API data only:', error);
            }
        }
        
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
        const mccc = +m.mccc || 0;
        const fuel = +m.fuel || 0;
        const gas = +m.gas || 0;
        const play = +m.playtime || 0;
        const ts = +m.timestamp || 0;
        
        // Resource signal (positive only)
        const alpha = 1.0, beta = 0.4, gamma = 0.2;
        const R = alpha * mccc + beta * Math.max(0, -fuel) + gamma * Math.max(0, gas);
        
        // Engagement density
        const P = Math.log1p(Math.max(0, play));
        
        // Recency decay
        const nowTs = Math.floor(Date.now() / 1000);
        const rec = Math.exp(-Math.max(0, nowTs - ts) / this.TAU);
        
        // Heat calculation
        const heat = rec * this.tierWeight(m.tier) * 
                   (this.WR * Math.log1p(Math.max(0, R)) + this.WP * P) * 
                   diversity * penalty;
        
        return heat;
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

    // ========================================
    // 5) PERFORMANCE OPTIMIZATION
    // ========================================
    
    preprocessDoc(doc) {
        const m = doc.meta || {};
        
        // Cache numeric fields
        m.mccc = +m.mccc || 0;
        m.fuel = +m.fuel || 0;
        m.gas = +m.gas || 0;
        m.playtime = +m.playtime || 0;
        m.timestamp = +m.timestamp || 0;
        
        // Build search token string
        doc._tok = [
            doc.title,
            doc.subtitle,
            doc.description,
            ...(doc.tokens || []),
            m.listener,
            m.tier,
            m.genre,
            m.artist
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
            case 'source': return doc.source;
            case 'kind': return doc.kind;
            case 'title': return doc.title;
            case 'artist': return m.artist || '';
            case 'genre': return m.genre || doc.subtitle || '';
            case 'listener': return m.listener || '';
            case 'tier': return m.tier || '';
            case 'mccc': return m.mccc;
            case 'fuel': return m.fuel;
            case 'gas': return m.gas;
            case 'playtime': return m.playtime;
            case 'ts': return m.timestamp;
            case 'ix_id': return m.ix_id;
            case 'track_id': return m.track_id;
            case 'session_id': return m.session_id;
            default: return null;
        }
    }

    evalFilter(doc, filter) {
        const val = this.getField(doc, filter.field);
        if (filter.op === ':') {
            return String(val).toLowerCase().includes(String(filter.value).toLowerCase());
        }
        
        // Range handling
        if (filter.op === 'range') {
            const a = this.normalizeToTs(filter.a);
            const b = this.normalizeToTs(filter.b);
            const x = +val;
            return x >= a && x <= b;
        }
        
        const x = typeof val === 'number' ? val : (Number(val) || 0);
        const y = Number(filter.value);
        
        switch (filter.op) {
            case '>': return x > y;
            case '<': return x < y;
            case '>=': return x >= y;
            case '<=': return x <= y;
            case '=': return String(val).toLowerCase() === String(filter.value).toLowerCase() || x === y;
            case '!=': return !(String(val).toLowerCase() === String(filter.value).toLowerCase() || x === y);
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
        // Allow empty queries if source filter is specified (for viewing all items from a source)
        if (!query.trim() && !sourceFilter) {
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
            return groupedResults;
            
        } catch (error) {
            console.error('Search error:', error);
            this.resultsContainer.innerHTML = `
                <div class="ki-search-error">
                    ❌ Search failed: ${error.message}
                </div>
            `;
            return {};
        }
    }

    getCandidateSet(ast) {
        // Fast candidate selection using inverted index
        const candidateUids = new Set();
        
        // Find documents matching text terms
        if (ast.terms.length > 0) {
            const termSets = ast.terms.map(term => {
                const words = term.value.split(/\W+/).filter(w => w.length >= 3);
                if (words.length === 0) return new Set();
                
                const sets = words.map(word => this.invertedIndex.get(word) || new Set());
                return sets.reduce((a, b) => {
                    const intersection = new Set();
                    for (const item of a) {
                        if (b.has(item)) intersection.add(item);
                    }
                    return intersection;
                });
            });
            
            // Intersect all term sets
            const intersection = termSets.reduce((a, b) => {
                const result = new Set();
                for (const item of a) {
                    if (b.has(item)) result.add(item);
                }
                return result;
            }, new Set(this.index.keys()));
            
            for (const uid of intersection) {
                candidateUids.add(uid);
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

    calculateRiskScore(doc) {
        // Simple risk scoring based on document properties
        let riskScore = 0;
        const riskFactors = [];
        
        // Check for spam indicators
        if (doc.title && doc.title.length > 200) {
            riskScore += 2;
            riskFactors.push('long_title');
        }
        
        // Check for excessive metadata
        if (doc.meta && Object.keys(doc.meta).length > 20) {
            riskScore += 1;
            riskFactors.push('excessive_metadata');
        }
        
        // Check for suspicious timestamps
        if (doc.meta && doc.meta.timestamp) {
            const now = Date.now();
            const docTime = doc.meta.timestamp * 1000;
            const age = now - docTime;
            
            // Future timestamps are suspicious
            if (age < 0) {
                riskScore += 5;
                riskFactors.push('future_timestamp');
            }
            
            // Very old documents might be stale
            if (age > 365 * 24 * 60 * 60 * 1000) { // 1 year
                riskScore += 1;
                riskFactors.push('very_old');
            }
        }
        
        // Check for duplicate-like content
        if (doc.title && doc.title.includes('(copy)') || doc.title.includes('(duplicate)')) {
            riskScore += 3;
            riskFactors.push('duplicate_indicator');
        }
        
        return {
            score: riskScore,
            factors: riskFactors,
            level: riskScore >= 5 ? 'high' : riskScore >= 2 ? 'medium' : 'low'
        };
    }

    scoreCandidates(ast, candidates, sourceFilter = '') {
        const scoredResults = [];
        const tierWeights = this.tierWeights;
        
        for (const doc of candidates) {
            let score = 0;
            let heat = 0;
            
            // Apply source filter button
            if (sourceFilter && doc.source !== sourceFilter) continue;
            
            // Text term scoring
            if (ast.terms && ast.terms.length > 0) {
                for (const term of ast.terms) {
                    const termLower = term.toLowerCase();
                    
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
                        if (filter.operator === ':' && docTier.toLowerCase() === filter.value.toLowerCase()) {
                            score += tierWeights[filter.value] || 1;
                        }
                    } else if (filter.field === 'source') {
                        if (filter.operator === ':' && doc.source === filter.value) {
                            score += 5;
                        }
                    } else if (filter.field === 'mccc' || filter.field === 'fuel' || filter.field === 'gas') {
                        const fieldValue = doc.meta[filter.field] || 0;
                        if (filter.operator === '<' && fieldValue < parseFloat(filter.value)) {
                            score += 3;
                        } else if (filter.operator === '>' && fieldValue > parseFloat(filter.value)) {
                            score += 3;
                        } else if (filter.operator === ':' && fieldValue === parseFloat(filter.value)) {
                            score += 2;
                        }
                    }
                }
            }
            
            // NOT filters (exclude)
            if (ast.not && ast.not.length > 0) {
                let exclude = false;
                for (const notTerm of ast.not) {
                    const notLower = notTerm.toLowerCase();
                    if (doc.title && doc.title.toLowerCase().includes(notLower)) {
                        exclude = true;
                    }
                    if (doc.tokens) {
                        for (const token of doc.tokens) {
                            if (token.includes(notLower)) {
                                exclude = true;
                            }
                        }
                    }
                }
                if (exclude) continue;
            }
            
            // Calculate heat score (recent items get boost)
            const now = Date.now();
            const docAge = doc.meta.timestamp ? (now - doc.meta.timestamp * 1000) : 0;
            const daysOld = docAge / (1000 * 60 * 60 * 24);
            heat = Math.max(0, 1 - daysOld / 30); // Decay over 30 days
            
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
                    <button class="ki-search-close" onclick="kiSearch.close()">×</button>
                </div>
                <div class="ki-search-body">
                    <div class="ki-search-help">
                        <code>field:value field>num field:from..to "phrase" -not</code>
                    </div>
                    <input 
                        type="text" 
                        class="ki-search-input" 
                        placeholder="Advanced query: tier:gold mccc>0.001 source:stream..."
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
    }

    renderResultItem(item, sourceInfo) {
        const meta = item.meta || {};
        const ixData = this.renderIXData(meta, item._heat, item._risk, item._flags);
        const riskIndicator = item._risk > 0.5 ? '🚨' : item._risk > 0.2 ? '⚠️' : '✅';
        
        return `
            <div class="ki-search-item" onclick="kiSearch.navigateTo('${item.route}')">
                <div class="ki-search-item-main">
                    <div class="ki-search-item-title">
                        ${item.title}
                        <span class="ki-search-risk-indicator">${riskIndicator}</span>
                    </div>
                    <div class="ki-search-item-subtitle">${item.subtitle}</div>
                    <div class="ki-search-item-description">${item.description}</div>
                    ${item._flags.length > 0 ? `
                        <div class="ki-search-flags">
                            ${item._flags.map(flag => `<span class="ki-flag">${flag}</span>`).join('')}
                        </div>
                    ` : ''}
                </div>
                ${ixData}
            </div>
        `;
    }

    renderIXData(meta, heat, risk, flags) {
        if (!meta.ix_id && meta.mccc === undefined) {
            return '';
        }

        return `
            <div class="ki-search-ix-data">
                ${meta.tier ? `<span class="ki-tier ki-tier-${meta.tier.toLowerCase()}">${meta.tier}</span>` : ''}
                ${meta.mccc !== undefined ? `<span class="ki-mccc">💎 ${meta.mccc.toFixed(6)}</span>` : ''}
                ${meta.fuel !== undefined ? `<span class="ki-fuel">⛽ ${meta.fuel.toFixed(6)}</span>` : ''}
                ${meta.gas !== undefined ? `<span class="ki-gas">🛢️ ${meta.gas.toFixed(6)}</span>` : ''}
                <div class="ki-heat-score">🔥 ${heat.toFixed(3)}</div>
                ${risk > 0.1 ? `<div class="ki-risk-score">⚠️ ${(risk * 100).toFixed(0)}%</div>` : ''}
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
                uid: `live:session:${sessionId}`,
                source: "live",
                kind: "live_session",
                title: `Live Session #${sessionId} — ${row.dataset.host || 'Unknown Host'}`,
                subtitle: `${row.dataset.viewers || 0} viewers`,
                description: `${seconds}s watchtime`,
                tokens: tokens,
                meta: {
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
            
            const ixId = row.dataset.ixId;
            const viewId = row.dataset.viewId;
            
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
                uid: `ads:view:${viewId}`,
                source: "advertising",
                kind: "ad_view",
                title: `Ad View #${viewId} — ${row.dataset.advertiser || 'Unknown Advertiser'}`,
                subtitle: row.dataset.campaign || "Unknown Campaign",
                description: `${seconds}s viewed`,
                tokens: tokens,
                meta: {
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
        
        const rows = document.querySelectorAll("tr.ix-id-row");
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
            const trackTitleEl = row.querySelector(".gas-c-span"); // Track title in gas-c-span
            const genreEl = row.querySelector(".a-c-yellow"); // Genre link
            
            // Extract data from attributes (real numeric values)
            const tier = listenerCell?.dataset.tier || "Iron";
            const mccc = num(listenerCell?.dataset.mccc);
            const fuel = num(listenerCell?.dataset.fuel);
            const gas = num(listenerCell?.dataset.gas);
            const playtime = num(row.dataset.playtime);
            const timestamp = num(row.dataset.ts);
            
            // Build tokens from visible text
            const tokens = [
                row.dataset.listener || "",
                row.dataset.artist || "",
                trackTitleEl?.textContent?.trim() || "",
                genreEl?.textContent?.trim() || ""
            ].filter(Boolean).map(s => s.toLowerCase());
            
            return {
                uid: ix5 || `stream:ix2:${ix2}`, // Use IX5 as primary UID
                source: "stream",
                kind: "ix_event",
                title: `${trackTitleEl?.textContent?.trim() || 'Unknown Track'} — ${row.dataset.artist || 'Unknown Creator'}`,
                subtitle: genreEl?.textContent?.trim() || "Unknown Genre",
                description: `${playtime}s playtime`,
                tokens: tokens,
                meta: {
                    // IX identity system
                    ix1: num(ix1),           // UI rank (mutable)
                    ix2: ix2,                // Canonical ID (immutable)
                    ix5: ix5,                // Pentablock Core ID (immutable)
                    
                    // Event metadata
                    ix_id: num(ix2),
                    track_id: num(trackId),
                    listener: row.dataset.listener || "",
                    artist: row.dataset.artist || "",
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
      
      // Initialize the search engine
      console.log("🧠 KI: initializing search engine...");
      window.kiSearch.init().then(() => {
        console.log("✅ KI: window.kiSearch initialized and ready", window.kiSearch);
        
        // Verify assignment worked
        setTimeout(() => {
          console.log("🧠 KI: verification - window.kiSearch still:", typeof window.kiSearch);
          console.log("🧠 KI: total items loaded:", window.kiSearch.list.length);
        }, 100);
      }).catch(error => {
        console.error("❌ KI: initialization failed:", error);
      });
      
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
