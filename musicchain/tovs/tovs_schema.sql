-- =====================================================
-- MusicChain Tri-Origin Value System (TOVS) Schema
-- =====================================================
-- Core economic cognition system for multi-layer influence tracking
-- Author: MusicChain Economic Architecture Team
-- Version: 1.0
-- =====================================================

-- =====================================================
-- 1. CORE IDENTITY & GOVERNANCE LAYER
-- =====================================================

CREATE TABLE users (
    user_id SERIAL PRIMARY KEY,
    username VARCHAR(255) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE,
    badge VARCHAR(50) DEFAULT 'Iron',
    
    -- Economic State
    itc_balance DECIMAL(20,8) DEFAULT 0.0,
    mccc_balance DECIMAL(20,8) DEFAULT 0.0,
    fuel_balance DECIMAL(20,8) DEFAULT 0.0,
    gas_balance DECIMAL(20,8) DEFAULT 0.0,
    
    -- Influence Metrics (cached for performance)
    uis_score_cached DECIMAL(20,8) DEFAULT 0.0,
    itc_influence_efficiency DECIMAL(20,8) DEFAULT 0.0,
    
    -- Governance State
    governance_weight DECIMAL(20,8) DEFAULT 0.0,
    high_society_rank INTEGER DEFAULT 0,
    
    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    -- Constraints
    CONSTRAINT valid_badge CHECK (badge IN ('Iron', 'Bronze', 'Silver', 'Gold', 'Platinum', 'Emerald', 'Diamond', 'Saphir', 'Pearl'))
);

-- =====================================================
-- 2. RAW INTERACTION LAYER (OFF-CHAIN + BRIDGE INPUT)
-- =====================================================

CREATE TABLE ix3_events (
    event_id BIGSERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(user_id),
    
    -- Event Classification
    event_type VARCHAR(50) NOT NULL,
    event_category VARCHAR(50) NOT NULL,
    
    -- Raw Economic Values (before tier multipliers)
    mccc_raw DECIMAL(20,8) DEFAULT 0.0,
    fuel_raw DECIMAL(20,8) DEFAULT 0.0,
    gas_raw DECIMAL(20,8) DEFAULT 0.0,
    
    -- Tier-Adjusted Values (after membership multipliers)
    mccc_tiered DECIMAL(20,8) DEFAULT 0.0,
    fuel_tiered DECIMAL(20,8) DEFAULT 0.0,
    gas_tiered DECIMAL(20,8) DEFAULT 0.0,
    
    -- Context Information
    target_user_id INTEGER REFERENCES users(user_id),
    track_id INTEGER,
    session_id VARCHAR(255),
    
    -- Event Metadata
    weight_raw DECIMAL(20,8) DEFAULT 1.0,
    weight_tiered DECIMAL(20,8) DEFAULT 1.0,
    user_tier_at_event VARCHAR(50),
    
    -- Timestamps
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    processed_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    -- Constraints
    CONSTRAINT valid_event_type CHECK (event_type IN (
        'like', 'boost', 'follow', 'download', 'comment', 'stalk', 'hugg', 
        'promote', 'collab_request', 'inspire', 'propose_trade', 'favourite',
        'mentor', 'send_gift', 'remix_request', 'mindblown', 'peek',
        'playtime', 'love', 'tip', 'forge', 'bridge_conversion'
    ))
);

-- =====================================================
-- 3. CONVERSION LAYER (IX3 → ITC TRANSFORMATION)
-- =====================================================

