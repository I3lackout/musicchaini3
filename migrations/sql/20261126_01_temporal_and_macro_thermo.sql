-- Additive Migration: i+3 Temporal Thermo (310m Claim/GEN Boost) & Macro-Thermo (103–1,132d Maturity/Vitality)
-- Safe for MariaDB / MySQL and SQLite; preserves all existing tables and historical blocks.

CREATE TABLE IF NOT EXISTS user_temporal_thermo_state (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    daily_consistency DOUBLE NOT NULL DEFAULT 0.5,
    gen_consistency DOUBLE NOT NULL DEFAULT 0.5,
    daily_claim_samples INT NOT NULL DEFAULT 0,
    gen_claim_samples INT NOT NULL DEFAULT 0,
    last_daily_elapsed_hours DOUBLE NULL,
    last_gen_elapsed_hours DOUBLE NULL,
    last_daily_delay_hours DOUBLE NULL,
    last_gen_delay_hours DOUBLE NULL,
    daily_boost_pct DOUBLE NOT NULL DEFAULT 0.0,
    daily_boost_starts_at DATETIME NULL,
    daily_boost_ends_at DATETIME NULL,
    gen_boost_pct DOUBLE NOT NULL DEFAULT 0.0,
    gen_boost_starts_at DATETIME NULL,
    gen_boost_ends_at DATETIME NULL,
    gov_scalar_applied DOUBLE NOT NULL DEFAULT 1.0,
    issued_mccc_total DOUBLE NOT NULL DEFAULT 0.0,
    issued_fuel_total DOUBLE NOT NULL DEFAULT 0.0,
    issued_gas_total DOUBLE NOT NULL DEFAULT 0.0,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_user_temporal_thermo_user_id (user_id),
    INDEX idx_user_temporal_thermo_updated_at (updated_at)
);

CREATE TABLE IF NOT EXISTS user_macro_thermo_state (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    highest_verified_active_days INT NOT NULL DEFAULT 0,
    highest_stage_achieved INT NOT NULL DEFAULT 0,
    last_vitality_score DOUBLE NOT NULL DEFAULT 0.5,
    last_recent_active_days_30d INT NOT NULL DEFAULT 0,
    last_effective_amplification DOUBLE NOT NULL DEFAULT 0.0,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_user_macro_thermo_user_id (user_id)
);
