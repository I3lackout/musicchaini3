-- Additive MariaDB composite indexes for hot scoreboard, analytics, library,
-- notification, and TrustLedger queries (aligned to verified MariaDB table names).
-- Non-destructive; safe to run online with IF NOT EXISTS.

CREATE INDEX IF NOT EXISTS ix_transactions_tx_type_timestamp
    ON transactions (tx_type, timestamp);

CREATE INDEX IF NOT EXISTS ix_transactions_user_timestamp
    ON transactions (user_id, timestamp);

CREATE INDEX IF NOT EXISTS ix_user_listening_user_listened_at
    ON user_listening (user_id, listened_at);

CREATE INDEX IF NOT EXISTS ix_user_listening_track_listened_at
    ON user_listening (track_id, listened_at);

CREATE INDEX IF NOT EXISTS ix_t_interaction_user_timestamp
    ON t_interaction (user_id, timestamp);

CREATE INDEX IF NOT EXISTS ix_t_interaction_track_type_timestamp
    ON t_interaction (track_id, interaction_type, timestamp);

CREATE INDEX IF NOT EXISTS ix_p_interaction_user_timestamp
    ON p_interaction (user_id, timestamp);

CREATE INDEX IF NOT EXISTS ix_p_interaction_target_timestamp
    ON p_interaction (target_user_id, timestamp);

CREATE INDEX IF NOT EXISTS ix_blocks_type_timestamp
    ON blocks (block_type, timestamp);

CREATE INDEX IF NOT EXISTS ix_track_active_uploaded
    ON track (is_deleted, uploaded_at);

CREATE INDEX IF NOT EXISTS ix_track_user_active_uploaded
    ON track (user_id, is_deleted, uploaded_at);

CREATE INDEX IF NOT EXISTS ix_notifications_user_read_timestamp
    ON notifications (user_id, is_read, timestamp);