CREATE TABLE ix3_blocks (
    block_id BIGSERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(user_id),
    
    -- Block Classification
    block_type VARCHAR(20) NOT NULL,
    block_level INTEGER NOT NULL,
    
    -- Input Resources (from IX3 events)
    mccc_in DECIMAL(20,8) DEFAULT 0.0,
    fuel_in DECIMAL(20,8) DEFAULT 0.0,
    gas_in DECIMAL(20,8) DEFAULT 0.0,
    
    -- Output Resources (ITC generated)
    itc_out DECIMAL(20,8) DEFAULT 0.0,
    
    -- Conversion Costs
    fuel_cost DECIMAL(20,8) DEFAULT 0.0,
    gas_cost DECIMAL(20,8) DEFAULT 0.0,
    
    -- Conversion Metrics
    conversion_rate_snapshot DECIMAL(20,8) DEFAULT 0.0,
    efficiency_score DECIMAL(20,8) DEFAULT 0.0,
    
    -- Block Metadata
    parent_block_id BIGINT REFERENCES ix3_blocks(block_id),
    proof_hash VARCHAR(255),
    merkle_root VARCHAR(255),
    
    -- Timestamps
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    confirmed_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    -- Constraints
    CONSTRAINT valid_block_type CHECK (block_type IN ('subblock', 'i3', 'main')),
    CONSTRAINT valid_block_level CHECK (block_level BETWEEN 1 AND 3)
);

-- =====================================================
-- 4. SEMANTIC COMPRESSION LAYER (CHUNKS)
-- =====================================================

CREATE TABLE chunks (
    chunk_id BIGSERIAL PRIMARY KEY,
    chunk_epoch_id VARCHAR(255) NOT NULL,
    
    -- Chunk State (snapshot-based, not cumulative)
    total_itc_at_snapshot DECIMAL(20,8) NOT NULL,
    total_ix3_value DECIMAL(20,8) NOT NULL,
    total_mccc_in_system DECIMAL(20,8) DEFAULT 0.0,
    
    -- Chunk Activation Window
    activation_window_start TIMESTAMP WITH TIME ZONE NOT NULL,
    activation_window_end TIMESTAMP WITH TIME ZONE NOT NULL,
    
    -- Chunk Metrics
    chunk_density_factor DECIMAL(20,8) DEFAULT 0.0,
    governance_weight_total DECIMAL(20,8) DEFAULT 0.0,
    
    -- Chunk Metadata
    chunk_hash VARCHAR(255),
    previous_chunk_id BIGINT REFERENCES chunks(chunk_id),
    
    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    finalized_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    -- Constraints
    CONSTRAINT valid_window CHECK (activation_window_end > activation_window_start)
);

-- =====================================================
-- 5. ATTRIBUTION LAYER (HIGH SOCIETY OWNERSHIP MATRIX)
-- =====================================================

CREATE TABLE chunk_attribution (
    attribution_id BIGSERIAL PRIMARY KEY,
    chunk_id BIGINT REFERENCES chunks(chunk_id),
    user_id INTEGER REFERENCES users(user_id),
    
    -- Role Classification
    role VARCHAR(20) NOT NULL,
    
    -- Contribution Scoring
    contribution_score DECIMAL(20,8) DEFAULT 0.0,
    share_percent DECIMAL(20,8) DEFAULT 0.0,
    
    -- ITC Attribution
    itc_attributed DECIMAL(20,8) DEFAULT 0.0,
    
    -- Source Attribution (which IX3 events contributed)
    source_event_ids BIGINT[],
    source_block_ids BIGINT[],
    
    -- Attribution Metrics
    influence_weight DECIMAL(20,8) DEFAULT 0.0,
    governance_power DECIMAL(20,8) DEFAULT 0.0,
    
    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    -- Constraints
    CONSTRAINT valid_role CHECK (role IN ('activist', 'creator', 'chain')),
    CONSTRAINT valid_share CHECK (share_percent BETWEEN 0 AND 100)
);

-- =====================================================
-- 6. GOVERNANCE SNAPSHOT LAYER (ANTI-INFLATION CONTROL)
-- =====================================================

CREATE TABLE governance_snapshots (
    snapshot_id BIGSERIAL PRIMARY KEY,
    chunk_id BIGINT REFERENCES chunks(chunk_id),
    
    -- System State at Snapshot
    total_itc_locked DECIMAL(20,8) NOT NULL,
    total_chunks_active INTEGER DEFAULT 0,
    system_density_factor DECIMAL(20,8) NOT NULL,
    
    -- Economic Health Metrics
    inflation_rate DECIMAL(20,8) DEFAULT 0.0,
    governance_efficiency DECIMAL(20,8) DEFAULT 0.0,
    
    -- UIS Distribution Metrics
    uis_total DECIMAL(20,8) DEFAULT 0.0,
    uis_gini_coefficient DECIMAL(20,8) DEFAULT 0.0,
    
    -- Snapshot Metadata
    snapshot_hash VARCHAR(255),
    epoch_identifier VARCHAR(255),
    
    -- Timestamps
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    -- Constraints
    CONSTRAINT positive_density CHECK (system_density_factor > 0)
);

