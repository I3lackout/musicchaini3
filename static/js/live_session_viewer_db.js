/**
 * Live Session Viewer Database Integration
 * Handles database operations for live_session_view table
 */

class LiveSessionViewerDB {
    constructor() {
        this.apiBaseUrl = '/api/live-session';
        this.sessionId = null;
        this.userId = null;
        this.viewerId = null; // Store the viewer ID from database
        this.viewStartTime = null;
        this.heartbeatInterval = null;
        this.isViewing = false;
    }

    /**
     * Initialize viewer tracking for a live session
     */
    async initializeViewerTracking(sessionId, userId) {
        try {
            this.sessionId = sessionId;
            this.userId = userId;
            this.viewStartTime = new Date();
            this.isViewing = true;

            console.log(`🎥 Starting viewer tracking: session=${sessionId}, user=${userId}`);

            // Add viewer to database
            const result = await this.addViewerToSession(sessionId, userId);
            
            if (result.success) {
                console.log(`✅ Viewer added to session: ${result.viewerId}`);
                
                // Store the viewer ID for later use
                this.viewerId = result.viewerId;
                
                // Start heartbeat to keep viewer count updated
                this.startHeartbeat();
                
                // Track viewing duration
                this.startViewDurationTracking();
                
                return true;
            } else {
                console.error(`❌ Failed to add viewer: ${result.error}`);
                return false;
            }
        } catch (error) {
            console.error('❌ Error initializing viewer tracking:', error);
            return false;
        }
    }

