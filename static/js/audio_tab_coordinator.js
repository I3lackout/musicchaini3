/**
 * Cross-tab audio coordinator — at most one tab plays per user/guest session.
 * Uses BroadcastChannel with localStorage fallback (Safari / older browsers).
 */
(function (global) {
    'use strict';

    const GUEST_STORAGE_KEY = 'musicchain_guest_session_id';
    const LOCK_PREFIX = 'musicchain-audio-lock-';
    const HEARTBEAT_MS = 2000;
    const LEASE_MS = 6000;

    function generateId(prefix) {
        if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
            return prefix + crypto.randomUUID();
        }
        return prefix + Date.now() + '-' + Math.random().toString(36).slice(2, 10);
    }

    function getOrCreateGuestId() {
        try {
            let id = localStorage.getItem(GUEST_STORAGE_KEY);
            if (!id) {
                id = generateId('guest-');
                localStorage.setItem(GUEST_STORAGE_KEY, id);
            }
            return id;
        } catch (_e) {
            return 'guest-session';
        }
    }

    function resolveUserKey() {
        const body = document.body;
        const bodyUserId = body?.dataset?.userId;
        if (bodyUserId && bodyUserId !== '0' && bodyUserId !== '') {
            return 'user-' + bodyUserId;
        }

        const appUserId = global.appData?.userId;
        if (appUserId && String(appUserId) !== '0') {
            return 'user-' + appUserId;
        }

        if (body?.dataset?.authenticated === '1' && body?.dataset?.username) {
            return 'user-' + body.dataset.username;
        }

        return 'guest-' + getOrCreateGuestId();
    }

    function safeParse(raw) {
        if (!raw) return null;
        try {
            return JSON.parse(raw);
        } catch (_e) {
            return null;
        }
    }

    function isLockExpired(lock) {
        if (!lock) return true;
        const expiresAt = Number(lock.expiresAt || 0);
        return !expiresAt || Date.now() > expiresAt;
    }

    function AudioTabCoordinator() {
        this.tabId = generateId('tab-');
        this.userKey = resolveUserKey();
        this.channelName = 'musicchain-audio-' + this.userKey;
        this.storageKey = LOCK_PREFIX + this.userKey;
        this.isOwner = false;
        this.currentTrackId = null;
        this._remotePauseHandler = null;
        this._heartbeatTimer = null;
        this._channel = null;

        this._initChannel();
        this._bindLifecycle();
        this._startHeartbeat();

        console.log('[AudioTabCoordinator] ready', {
            tabId: this.tabId,
            userKey: this.userKey
        });
    }

    AudioTabCoordinator.prototype._initChannel = function () {
        if (typeof BroadcastChannel === 'function') {
            try {
                this._channel = new BroadcastChannel(this.channelName);
                this._channel.onmessage = (event) => {
                    this._handleMessage(event.data);
                };
            } catch (err) {
                console.warn('[AudioTabCoordinator] BroadcastChannel unavailable', err);
            }
        }

        global.addEventListener('storage', (event) => {
            if (event.key !== this.storageKey || !event.newValue) return;
            const payload = safeParse(event.newValue);
            if (payload) this._handleMessage(payload);
        });
    };

    AudioTabCoordinator.prototype._bindLifecycle = function () {
        const release = () => this.release();
        global.addEventListener('pagehide', release);
        global.addEventListener('beforeunload', release);
    };

    AudioTabCoordinator.prototype._lockStorage = function () {
        try {
            return localStorage;
        } catch (_e) {
            return null;
        }
    };

    AudioTabCoordinator.prototype._readLock = function () {
        const storage = this._lockStorage();
        if (!storage) return null;
        const lock = safeParse(storage.getItem(this.storageKey));
        if (isLockExpired(lock)) return null;
        return lock;
    };

    AudioTabCoordinator.prototype._writeLock = function (trackId) {
        const storage = this._lockStorage();
        if (!storage) return null;

        const now = Date.now();
        const payload = {
            type: 'PLAY_CLAIM',
            tabId: this.tabId,
            trackId: String(trackId),
            ts: now,
            expiresAt: now + LEASE_MS
        };

        storage.setItem(this.storageKey, JSON.stringify(payload));
        return payload;
    };

    AudioTabCoordinator.prototype._clearLockIfMine = function () {
        const storage = this._lockStorage();
        if (!storage) return;

        const lock = safeParse(storage.getItem(this.storageKey));
        if (lock && lock.tabId === this.tabId) {
            storage.removeItem(this.storageKey);
            this._broadcast({ type: 'RELEASE', tabId: this.tabId, ts: Date.now() });
        }
    };

    AudioTabCoordinator.prototype._broadcast = function (payload) {
        if (this._channel) {
            try {
                this._channel.postMessage(payload);
            } catch (err) {
                console.warn('[AudioTabCoordinator] broadcast failed', err);
            }
        }
    };

    AudioTabCoordinator.prototype._handleMessage = function (payload) {
        if (!payload || payload.tabId === this.tabId) return;

        if (payload.type === 'PLAY_CLAIM') {
            const existing = this._readLock();
            const incomingTs = Number(payload.ts || 0);
            const existingTs = Number(existing?.ts || 0);

            if (incomingTs < existingTs && existing?.tabId !== this.tabId) {
                return;
            }

            const wasPlaying = this.isOwner || this._hasLocalPlayback();
            this.isOwner = false;
            this.currentTrackId = null;

            if (wasPlaying && typeof this._remotePauseHandler === 'function') {
                this._remotePauseHandler(payload);
            }
            return;
        }

        if (payload.type === 'RELEASE' && this.isOwner === false) {
            // No action needed; lock already transferred or expired.
        }
    };

    AudioTabCoordinator.prototype._hasLocalPlayback = function () {
        return Boolean(global.__mcLibraryIsAnyTrackPlaying?.());
    };

    AudioTabCoordinator.prototype._startHeartbeat = function () {
        if (this._heartbeatTimer) clearInterval(this._heartbeatTimer);
        this._heartbeatTimer = setInterval(() => {
            if (!this.isOwner || !this.currentTrackId) return;

            const payload = this._writeLock(this.currentTrackId);
            if (payload) {
                this._broadcast(payload);
            }
        }, HEARTBEAT_MS);
    };

    AudioTabCoordinator.prototype.onRemotePause = function (handler) {
        this._remotePauseHandler = handler;
    };

    AudioTabCoordinator.prototype.claimPlay = function (trackId) {
        const normalizedTrackId = String(trackId);
        const payload = this._writeLock(normalizedTrackId);
        if (payload) {
            this._broadcast(payload);
        }
        this.isOwner = true;
        this.currentTrackId = normalizedTrackId;
        return true;
    };

    AudioTabCoordinator.prototype.release = function () {
        if (!this.isOwner) return;
        this._clearLockIfMine();
        this.isOwner = false;
        this.currentTrackId = null;
    };

    AudioTabCoordinator.prototype.ownsLock = function () {
        if (!this.isOwner) return false;
        const lock = this._readLock();
        if (!lock || lock.tabId !== this.tabId) {
            this.isOwner = false;
            this.currentTrackId = null;
            return false;
        }
        return true;
    };

    AudioTabCoordinator.prototype.getUserKey = function () {
        return this.userKey;
    };

    global.AudioTabCoordinator = AudioTabCoordinator;
    global.audioTabCoordinator = new AudioTabCoordinator();
})(window);