-- =====================================================
-- 7. UNIFIED INFLIGENCE SCORE (UIS) CALCULATION TABLE
-- =====================================================

CREATE TABLE uis_scores (
    score_id BIGSERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(user_id),
    chunk_id BIGINT REFERENCES chunks(chunk_id),
    
    -- Tri-Origin Components
    off_chain_impact DECIMAL(20,8) DEFAULT 0.0,      -- α component
    bridge_impact DECIMAL(20,8) DEFAULT 0.0,        -- β component  
    on_chain_impact DECIMAL(20,8) DEFAULT 0.0,      -- γ component
    
    -- Weight Coefficients (must sum to 1.0)
    alpha_weight DECIMAL(20,8) DEFAULT 0.333,
    beta_weight DECIMAL(20,8) DEFAULT 0.333,
    gamma_weight DECIMAL(20,8) DEFAULT 0.334,
    
    -- Final UIS Score
    uis_score DECIMAL(20,8) DEFAULT 0.0,
    
    -- Influence Metrics
    uis_percentile DECIMAL(5,2) DEFAULT 0.0,
    governance_rank INTEGER DEFAULT 0,
    
    -- Timestamps
    calculated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    -- Constraints
    CONSTRAINT weights_sum_to_one CHECK (
        (alpha_weight + beta_weight + gamma_weight) BETWEEN 0.99 AND 1.01
    )
);

-- =====================================================
-- 8. ITC INFLUENCE EFFICIENCY (IIE) METRICS
-- =====================================================

CREATE TABLE itc_efficiency_metrics (
    metric_id BIGSERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(user_id),
    
    -- Efficiency Calculations
    itc_balance DECIMAL(20,8) NOT NULL,
    uis_score DECIMAL(20,8) NOT NULL,
    itc_influence_efficiency DECIMAL(20,8) NOT NULL,
    
    -- Comparative Metrics
    efficiency_percentile DECIMAL(5,2) DEFAULT 0.0,
    efficiency_rank INTEGER DEFAULT 0,
    
    -- System Context
    system_avg_efficiency DECIMAL(20,8) DEFAULT 0.0,
    system_median_efficiency DECIMAL(20,8) DEFAULT 0.0,
    
    -- Timestamps
    calculated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    -- Constraints
    CONSTRAINT positive_efficiency CHECK (itc_influence_efficiency >= 0)
);

-- =====================================================
-- INDEXES FOR PERFORMANCE
-- =====================================================

-- User table indexes
CREATE INDEX idx_users_badge ON users(badge);
CREATE INDEX idx_users_itc_balance ON users(itc_balance);
CREATE INDEX idx_users_uis_score ON users(uis_score_cached);

-- IX3 Events indexes  
CREATE INDEX idx_ix3_events_user_timestamp ON ix3_events(user_id, timestamp);
CREATE INDEX idx_ix3_events_type_category ON ix3_events(event_type, event_category);
CREATE INDEX idx_ix3_events_processed ON ix3_events(processed_at);

-- IX3 Blocks indexes
CREATE INDEX idx_ix3_blocks_user_type ON ix3_blocks(user_id, block_type);
CREATE INDEX idx_ix3_blocks_timestamp ON ix3_blocks(timestamp);
CREATE INDEX idx_ix3_blocks_parent ON ix3_blocks(parent_block_id);

-- Chunks indexes
CREATE INDEX idx_chunks_epoch ON chunks(chunk_epoch_id);
CREATE INDEX idx_chunks_window ON chunks(activation_window_start, activation_window_end);
CREATE INDEX idx_chunks_created ON chunks(created_at);