    /**
     * Add viewer to live_session_view table
     */
    async addViewerToSession(sessionId, userId) {
        try {
            const response = await fetch(`${this.apiBaseUrl}/add-viewer`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({
                    session_id: sessionId,
                    user_id: userId,
                    seconds_viewed: 0.0
                })
            });

            const data = await response.json();
            
            if (response.ok) {
                return {
                    success: true,
                    viewerId: data.viewer_id,
                    message: data.message
                };
            } else {
                return {
                    success: false,
                    error: data.error || 'Failed to add viewer'
                };
            }
        } catch (error) {
            console.error('❌ Error adding viewer to session:', error);
            return {
                success: false,
                error: error.message
            };
        }
    }

    /**
     * Update viewer's watched time
     */
    async updateViewerWatchTime(viewerId, additionalSeconds) {
        try {
            const response = await fetch(`/api/live-sessions/${this.sessionId}/watch`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({
                    seconds: additionalSeconds
                })
            });

            if (response.ok) {
                console.log(`✅ Updated view time: +${additionalSeconds}s`);
                return true;
            } else {
                console.error('❌ Failed to update view time');
                return false;
            }
        } catch (error) {
            console.error('❌ Error updating view time:', error);
            return false;
        }
    }

    /**
     * Remove viewer from session
     */
    async removeViewerFromSession(sessionId, userId) {
        try {
            this.isViewing = false;
            
            // Stop heartbeat
            if (this.heartbeatInterval) {
                clearInterval(this.heartbeatInterval);
                this.heartbeatInterval = null;
            }

            // Calculate total viewing time
            const totalSeconds = this.calculateViewDuration();
            
            console.log(`🛑 Removing viewer: session=${sessionId}, user=${userId}, total_time=${totalSeconds}s`);

            await fetch(`/api/live-sessions/${this.sessionId}/watch`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({ seconds: totalSeconds, flush: true })
            }).catch(() => {});

            const response = await fetch(`${this.apiBaseUrl}/remove-viewer`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({
                    session_id: sessionId,
                    user_id: userId,
                    final_seconds_viewed: totalSeconds
                })
            });

            if (response.ok) {
                console.log('✅ Viewer removed from session successfully');
                return true;
            } else {
                console.error('❌ Failed to remove viewer from session');
                return false;
            }
        } catch (error) {
            console.error('❌ Error removing viewer:', error);
            return false;
        }
    }

    /**
     * Start heartbeat to keep connection alive
     */
    startHeartbeat() {
        this.heartbeatInterval = setInterval(async () => {
            if (this.isViewing && this.sessionId && this.userId) {
                await this.sendHeartbeat();
            }
        }, 30000); // Every 30 seconds
    }

    /**
     * Send heartbeat to keep viewer active
     */
    async sendHeartbeat() {
        try {
            const response = await fetch(`${this.apiBaseUrl}/heartbeat`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({
                    session_id: this.sessionId,
                    viewer_sid: this.socket?.id || 'unknown'
                })
            });

            if (response.ok) {
                console.log('💓 Heartbeat sent successfully');
            } else {
                console.error('❌ Failed to send heartbeat:', await response.text());
            }
        } catch (error) {
            console.error('❌ Heartbeat error:', error);
        }
    }

    /**
     * Start tracking view duration (client clock only — block mint on leave/pause).
     */
    startViewDurationTracking() {
        // No periodic /watch calls; boundaries handle blockchain commits.
    }

    /**
     * Calculate total viewing duration
     */
    calculateViewDuration() {
        if (!this.viewStartTime) return 0;
        
        const now = new Date();
        const durationMs = now - this.viewStartTime;
        return Math.floor(durationMs / 1000);
    }

    /**
     * Get current viewer count for session
     */
    async getViewerCount(sessionId) {
        try {
            const response = await fetch(`${this.apiBaseUrl}/viewer-count/${sessionId}`, {
                method: 'GET',
                credentials: 'include',  // Include authentication cookies
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                timeout: 5000  // 5 second timeout
            });
            
            if (response.ok) {
                const data = await response.json();
                const count = data.success ? data.viewer_count || 0 : 0;
                console.log(`👥 Viewer count: ${count}`);
                return count;
            } else {
                console.warn(`⚠️ Viewer count API error: ${response.status}`);
                // Record API failure for automation system
                if (window.automationManager) {
                    window.automationManager.recordApiFailure();
                }
                return 0; // Fallback to 0 on error
            }
        } catch (error) {
            console.warn('⚠️ Viewer count unavailable:', error.message);
            // Record API failure for automation system
            if (window.automationManager) {
                window.automationManager.recordApiFailure();
            }
            return 0; // Fallback to 0 on network error
        }
    }

    /**
     * Get session info including viewers
     */
    async getSessionInfo(sessionId) {
        try {
            const response = await fetch(`${this.apiBaseUrl}/session-info/${sessionId}`);
            
            if (response.ok) {
                const data = await response.json();
                return {
                    success: true,
                    session: data.session,
                    viewers: data.viewers || [],
                    viewerCount: data.viewer_count || 0
                };
            } else {
                console.error('❌ Failed to get session info');
                return {
                    success: false,
                    error: 'Failed to get session info'
                };
            }
        } catch (error) {
            console.error('❌ Error getting session info:', error);
            return {
                success: false,
                error: error.message
            };
        }
    }

    /**
     * Get CSRF token from meta tag or cookie
     */
    getCSRFToken() {
        // Try to get from meta tag first
        const metaTag = document.querySelector('meta[name="csrf-token"]');
        if (metaTag) {
            return metaTag.getAttribute('content');
        }
        
        // Fallback to cookie
        const cookies = document.cookie.split(';');
        for (let cookie of cookies) {
            const [name, value] = cookie.trim().split('=');
            if (name === 'csrf_token' || name === 'csrf-token') {
                return value;
            }
        }
        
        return null;
    }

    /**
     * Debug database connection
     */
    async debugDatabaseConnection() {
        try {
            console.log('🔍 Testing database connection...');
            
            const response = await fetch(`${this.apiBaseUrl}/debug-db`, {
                method: 'GET',
                credentials: 'include',  // Include authentication cookies
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                }
            });

            if (response.ok) {
                const data = await response.json();
                console.log('✅ Database debug info:', data);
                return data;
            } else {
                console.error('❌ Database debug failed');
                // Record API failure for automation system
                if (window.automationManager) {
                    window.automationManager.recordApiFailure();
                }
                return null;
            }
        } catch (error) {
            console.error('❌ Database debug error:', error);
            // Record API failure for automation system
            if (window.automationManager) {
                window.automationManager.recordApiFailure();
            }
            return null;
        }
    }

    /**
     * Cleanup when leaving page
     */
    cleanup() {
        if (this.isViewing && this.sessionId && this.userId) {
            this.removeViewerFromSession(this.sessionId, this.userId);
        }
        
        if (this.heartbeatInterval) {
            clearInterval(this.heartbeatInterval);
        }
        
        this.sessionId = null;
        this.userId = null;
        this.viewStartTime = null;
        this.isViewing = false;
    }
}

// Export for global use
window.LiveSessionViewerDB = LiveSessionViewerDB;

// Auto-cleanup on page unload
window.addEventListener('beforeunload', () => {
    if (window.LiveSessionViewerDB) {
        const viewerDB = new LiveSessionViewerDB();
        viewerDB.cleanup();
    }
});

console.log('✅ LiveSessionViewerDB loaded');
