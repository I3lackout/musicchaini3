-- I3TV+ / Subscription Entitlements (MariaDB candidate — NOT executed)
-- Up migration (InnoDB, UTC DATETIME(6), integer minor currency units)

CREATE TABLE IF NOT EXISTS economics_subscription_entitlement (
    id INT NOT NULL AUTO_INCREMENT,
    user_id BIGINT NOT NULL,
    plan_id VARCHAR(48) NOT NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'pending',
    platform VARCHAR(32) NOT NULL DEFAULT 'web',
    provider VARCHAR(32) NOT NULL DEFAULT 'internal',
    external_subscription_id VARCHAR(160) NULL,
    order_id INT NULL,
    price_minor INT NOT NULL DEFAULT 313,
    currency VARCHAR(16) NOT NULL DEFAULT 'EUR',
    xp_bonus_bps INT NOT NULL DEFAULT 0,
    starts_at DATETIME(6) NOT NULL,
    current_period_end DATETIME(6) NOT NULL,
    grace_until DATETIME(6) NULL,
    expired_at DATETIME(6) NULL,
    revoked_at DATETIME(6) NULL,
    revocation_reason VARCHAR(160) NULL,
    cancel_at_period_end TINYINT(1) NOT NULL DEFAULT 0,
    canceled_at DATETIME(6) NULL,
    auto_renew TINYINT(1) NOT NULL DEFAULT 1,
    metadata_json JSON NULL,
    created_at DATETIME(6) NOT NULL,
    updated_at DATETIME(6) NOT NULL,
    PRIMARY KEY (id),
    KEY ix_econ_sub_user_id (user_id),
    KEY ix_econ_sub_plan_id (plan_id),
    KEY ix_econ_sub_status (status),
    KEY ix_econ_sub_user_plan_status (user_id, plan_id, status),
    KEY ix_econ_sub_provider_ref (provider, external_subscription_id),
    CONSTRAINT fk_econ_sub_order FOREIGN KEY (order_id) REFERENCES economics_order (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS economics_subscription_audit (
    id INT NOT NULL AUTO_INCREMENT,
    subscription_id INT NOT NULL,
    user_id BIGINT NOT NULL,
    event_type VARCHAR(40) NOT NULL,
    previous_status VARCHAR(16) NULL,
    new_status VARCHAR(16) NOT NULL,
    actor VARCHAR(64) NOT NULL DEFAULT 'system',
    note VARCHAR(255) NULL,
    details_json JSON NULL,
    created_at DATETIME(6) NOT NULL,
    PRIMARY KEY (id),
    KEY ix_econ_sub_audit_user (user_id),
    KEY ix_econ_sub_audit_sub_created (subscription_id, created_at),
    CONSTRAINT fk_econ_sub_audit_sub FOREIGN KEY (subscription_id) REFERENCES economics_subscription_entitlement (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS economics_subscription_provider_event (
    id INT NOT NULL AUTO_INCREMENT,
    provider VARCHAR(32) NOT NULL,
    provider_event_id VARCHAR(160) NOT NULL,
    subscription_id INT NULL,
    user_id BIGINT NULL,
    event_type VARCHAR(40) NOT NULL,
    event_timestamp DATETIME(6) NOT NULL,
    payload_sha256 VARCHAR(64) NOT NULL,
    applied TINYINT(1) NOT NULL DEFAULT 1,
    created_at DATETIME(6) NOT NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_econ_sub_provider_event (provider, provider_event_id),
    KEY ix_econ_sub_pevent_user (user_id),
    KEY ix_econ_sub_pevent_sub_ts (subscription_id, event_timestamp),
    CONSTRAINT fk_econ_sub_pevent_sub FOREIGN KEY (subscription_id) REFERENCES economics_subscription_entitlement (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