-- Chunk Attribution indexes
CREATE INDEX idx_chunk_attribution_chunk_user ON chunk_attribution(chunk_id, user_id);
CREATE INDEX idx_chunk_attribution_role ON chunk_attribution(role);
CREATE INDEX idx_chunk_attribution_share ON chunk_attribution(share_percent);

-- Governance Snapshots indexes
CREATE INDEX idx_governance_snapshots_timestamp ON governance_snapshots(timestamp);
CREATE INDEX idx_governance_snapshots_density ON governance_snapshots(system_density_factor);

-- UIS Scores indexes
CREATE INDEX idx_uis_scores_user_chunk ON uis_scores(user_id, chunk_id);
CREATE INDEX idx_uis_scores_score ON uis_scores(uis_score);
CREATE INDEX idx_uis_scores_percentile ON uis_scores(uis_percentile);

-- ITC Efficiency indexes
CREATE INDEX idx_itc_efficiency_user ON itc_efficiency_metrics(user_id);
CREATE INDEX idx_itc_efficiency_efficiency ON itc_efficiency_metrics(itc_influence_efficiency);
CREATE INDEX idx_itc_efficiency_percentile ON itc_efficiency_metrics(efficiency_percentile);

-- =====================================================
-- VIEWS FOR ANALYTICS
-- =====================================================

-- User Influence Summary View
CREATE VIEW user_influence_summary AS
SELECT 
    u.user_id,
    u.username,
    u.badge,
    u.itc_balance,
    u.uis_score_cached,
    u.itc_influence_efficiency,
    u.governance_weight,
    u.high_society_rank,
    
    -- Chunk ownership summary
    COALESCE(ca.total_chunks_owned, 0) as chunks_owned,
    COALESCE(ca.total_share_percent, 0.0) as total_chunk_share,
    
    -- Recent activity summary
    COALESCE(recent.recent_events, 0) as recent_events_count,
    COALESCE(recent.recent_blocks, 0) as recent_blocks_count,
    
    -- Timestamps
    u.updated_at as last_updated
    
FROM users u
LEFT JOIN (
    SELECT 
        user_id,
        COUNT(*) as total_chunks_owned,
        SUM(share_percent) as total_share_percent
    FROM chunk_attribution 
    GROUP BY user_id
) ca ON u.user_id = ca.user_id
LEFT JOIN (
    SELECT 
        user_id,
        COUNT(*) FILTER (WHERE timestamp > NOW() - INTERVAL '24 hours') as recent_events,
        COUNT(*) FILTER (WHERE confirmed_at > NOW() - INTERVAL '24 hours') as recent_blocks
    FROM (
        SELECT user_id, timestamp, NULL as confirmed_at FROM ix3_events
        UNION ALL
        SELECT user_id, NULL as timestamp, confirmed_at FROM ix3_blocks
    ) combined
    GROUP BY user_id
) recent ON u.user_id = recent.user_id;

-- System Health Overview View
CREATE VIEW system_health_overview AS
SELECT 
    -- Current system state
    (SELECT COUNT(*) FROM users) as total_users,
    (SELECT SUM(itc_balance) FROM users) as total_itc_supply,
    (SELECT SUM(mccc_balance) FROM users) as total_mccc_supply,
    
    -- Chunk system state
    (SELECT COUNT(*) FROM chunks WHERE activation_window_end > NOW()) as active_chunks,
    (SELECT AVG(system_density_factor) FROM governance_snapshots WHERE timestamp > NOW() - INTERVAL '24 hours') as current_density,
    
    -- Governance metrics
    (SELECT AVG(uis_score_cached) FROM users WHERE uis_score_cached > 0) as avg_uis_score,
    (SELECT AVG(itc_influence_efficiency) FROM users WHERE itc_influence_efficiency > 0) as avg_efficiency,
    
    -- Recent activity
    (SELECT COUNT(*) FROM ix3_events WHERE timestamp > NOW() - INTERVAL '24 hours') as daily_events,
    (SELECT COUNT(*) FROM ix3_blocks WHERE confirmed_at > NOW() - INTERVAL '24 hours') as daily_blocks,
    
    -- Timestamp
    NOW() as snapshot_timestamp;

