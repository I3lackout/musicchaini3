-- Phase 1 Security, Account Fusion, EventChain & I3 Guardian Migration
-- Version: 20261118_01
-- Target: MariaDB 10.6+ / MySQL 8.0+ (Isolated Staging / Pre-Release Verification)
-- DO NOT run on production without backup & explicit approval.

CREATE TABLE IF NOT EXISTS reward_idempotency_keys (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    scope VARCHAR(64) NOT NULL,
    idempotency_key VARCHAR(160) NOT NULL,
    user_id BIGINT NOT NULL,
    event_type VARCHAR(64) NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'claimed',
    payload_json JSON NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_reward_idempotency_scope_key UNIQUE (scope, idempotency_key),
    INDEX ix_reward_idempotency_scope (scope),
    INDEX ix_reward_idempotency_user_id (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS account_fusion_audits (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    primary_user_id BIGINT NOT NULL,
    secondary_user_id BIGINT NOT NULL,
    transferred_json JSON NOT NULL,
    deduplicated_json JSON NOT NULL,
    reason VARCHAR(64) NOT NULL DEFAULT 'phone_email_fusion',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_account_fusion_pair UNIQUE (primary_user_id, secondary_user_id),
    INDEX ix_account_fusion_primary (primary_user_id),
    INDEX ix_account_fusion_secondary (secondary_user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS event_badge_awards (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    collection_slug VARCHAR(64) NOT NULL,
    badge_code VARCHAR(32) NOT NULL,
    serial_number INT NOT NULL,
    is_featured TINYINT(1) NOT NULL DEFAULT 0,
    show_in_musicchain TINYINT(1) NOT NULL DEFAULT 1,
    show_in_stream TINYINT(1) NOT NULL DEFAULT 1,
    awarded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_event_badge_code UNIQUE (badge_code),
    CONSTRAINT uq_event_badge_user_collection UNIQUE (user_id, collection_slug),
    CONSTRAINT uq_event_badge_collection_serial UNIQUE (collection_slug, serial_number),
    CONSTRAINT chk_event_badge_serial CHECK (serial_number >= 1),
    INDEX ix_event_badge_user (user_id),
    INDEX ix_event_badge_collection (collection_slug)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS event_badge_audit_journal (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    event_type VARCHAR(64) NOT NULL,
    actor_user_id BIGINT NOT NULL,
    payload_json JSON NOT NULL,
    prev_hash VARCHAR(64) NOT NULL,
    entry_hash VARCHAR(64) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_event_badge_audit_hash UNIQUE (entry_hash),
    INDEX ix_event_badge_audit_type (event_type),
    INDEX ix_event_badge_audit_actor (actor_user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS trading_event_participations (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    event_id VARCHAR(64) NOT NULL,
    trade_id VARCHAR(64) NOT NULL,
    user_a_id BIGINT NOT NULL,
    user_b_id BIGINT NOT NULL,
    mccc_reward VARCHAR(32) NOT NULL,
    fuel_reward VARCHAR(32) NOT NULL,
    gas_reward VARCHAR(32) NOT NULL,
    burn_mccc VARCHAR(32) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_trading_ev_event_trade UNIQUE (event_id, trade_id),
    INDEX ix_trading_ev_event (event_id),
    INDEX ix_trading_ev_trade (trade_id),
    INDEX ix_trading_ev_users (user_a_id, user_b_id),
    INDEX ix_trading_ev_created (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS i3_guardian_sanctions (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    scope VARCHAR(32) NOT NULL,
    severity VARCHAR(32) NOT NULL DEFAULT 'cooldown',
    status VARCHAR(24) NOT NULL DEFAULT 'active',
    reason VARCHAR(255) NOT NULL,
    source VARCHAR(32) NOT NULL DEFAULT 'admin_review',
    issued_by_admin_id BIGINT NULL,
    expires_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    resolved_at DATETIME NULL,
    INDEX ix_guardian_sanctions_user_scope (user_id, scope, status),
    INDEX ix_guardian_sanctions_expires (expires_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS i3_guardian_appeals (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    sanction_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    message TEXT NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'pending',
    reviewed_by_admin_id BIGINT NULL,
    review_notes TEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    reviewed_at DATETIME NULL,
    CONSTRAINT fk_guardian_appeals_sanction FOREIGN KEY (sanction_id) REFERENCES i3_guardian_sanctions(id) ON DELETE CASCADE,
    INDEX ix_guardian_appeals_sanction (sanction_id),
    INDEX ix_guardian_appeals_user (user_id),
    INDEX ix_guardian_appeals_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS i3_guardian_audit_log (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    sanction_id BIGINT NULL,
    action VARCHAR(64) NOT NULL,
    actor_id BIGINT NULL,
    details_json JSON NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_guardian_audit_user (user_id),
    INDEX ix_guardian_audit_sanction (sanction_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
