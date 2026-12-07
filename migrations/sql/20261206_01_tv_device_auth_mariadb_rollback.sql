-- Rollback migration for Sprint 07 I3TV+ MariaDB tables.
-- Run via migrations/tv_device_auth_r7.py (which refuses populated rollback unless forced)
-- or explicitly on an empty/disposable schema.

DROP TABLE IF EXISTS tv_playback_leases;
DROP TABLE IF EXISTS tv_remote_commands;
DROP TABLE IF EXISTS tv_remote_sessions;
DROP TABLE IF EXISTS tv_rate;
DROP TABLE IF EXISTS tv_devices;