-- =====================================================
-- STORED PROCEDURES FOR UIS CALCULATION
-- =====================================================

-- Calculate UIS Score for User in Specific Chunk
CREATE OR REPLACE FUNCTION calculate_user_uis(
    p_user_id INTEGER,
    p_chunk_id BIGINT,
    p_alpha_weight DECIMAL DEFAULT 0.333,
    p_beta_weight DECIMAL DEFAULT 0.333,
    p_gamma_weight DECIMAL DEFAULT 0.334
) RETURNS DECIMAL AS $$
DECLARE
    v_off_chain_impact DECIMAL;
    v_bridge_impact DECIMAL;
    v_on_chain_impact DECIMAL;
    v_uis_score DECIMAL;
BEGIN
    -- Calculate Off-Chain Impact (α component)
    -- Sum of tier-adjusted IX3 events in chunk window
    SELECT COALESCE(SUM(mccc_tiered + fuel_tiered + gas_tiered), 0)
    INTO v_off_chain_impact
    FROM ix3_events ie
    JOIN chunks c ON ie.timestamp BETWEEN c.activation_window_start AND c.activation_window_end
    WHERE ie.user_id = p_user_id AND c.chunk_id = p_chunk_id;
    
    -- Calculate Bridge Impact (β component)  
    -- ITC generated from IX3 blocks in chunk window
    SELECT COALESCE(SUM(itc_out), 0)
    INTO v_bridge_impact
    FROM ix3_blocks ib
    JOIN chunks c ON ib.confirmed_at BETWEEN c.activation_window_start AND c.activation_window_end
    WHERE ib.user_id = p_user_id AND c.chunk_id = p_chunk_id;
    
    -- Calculate On-Chain Impact (γ component)
    -- Governance weight from chunk attribution
    SELECT COALESCE(SUM(governance_power), 0)
    INTO v_on_chain_impact
    FROM chunk_attribution ca
    WHERE ca.user_id = p_user_id AND ca.chunk_id = p_chunk_id;
    
    -- Calculate final UIS score
    v_uis_score := (v_off_chain_impact * p_alpha_weight) + 
                  (v_bridge_impact * p_beta_weight) + 
                  (v_on_chain_impact * p_gamma_weight);
    
    -- Store the calculation
    INSERT INTO uis_scores (
        user_id, chunk_id, off_chain_impact, bridge_impact, on_chain_impact,
        alpha_weight, beta_weight, gamma_weight, uis_score
    ) VALUES (
        p_user_id, p_chunk_id, v_off_chain_impact, v_bridge_impact, v_on_chain_impact,
        p_alpha_weight, p_beta_weight, p_gamma_weight, v_uis_score
    ) ON CONFLICT (user_id, chunk_id) DO UPDATE SET
        off_chain_impact = EXCLUDED.off_chain_impact,
        bridge_impact = EXCLUDED.bridge_impact,
        on_chain_impact = EXCLUDED.on_chain_impact,
        uis_score = EXCLUDED.uis_score,
        calculated_at = NOW();
    
    RETURN v_uis_score;
END;
$$ LANGUAGE plpgsql;

-- Calculate ITC Influence Efficiency for User
CREATE OR REPLACE FUNCTION calculate_itc_efficiency(p_user_id INTEGER) RETURNS DECIMAL AS $$
DECLARE
    v_itc_balance DECIMAL;
    v_uis_score DECIMAL;
    v_efficiency DECIMAL;
BEGIN
    -- Get current values
    SELECT itc_balance, uis_score_cached
    INTO v_itc_balance, v_uis_score
    FROM users
    WHERE user_id = p_user_id;
    
    -- Calculate efficiency (handle zero division)
    IF v_itc_balance > 0 THEN
        v_efficiency := v_uis_score / v_itc_balance;
    ELSE
        v_efficiency := 0;
    END IF;
    
    -- Store the metric
    INSERT INTO itc_efficiency_metrics (
        user_id, itc_balance, uis_score, itc_influence_efficiency
    ) VALUES (
        p_user_id, v_itc_balance, v_uis_score, v_efficiency
    ) ON CONFLICT (user_id) DO UPDATE SET
        itc_balance = EXCLUDED.itc_balance,
        uis_score = EXCLUDED.uis_score,
        itc_influence_efficiency = EXCLUDED.itc_influence_efficiency,
        calculated_at = NOW();
    
    -- Update cached value in users table
    UPDATE users SET 
        itc_influence_efficiency = v_efficiency,
        updated_at = NOW()
    WHERE user_id = p_user_id;
    
    RETURN v_efficiency;
