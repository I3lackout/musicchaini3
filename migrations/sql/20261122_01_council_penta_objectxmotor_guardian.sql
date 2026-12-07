-- MusicChain Council V0.2 + Penta Nexus 5x5 + I3 ObjectXMotor + Guardian Idea Integrity Migration
-- Version: 20261122_01
-- Target: MariaDB 10.6+ / MySQL 8.0+ (Isolated Staging / Pre-Release Verification)
-- Non-destructive additive schema migration. DO NOT run on production without explicit approval.

CREATE TABLE IF NOT EXISTS council_idea_metadata (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    idea_id INT NOT NULL,
    author_id BIGINT NOT NULL,
    title VARCHAR(200) NOT NULL DEFAULT '',
    category VARCHAR(64) NOT NULL DEFAULT 'general',
    penta_dimension VARCHAR(64) NULL,
    penta_field VARCHAR(64) NULL,
    workflow_status VARCHAR(32) NOT NULL DEFAULT 'Submitted',
    publication_status VARCHAR(24) NOT NULL DEFAULT 'hidden',
    normalized_text TEXT NOT NULL,
    exact_hash VARCHAR(64) NOT NULL,
    semantic_vector_json JSON NOT NULL,
    current_version INT NOT NULL DEFAULT 1,
    primary_classification VARCHAR(32) NOT NULL DEFAULT 'ORIGINAL',
    ai_confidence DOUBLE NOT NULL DEFAULT 1.0,
    mission_eligible TINYINT(1) NOT NULL DEFAULT 0,
    prompt_injection_flagged TINYINT(1) NOT NULL DEFAULT 0,
    safety_categories_json JSON NOT NULL,
    invariant_conflicts_json JSON NOT NULL,
    schema_version VARCHAR(24) NOT NULL DEFAULT 'v1',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_council_idea_metadata_idea UNIQUE (idea_id),
    CONSTRAINT fk_council_idea_meta_idea FOREIGN KEY (idea_id) REFERENCES musicchain_level_idea(id) ON DELETE CASCADE,
    INDEX ix_council_idea_meta_author (author_id),
    INDEX ix_council_idea_meta_workflow (workflow_status),
    INDEX ix_council_idea_meta_publication (publication_status),
    INDEX ix_council_idea_meta_hash (exact_hash),
    INDEX ix_council_idea_meta_mission (mission_eligible)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS council_idea_versions (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    idea_id INT NOT NULL,
    previous_version_id INT NULL,
    source_revision_idea_id INT NULL,
    version_number INT NOT NULL DEFAULT 1,
    idea_text TEXT NOT NULL,
    reason_for_change TEXT NOT NULL,
    author_id BIGINT NOT NULL,
    approved_by_id BIGINT NULL,
    approval_timestamp DATETIME NULL,
    affected_rules_json JSON NOT NULL,
    test_evidence TEXT NOT NULL,
    effective_policy_version VARCHAR(64) NOT NULL DEFAULT 'council-policy-v0.2',
    status VARCHAR(24) NOT NULL DEFAULT 'active',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_council_idea_version_num UNIQUE (idea_id, version_number),
    CONSTRAINT fk_council_idea_versions_idea FOREIGN KEY (idea_id) REFERENCES musicchain_level_idea(id) ON DELETE CASCADE,
    INDEX ix_council_idea_ver_idea (idea_id),
    INDEX ix_council_idea_ver_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS council_idea_relationships (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    source_idea_id INT NOT NULL,
    target_idea_id INT NULL,
    target_rule_id VARCHAR(64) NULL,
    relationship_type VARCHAR(32) NOT NULL,
    confidence DOUBLE NOT NULL DEFAULT 1.0,
    explanation TEXT NOT NULL,
    detected_by VARCHAR(64) NOT NULL DEFAULT 'guardian-idea-integrity-v1.0',
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_council_idea_rel_triple UNIQUE (source_idea_id, target_idea_id, relationship_type),
    CONSTRAINT fk_council_idea_rel_source FOREIGN KEY (source_idea_id) REFERENCES musicchain_level_idea(id) ON DELETE CASCADE,
    INDEX ix_council_idea_rel_source (source_idea_id),
    INDEX ix_council_idea_rel_target (target_idea_id),
    INDEX ix_council_idea_rel_type (relationship_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS council_idea_analyses (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    idea_id INT NOT NULL,
    engine_version VARCHAR(64) NOT NULL DEFAULT 'guardian-idea-integrity-v1.0',
    analysis_status VARCHAR(32) NOT NULL DEFAULT 'completed',
    primary_classification VARCHAR(32) NOT NULL DEFAULT 'ORIGINAL',
    confidence DOUBLE NOT NULL DEFAULT 1.0,
    matched_idea_id INT NULL,
    similarity_score DOUBLE NOT NULL DEFAULT 0.0,
    explanation TEXT NOT NULL,
    comparison_report_json JSON NOT NULL,
    candidates_evaluated_json JSON NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_council_idea_analyses_idea FOREIGN KEY (idea_id) REFERENCES musicchain_level_idea(id) ON DELETE CASCADE,
    INDEX ix_council_idea_analyses_idea (idea_id),
    INDEX ix_council_idea_analyses_status (analysis_status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS guardian_decision_audits (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    domain VARCHAR(32) NOT NULL DEFAULT 'council_idea',
    target_id INT NOT NULL,
    action VARCHAR(64) NOT NULL,
    actor_user_id BIGINT NULL,
    actor_role VARCHAR(32) NOT NULL DEFAULT 'guardian_engine',
    previous_state_json JSON NOT NULL,
    new_state_json JSON NOT NULL,
    reason TEXT NOT NULL,
    entry_hash VARCHAR(64) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_guardian_decision_domain_target (domain, target_id),
    INDEX ix_guardian_decision_action (action),
    INDEX ix_guardian_decision_hash (entry_hash)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS thermodynamic_objects (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    domain VARCHAR(32) NOT NULL,
    object_key VARCHAR(96) NOT NULL,
    display_name VARCHAR(160) NOT NULL DEFAULT '',
    current_level INT NULL,
    current_state VARCHAR(32) NOT NULL DEFAULT 'Neutral',
    energy_score DOUBLE NULL,
    momentum_score DOUBLE NULL,
    stability_score DOUBLE NULL,
    is_available TINYINT(1) NOT NULL DEFAULT 1,
    is_provisional TINYINT(1) NOT NULL DEFAULT 0,
    rule_version VARCHAR(32) NOT NULL DEFAULT 'objectxmotor-v1.0',
    last_evaluated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_thermo_object_domain_key UNIQUE (domain, object_key),
    INDEX ix_thermo_obj_domain (domain),
    INDEX ix_thermo_obj_level (current_level)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS thermodynamic_snapshots (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    thermo_object_id INT NOT NULL,
    domain VARCHAR(32) NOT NULL,
    object_key VARCHAR(96) NOT NULL,
    thermal_level INT NULL,
    thermal_state VARCHAR(32) NOT NULL DEFAULT 'Neutral',
    energy_score DOUBLE NULL,
    momentum_score DOUBLE NULL,
    momentum_index DOUBLE NULL,
    stability_score DOUBLE NULL,
    window_days INT NOT NULL DEFAULT 13,
    hysteresis_applied TINYINT(1) NOT NULL DEFAULT 0,
    is_available TINYINT(1) NOT NULL DEFAULT 1,
    is_provisional TINYINT(1) NOT NULL DEFAULT 0,
    explanation TEXT NOT NULL,
    metrics_hash VARCHAR(64) NOT NULL DEFAULT '',
    raw_metrics_json JSON NOT NULL,
    rule_version VARCHAR(32) NOT NULL DEFAULT 'objectxmotor-v1.0',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_thermo_snap_object FOREIGN KEY (thermo_object_id) REFERENCES thermodynamic_objects(id) ON DELETE CASCADE,
    INDEX ix_thermo_snap_domain_key (domain, object_key),
    INDEX ix_thermo_snap_created (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS penta_dimensions (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    slug VARCHAR(64) NOT NULL,
    dimension_index INT NOT NULL DEFAULT 1,
    name VARCHAR(120) NOT NULL,
    weight DOUBLE NOT NULL DEFAULT 0.20,
    description TEXT NOT NULL,
    is_enabled TINYINT(1) NOT NULL DEFAULT 1,
    methodology_version VARCHAR(32) NOT NULL DEFAULT 'penta-nexus-v1.0',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_penta_dimension_slug UNIQUE (slug)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS penta_fields (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    dimension_slug VARCHAR(64) NOT NULL,
    field_slug VARCHAR(64) NOT NULL,
    name VARCHAR(120) NOT NULL,
    weight DOUBLE NOT NULL DEFAULT 0.20,
    primary_signal_source VARCHAR(160) NOT NULL,
    availability_status VARCHAR(24) NOT NULL DEFAULT 'verified',
    methodology_version VARCHAR(32) NOT NULL DEFAULT 'penta-nexus-v1.0',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_penta_dim_field_slug UNIQUE (dimension_slug, field_slug),
    CONSTRAINT uq_penta_field_signal_source UNIQUE (primary_signal_source),
    INDEX ix_penta_fields_dim (dimension_slug)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS penta_evaluations (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    dimension_slug VARCHAR(64) NOT NULL,
    field_slug VARCHAR(64) NOT NULL,
    availability_status VARCHAR(24) NOT NULL DEFAULT 'verified',
    i3_integrity_score DOUBLE NULL,
    i3_impact_score DOUBLE NULL,
    i3_improvement_score DOUBLE NULL,
    composite_score DOUBLE NULL,
    thermal_level INT NULL,
    thermal_state VARCHAR(32) NOT NULL DEFAULT 'Neutral',
    explanation TEXT NOT NULL,
    source_metrics_json JSON NOT NULL,
    methodology_version VARCHAR(32) NOT NULL DEFAULT 'penta-nexus-v1.0',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_penta_eval_dim_field (dimension_slug, field_slug),
    INDEX ix_penta_eval_created (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS community_maturity_snapshots (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    current_stage VARCHAR(16) NOT NULL DEFAULT 'M0',
    current_stage_level INT NOT NULL DEFAULT 0,
    total_registered_users INT NOT NULL DEFAULT 0,
    eligible_active_members INT NOT NULL DEFAULT 0,
    excluded_inactive_or_unverified INT NOT NULL DEFAULT 0,
    tier_counts_json JSON NOT NULL,
    tier_ratios_json JSON NOT NULL,
    activity_window_days INT NOT NULL DEFAULT 30,
    qualification_period_days INT NOT NULL DEFAULT 13,
    financial_authority_granted TINYINT(1) NOT NULL DEFAULT 0,
    policy_version VARCHAR(32) NOT NULL DEFAULT 'council-v0.2',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_comm_maturity_stage (current_stage),
    INDEX ix_comm_maturity_created (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS council_progress_snapshots (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    nexus_level INT NOT NULL DEFAULT 0,
    maturity_stage VARCHAR(16) NOT NULL DEFAULT 'M0',
    highest_achieved_level INT NOT NULL DEFAULT 0,
    highest_achieved_code VARCHAR(16) NOT NULL DEFAULT 'C0',
    active_authority_level INT NOT NULL DEFAULT 0,
    active_authority_code VARCHAR(16) NOT NULL DEFAULT 'C0',
    authority_condition VARCHAR(24) NOT NULL DEFAULT 'Active',
    condition_reason TEXT NOT NULL,
    recovery_requirements_json JSON NOT NULL,
    policy_version VARCHAR(32) NOT NULL DEFAULT 'council-v0.2',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_council_prog_created (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS council_voting_eligibility_snapshots (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    proposal_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    verified_tier VARCHAR(32) NOT NULL DEFAULT 'Iron',
    is_eligible TINYINT(1) NOT NULL DEFAULT 0,
    ineligible_reason VARCHAR(255) NOT NULL DEFAULT '',
    bounded_voting_weight DOUBLE NOT NULL DEFAULT 0.0,
    wealth_cap_applied TINYINT(1) NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_council_vote_elig_prop_user UNIQUE (proposal_id, user_id),
    INDEX ix_council_vote_elig_prop (proposal_id),
    INDEX ix_council_vote_elig_user (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
