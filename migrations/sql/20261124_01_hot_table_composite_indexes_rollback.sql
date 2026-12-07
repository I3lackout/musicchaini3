-- Rollback for additive hot-table composite indexes (MariaDB).

DROP INDEX IF EXISTS ix_transactions_tx_type_timestamp ON transactions;
DROP INDEX IF EXISTS ix_transactions_user_timestamp ON transactions;
DROP INDEX IF EXISTS ix_user_listening_user_listened_at ON user_listening;
DROP INDEX IF EXISTS ix_user_listening_track_listened_at ON user_listening;
DROP INDEX IF EXISTS ix_t_interaction_user_timestamp ON t_interaction;
DROP INDEX IF EXISTS ix_t_interaction_track_type_timestamp ON t_interaction;
DROP INDEX IF EXISTS ix_p_interaction_user_timestamp ON p_interaction;
DROP INDEX IF EXISTS ix_p_interaction_target_timestamp ON p_interaction;
DROP INDEX IF EXISTS ix_blocks_type_timestamp ON blocks;
DROP INDEX IF EXISTS ix_track_active_uploaded ON track;
DROP INDEX IF EXISTS ix_track_user_active_uploaded ON track;
DROP INDEX IF EXISTS ix_notifications_user_read_timestamp ON notifications;