END;
$$ LANGUAGE plpgsql;

-- =====================================================
-- TRIGGERS FOR AUTOMATIC UPDATES
-- =====================================================

-- Update user UIS score when new attribution is recorded
CREATE OR REPLACE FUNCTION trigger_update_uis_score() RETURNS TRIGGER AS $$
BEGIN
    -- Recalculate UIS for the affected user and chunk
    PERFORM calculate_user_uis(NEW.user_id, NEW.chunk_id);
    
    -- Update cached UIS in users table (take latest)
    UPDATE users SET 
        uis_score_cached = sub.latest_uis,
        updated_at = NOW()
    FROM (
        SELECT user_id, uis_score as latest_uis
        FROM uis_scores 
        WHERE user_id = NEW.user_id 
        ORDER BY calculated_at DESC 
        LIMIT 1
    ) sub
    WHERE users.user_id = sub.user_id;
    
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER on_chunk_attribution_insert
    AFTER INSERT ON chunk_attribution
    FOR EACH ROW
    EXECUTE FUNCTION trigger_update_uis_score();

-- Update ITC efficiency when user balance changes
CREATE OR REPLACE FUNCTION trigger_update_itc_efficiency() RETURNS TRIGGER AS $$
BEGIN
    -- Recalculate efficiency for the user
    PERFORM calculate_itc_efficiency(NEW.user_id);
    
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER on_user_balance_change
    AFTER UPDATE OF itc_balance, uis_score_cached ON users
    FOR EACH ROW
    WHEN (OLD.itc_balance IS DISTINCT FROM NEW.itc_balance OR 
          OLD.uis_score_cached IS DISTINCT FROM NEW.uis_score_cached)
    EXECUTE FUNCTION trigger_update_itc_efficiency();

-- =====================================================
-- COMMENTS FOR DOCUMENTATION
-- =====================================================

COMMENT ON TABLE users IS 'Core user identity and governance state with cached influence metrics';
COMMENT ON TABLE ix3_events IS 'Raw interaction events with tier-adjusted economic values';
COMMENT ON TABLE ix3_blocks IS 'IX3 conversion blocks transforming economic resources to ITC';
COMMENT ON TABLE chunks IS 'Semantic compression snapshots of system economic state';
COMMENT ON TABLE chunk_attribution IS 'High society ownership matrix mapping users to chunk influence';
COMMENT ON TABLE governance_snapshots IS 'Anti-inflation control system with system density metrics';
COMMENT ON TABLE uis_scores IS 'Unified Influence Score calculations with tri-origin components';
COMMENT ON TABLE itc_efficiency_metrics IS 'ITC Influence Efficiency metrics measuring power per token';

COMMENT ON FUNCTION calculate_user_uis IS 'Calculate UIS score combining off-chain, bridge, and on-chain impacts';
COMMENT ON FUNCTION calculate_itc_efficiency IS 'Calculate ITC Influence Efficiency (UIS/ITC ratio)';

-- =====================================================
-- SAMPLE DATA FOR TESTING (Optional)
-- =====================================================

-- This section can be uncommented for development/testing
-- INSERT INTO users (username, badge, itc_balance) VALUES 
--     ('alice', 'Gold', 1000.0),
--     ('bob', 'Silver', 500.0),
--     ('charlie', 'Bronze', 250.0);

-- =====================================================
-- SCHEMA VERSIONING
-- =====================================================

CREATE TABLE schema_version (
    version VARCHAR(20) PRIMARY KEY,
    description TEXT,
    applied_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

INSERT INTO schema_version (version, description) 
VALUES ('1.0', 'Initial TOVS schema implementation');
