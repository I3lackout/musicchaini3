-- MariaDB 11.4+ additive migration for I3TV+ real account device authorization,
-- remote control pairing/commands, and exclusive TV playback leases.
-- Matches User.id BIGINT primary key type in blockchain_models.User.

CREATE TABLE IF NOT EXISTS tv_devices (
    device_hash VARCHAR(128) PRIMARY KEY,
    device_id VARCHAR(64) NULL UNIQUE,
    device_name VARCHAR(64) NOT NULL DEFAULT 'MusicChain TV',
    code VARCHAR(16) NOT NULL UNIQUE,
    code_hash VARCHAR(128) NULL,
    method VARCHAR(32) NOT NULL,
    expires DOUBLE NOT NULL,
    state VARCHAR(16) NOT NULL DEFAULT 'pending',
    user_id BIGINT NULL,
    session_version INTEGER NULL,
    access_hash VARCHAR(128) NULL UNIQUE,
    access_expires DOUBLE NULL,
    created_at DOUBLE NULL,
    approved_at DOUBLE NULL,
    last_used_at DOUBLE NULL,
    inactivity_expires DOUBLE NULL,
    code_attempts INTEGER NOT NULL DEFAULT 0,
    INDEX ix_tv_devices_user_state (user_id, state),
    INDEX ix_tv_devices_code_hash (code_hash),
    CONSTRAINT fk_tv_devices_user FOREIGN KEY (user_id) REFERENCES `user`(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS tv_rate (
    bucket VARCHAR(191) PRIMARY KEY,
    started DOUBLE NOT NULL,
    count INTEGER NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS tv_remote_sessions (
    session_id VARCHAR(64) PRIMARY KEY,
    user_id BIGINT NOT NULL,
    tv_device_id VARCHAR(64) NULL,
    tv_secret_hash VARCHAR(128) NOT NULL,
    short_code VARCHAR(16) NULL UNIQUE,
    short_code_hash VARCHAR(128) NULL,
    pairing_hash VARCHAR(128) NULL UNIQUE,
    controller_hash VARCHAR(128) NULL UNIQUE,
    pair_expires DOUBLE NOT NULL,
    expires_at DOUBLE NOT NULL,
    last_sequence INTEGER NOT NULL DEFAULT 0,
    revoked TINYINT(1) NOT NULL DEFAULT 0,
    pair_attempts INTEGER NOT NULL DEFAULT 0,
    created_at DOUBLE NOT NULL,
    last_activity DOUBLE NULL,
    INDEX ix_tv_remote_user_revoked (user_id, revoked),
    INDEX ix_tv_remote_device (tv_device_id),
    INDEX ix_tv_remote_short_hash (short_code_hash),
    CONSTRAINT fk_tv_remote_sessions_user FOREIGN KEY (user_id) REFERENCES `user`(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS tv_remote_commands (
    session_id VARCHAR(64) NOT NULL,
    command_id VARCHAR(64) NOT NULL,
    sequence INTEGER NOT NULL,
    command_digest VARCHAR(128) NOT NULL,
    payload_json TEXT NOT NULL,
    delivered TINYINT(1) NOT NULL DEFAULT 0,
    created_at DOUBLE NOT NULL,
    PRIMARY KEY (session_id, command_id),
    INDEX ix_tv_remote_cmd_pending (session_id, delivered, sequence),
    CONSTRAINT fk_tv_remote_commands_session FOREIGN KEY (session_id) REFERENCES tv_remote_sessions(session_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS tv_playback_leases (
    user_id BIGINT PRIMARY KEY,
    client_id VARCHAR(128) NOT NULL,
    device_kind VARCHAR(24) NOT NULL DEFAULT 'web',
    tv_device_id VARCHAR(64) NULL,
    track_id BIGINT NULL,
    updated_at DOUBLE NOT NULL,
    lease_expires DOUBLE NOT NULL,
    INDEX ix_tv_lease_expires (lease_expires),
    CONSTRAINT fk_tv_playback_leases_user FOREIGN KEY (user_id) REFERENCES `user`(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
