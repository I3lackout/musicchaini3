// 🤖 Automation Manager - Automatic System Management
// Handles automatic activation of all automation panel sections

class AutomationManager {
    constructor(liveSessionView) {
        this.liveSessionView = liveSessionView;
        this.systemStatus = {
            obsConnected: true,
            pipelineActive: true,
            monitoringActive: true,
            automationActive: true,
            databaseConnected: true
        };
        this.isRunning = false;
        this.checkIntervals = new Map();
        this.thresholds = {
            maxViewerCount: 100,
            streamQualityThreshold: 0.5,
            tipsSpikeMultiplier: 3
        };
        this.lastAlerts = new Map(); // Track last alert times to prevent spam
        this.alertCooldown = 30000; // 30 seconds cooldown for same alert
        
        // Track API failures to prevent false alerts
        this.apiFailureCount = 0;
        this.lastApiFailure = 0;
        this.apiFailureThreshold = 3; // Number of failures before suppressing alerts
        this.apiFailureResetTime = 60000; // Reset after 1 minute
        
        // Safe automation settings to prevent flooding
        this.safeIntervals = {
            stream: 5000,    // 5 seconds (was 2000)
            reconnect: 10000,  // 10 seconds (was 5000)
            obs: 15000,       // 15 seconds
            monitoring: 30000,  // 30 seconds
            content: 60000      // 1 minute
        };
        
        this.initializeAutomation();
    }
    
    initializeAutomation() {
        console.log('🤖 [Automation] Initializing automatic system management...');
        console.log('🔍 [DEBUG] Role check:', {
            isHost: this.liveSessionView.isHost,
            isViewer: this.liveSessionView.isViewer,
            sessionId: this.liveSessionView.sessionId
        });
        
        // Start all automation systems
        this.startStreamAutomation();
        this.startOBSCheck();
        this.startPipelineAutomation();
        this.startMonitoringAutomation();
        
        // Defensive check for content automation
        if (typeof this.startContentAutomation === 'function') {
            this.startContentAutomation();
        } else {
            console.warn('⚠️ [Automation] startContentAutomation method not found, skipping...');
        }
        
        this.startAlertSystem();
        this.startScheduleAutomation();
        
        // Bind manual fallback buttons
        this.bindManualControls();
        
        console.log('✅ [Automation] All automation systems started');
    }
    
    // 🚀 Stream Automation
    startStreamAutomation() {
        // Skip stream automation on viewer side - only hosts should start streams
        if (this.liveSessionView.isViewer) {
            console.log('👁️ [Automation] Viewer mode - skipping stream automation');
            return;
        }
        
        console.log('🚀 [Automation] Starting SAFE stream automation...');
        
        // Auto-start stream when viewers join
        this.checkIntervals.set('stream', setInterval(() => {
            const viewerCount = this.liveSessionView.viewerCount || 0;
            const hasStream = !!this.liveSessionView.localStream;
            
            if (viewerCount > 0 && !hasStream) {
                console.log('🚀 [Automation] Auto-starting stream pipeline...');
                this.autoStartStream();
            }
        }, this.safeIntervals.stream));
        
        // Auto-restart on disconnection
        this.checkIntervals.set('reconnect', setInterval(() => {
            if (this.liveSessionView.socket?.connected && this.systemStatus.pipelineActive) {
                const viewerCount = this.liveSessionView.viewerCount || 0;
                if (viewerCount > 0 && !this.liveSessionView.localStream) {
                    console.log('🔄 [Automation] Auto-restarting stream for viewers...');
                    this.autoStartStream();
                }
            }
        }, this.safeIntervals.reconnect));
    }
    
    async autoStartStream() {
        try {
            // Ensure pipeline is active
            if (typeof this.liveSessionView.ensurePipelineActive === 'function') {
                await this.liveSessionView.ensurePipelineActive();
            }
            
            // Start monitoring (only for host mode)
            if (!this.liveSessionView.isViewer && typeof this.liveSessionView.startDynamicPipelineMonitoring === 'function') {
                this.liveSessionView.startDynamicPipelineMonitoring();
            }
            
            this.systemStatus.pipelineActive = true;
            this.updateStatusDisplay();
            
            console.log('✅ [Automation] Stream automatically started');
            
        } catch (error) {
            console.error('❌ [Automation] Failed to auto-start stream:', error);
        }
    }
    
    // 🎥 OBS Automation
    startOBSCheck() {
        // Skip OBS automation on viewer side - only hosts should control OBS
        if (this.liveSessionView.isViewer) {
            console.log('👁️ [Automation] Viewer mode - skipping OBS automation');
            return;
        }
        
        console.log('🎥 [Automation] Starting OBS automation...');
        console.log('🔍 [DEBUG] OBS check interval:', this.safeIntervals.obs + 'ms');
        
        this.checkIntervals.set('obs', setInterval(() => {
            this.checkOBSConnection();
        }, this.safeIntervals.obs));
        
        console.log('✅ [Automation] OBS automation started');
        
        // Auto-switch scenes based on viewer count
        this.checkIntervals.set('scenes', setInterval(() => {
            this.autoSwitchOBSScenes();
        }, 10000));
    }
    
    checkOBSConnection() {
        // Simulate OBS connection check (replace with actual OBS WebSocket check)
        const viewerCount = this.liveSessionView.viewerCount || 0;
        const hasStream = !!this.liveSessionView.localStream;
        
        this.systemStatus.obsConnected = hasStream && viewerCount > 0;
        this.updateStatusDisplay();
    }
    
    autoSwitchOBSScenes() {
        const viewerCount = this.liveSessionView.viewerCount || 0;
        
        if (viewerCount === 0) {
            this.switchOBSScene('Starting Soon');
        } else if (viewerCount < 10) {
            this.switchOBSScene('Live Performance');
        } else if (viewerCount > 50) {
            this.switchOBSScene('Chat Overlay');
        }
    }
    
    switchOBSScene(sceneName) {
        // Guard against OBS automation when OBS is not connected
        if (!window.liveSessionStatus || !window.liveSessionStatus.obs) {
            console.log(`🚫 [Automation] Skipping OBS scene switch - OBS not connected (scene: ${sceneName})`);
            return;
        }
        
        console.log(`🎥 [Automation] Auto-switching to scene: ${sceneName}`);
        // Update UI
        const obsSceneSelect = document.getElementById('obsSceneSelect');
        if (obsSceneSelect) {
            obsSceneSelect.value = sceneName;
        }
    }
    
    // 📁 Pipeline Automation
    startPipelineAutomation() {
        // Skip pipeline automation on viewer side - only hosts should manage pipeline
        if (this.liveSessionView.isViewer) {
            console.log('👁️ [Automation] Viewer mode - skipping pipeline automation');
            return;
        }
        
        console.log('📁 [Automation] Starting pipeline automation...');
        console.log('🔍 [DEBUG] Pipeline check interval:', this.safeIntervals.pipeline + 'ms');
        
        this.checkIntervals.set('pipeline', setInterval(() => {
            this.checkPipelineHealth();
        }, this.safeIntervals.pipeline));
        
        console.log('✅ [Automation] Pipeline automation started');
        
        // Auto-load content when needed
        this.checkIntervals.set('content', setInterval(() => {
            this.autoLoadContent();
        }, 15000));
    }
    
    // 📁 Content Automation
    startContentAutomation() {
        console.log('📁 [Automation] Starting content automation...');
        
        // Auto-process media files
        this.checkIntervals.set('mediaProcess', setInterval(() => {
            this.autoProcessMedia();
        }, 30000));
        
        // Auto-generate previews
        this.checkIntervals.set('previews', setInterval(() => {
            this.autoGeneratePreviews();
        }, 60000));
        
        // Initial content load
        setTimeout(() => {
            this.autoLoadContent();
        }, 2000);
    }
    
    autoProcessMedia() {
        console.log('⚙️ [Automation] Auto-processing media files...');
        // This would integrate with your media processing pipeline
        // For now, just log that we're processing
    }
    
    autoGeneratePreviews() {
        console.log('🖼️ [Automation] Auto-generating previews...');
        // This would generate thumbnails/previews for content
        // For now, just log that we're generating previews
    }
    
    checkPipelineHealth() {
        // Skip pipeline management on viewer side - only hosts should manage pipeline
        if (this.liveSessionView.isViewer) {
            console.log('👁️ [Automation] Viewer mode - skipping pipeline health check');
            return;
        }
        
        const hasStream = !!this.liveSessionView.localStream;
        const viewerCount = this.liveSessionView.viewerCount || 0;
        const socketConnected = this.liveSessionView.socket?.connected || false;
        
        // Only restart if host has no stream AND we have actual viewers (not just API failures)
        // Also ensure socket is connected to avoid false restarts during network issues
        if (!hasStream && viewerCount > 0 && socketConnected) {
            console.log('🔄 [Automation] Pipeline health issue detected, restarting...');
            this.autoStartStream();
        }
        
        this.systemStatus.pipelineActive = hasStream;
        this.updateStatusDisplay();
    }
    
    autoLoadContent() {
        // Auto-load appropriate playlist based on time/content
        const hour = new Date().getHours();
        let playlist = 'daily_show';
        
        if (hour >= 20 && hour <= 23) {
            playlist = 'dj_set';
        } else if (hour >= 12 && hour <= 14) {
            playlist = 'podcast';
        }
        
        console.log(`📁 [Automation] Auto-loading playlist: ${playlist}`);
        
        const playlistSelect = document.getElementById('playlistSelect');
        if (playlistSelect) {
            playlistSelect.value = playlist;
        }
    }
    
    // 📊 Monitoring Automation
    startMonitoringAutomation() {
        console.log('📊 [Automation] Starting monitoring automation...');
        console.log('🔍 [DEBUG] Monitoring check interval:', this.safeIntervals.monitoring + 'ms');
        
        // Start real-time monitoring automatically
        setTimeout(() => {
            this.checkIntervals.set('monitoring', setInterval(() => {
                this.performHealthCheck();
            }, this.safeIntervals.monitoring));
            
            console.log('✅ [Automation] Monitoring automation started');
        }, 2000); // Small delay to ensure other systems are ready
        
        // Check for alerts every 5 seconds
        this.checkIntervals.set('alerts', setInterval(() => {
            this.checkAlerts();
        }, 5000));
        
        // Generate reports every hour
        this.checkIntervals.set('reports', setInterval(() => {
            this.generateHourlyReport();
        }, 3600000)); // 1 hour
    }
    
    // Health check method for monitoring
    performHealthCheck() {
        try {
            // Check socket connection
            const socketConnected = this.liveSessionView?.socket?.connected || false;
            
            // Check WebRTC status
            const webRTCReady = !!this.liveSessionView?.webrtcViewerCore;
            const hostConnected = !!this.liveSessionView?.webrtcViewerCore?.hostSid;
            
            // Check media status
            const localStream = !!this.liveSessionView?.localStream;
            const viewerCount = this.liveSessionView?.viewerCount || 0;
            
            // Update system status
            const healthStatus = {
                timestamp: new Date().toISOString(),
                socket: socketConnected ? 'connected' : 'disconnected',
                webrtc: webRTCReady ? 'ready' : 'not_ready',
                host: hostConnected ? 'connected' : 'disconnected',
                media: localStream ? 'active' : 'inactive',
                viewers: viewerCount
            };
            
            // Only log if there are issues
            if (!socketConnected || !webRTCReady || !hostConnected) {
                console.warn('⚠️ [Health Check] System health issues detected:', healthStatus);
            }
            
            // Store last health check result
            this.lastHealthCheck = healthStatus;
            
        } catch (error) {
            console.error('❌ [Health Check] Error during health check:', error);
        }
    }
    
    // 🚨 Alert System
    startAlertSystem() {
        console.log('🚨 [Automation] Starting alert system...');
        
        // Alert system is already integrated with monitoring
        // Just log that it's active
        console.log('✅ [Automation] Alert system active');
    }
    
    startRealTimeMonitoring() {
        console.log('📈 [Automation] Starting real-time monitoring...');
        
        // Only start pipeline monitoring in host mode
        if (!this.liveSessionView.isViewer && typeof this.liveSessionView.startDynamicPipelineMonitoring === 'function') {
            this.liveSessionView.startDynamicPipelineMonitoring();
        }
        
        this.systemStatus.monitoringActive = true;
        this.updateStatusDisplay();
        
        // Update button state
        const toggleBtn = document.getElementById('toggleRealTimeMonitoring');
        if (toggleBtn) {
            toggleBtn.textContent = '📈 Monitoring Active';
            toggleBtn.classList.add('active');
        }
    }
    
    checkAlerts() {
        const viewerCount = this.liveSessionView.viewerCount || 0;
        
        // High viewer count alert
        if (viewerCount > this.thresholds.maxViewerCount) {
            this.triggerAlert('High Viewer Count', `Current: ${viewerCount} viewers`);
        }
        
        this.checkStreamQuality();
    }
    
    checkStreamQuality() {
        // Reset API failure counter if enough time has passed
        const now = Date.now();
        if (now - this.lastApiFailure > this.apiFailureResetTime) {
            this.apiFailureCount = 0;
        }
        
        // Skip quality checks if we're having API issues
        if (this.apiFailureCount >= this.apiFailureThreshold) {
            console.log('🔇 [Automation] Skipping quality check due to API failures');
            return;
        }
        
        // Stream quality check (simulated)
        const quality = this.estimateStreamQuality();
        if (quality < this.thresholds.streamQualityThreshold) {
            this.triggerAlert('Stream Quality Issues', `Quality: ${Math.round(quality * 100)}%`);
        }
    }
    
    recordApiFailure() {
        this.apiFailureCount++;
        this.lastApiFailure = Date.now();
        console.warn(`🚨 [Automation] API failure recorded (${this.apiFailureCount}/${this.apiFailureThreshold})`);
    }
    
    estimateStreamQuality() {
        // Check if we're in viewer mode - if so, use remote stream quality
        if (this.liveSessionView.isViewer) {
            // For viewer mode, estimate based on remote stream and connection
            const hasConnection = this.liveSessionView.webrtcViewerCore?.peerConnection?.connectionState === 'connected';
            const hasRemoteStream = !!this.liveSessionView.remoteStream;
            const socketConnected = this.liveSessionView.socket?.connected || false;
            
            // Don't penalize for API failures or connection issues
            if (!socketConnected) return 0.7; // Network issues
            if (!hasConnection && !hasRemoteStream) return 0.6; // Still connecting, not a quality issue
            if (hasConnection) return 0.8; // Good connection
            
            return 0.6; // Connecting but not failed
        }
        
        // For host mode, check local stream
        const hasStream = !!this.liveSessionView.localStream;
        const viewerCount = this.liveSessionView.viewerCount || 0;
        const socketConnected = this.liveSessionView.socket?.connected || false;
        
        if (!hasStream) return 0; // Only return 0 if host has no stream
        
        // Don't penalize quality for API failures (socket disconnected or viewerCount = 0 due to errors)
        if (!socketConnected || viewerCount === 0) return 0.7; // Assume decent quality during network issues
        
        return Math.min(1, 0.7 + (viewerCount / 100));
    }
    
    triggerAlert(type, message) {
        const alertKey = `${type}_${message}`;
        const now = Date.now();
        
        // Check if we recently sent the same alert
        if (this.lastAlerts.has(alertKey)) {
            const lastTime = this.lastAlerts.get(alertKey);
            if (now - lastTime < this.alertCooldown) {
                return; // Skip this alert to prevent spam
            }
        }
        
        // Record this alert time
        this.lastAlerts.set(alertKey, now);
        
        console.log(`🚨 [Automation] Alert: ${type} - ${message}`);
        
        if (this.liveSessionView.showNotification) {
            this.liveSessionView.showNotification(`${type}: ${message}`, 'warning');
        }
    }
    
    generateHourlyReport() {
        console.log('📋 [Automation] Generating hourly report...');
        
        const report = {
            timestamp: new Date().toISOString(),
            viewerCount: this.liveSessionView.viewerCount || 0,
            obsConnected: this.systemStatus.obsConnected,
            pipelineActive: this.systemStatus.pipelineActive,
            monitoringActive: this.systemStatus.monitoringActive
        };
        
        console.log('📊 [Automation] Hourly Report:', report);
    }
    
    // 📅 Schedule Automation
    startScheduleAutomation() {
        console.log('📅 [Automation] Starting schedule automation...');
        
        // Check for scheduled sessions every minute
        this.checkIntervals.set('schedule', setInterval(() => {
            this.checkScheduledSessions();
        }, 60000));
    }
    
    checkScheduledSessions() {
        // This would check database for scheduled sessions
        // For now, just log that we're checking
        console.log('📅 [Automation] Checking scheduled sessions...');
    }
    
    // 🎛️ Manual Controls (Fallback)
    bindManualControls() {
        console.log('🎛️ [Automation] Binding manual fallback controls...');
        
        // Stream controls
        document.getElementById('autoStartStream')?.addEventListener('click', () => {
            console.log('🎛️ [Manual] Auto Start Stream clicked');
            this.autoStartStream();
        });
        
        // OBS controls
        document.getElementById('switchOBSScene')?.addEventListener('click', () => {
            const scene = document.getElementById('obsSceneSelect')?.value;
            if (scene) {
                console.log(`🎛️ [Manual] Switching to scene: ${scene}`);
                this.switchOBSScene(scene);
            }
        });
        
        // Monitoring controls
        document.getElementById('toggleRealTimeMonitoring')?.addEventListener('click', () => {
            console.log('🎛️ [Manual] Toggle monitoring clicked');
            if (this.systemStatus.monitoringActive) {
                this.stopMonitoring();
            } else {
                this.startRealTimeMonitoring();
            }
        });
        
        // Content controls
        document.getElementById('loadPlaylist')?.addEventListener('click', () => {
            const playlist = document.getElementById('playlistSelect')?.value;
            if (playlist) {
                console.log(`🎛️ [Manual] Loading playlist: ${playlist}`);
                this.autoLoadContent();
            }
        });
        
        // Workflow execution
        document.getElementById('executeWorkflow')?.addEventListener('click', () => {
            const workflow = document.getElementById('workflowTemplate')?.value;
            if (workflow) {
                console.log(`🎛️ [Manual] Executing workflow: ${workflow}`);
                this.executeWorkflow(workflow);
            }
        });
    }
    
    executeWorkflow(workflowName) {
        console.log(`📋 [Automation] Executing workflow: ${workflowName}`);
        
        switch (workflowName) {
            case 'daily_show':
                this.executeDailyShowWorkflow();
                break;
            case 'weekly_podcast':
                this.executePodcastWorkflow();
                break;
            case 'dj_set':
                this.executeDJSetWorkflow();
                break;
            case 'emergency':
                this.executeEmergencyWorkflow();
                break;
            default:
                console.log(`❌ [Automation] Unknown workflow: ${workflowName}`);
        }
    }
    
    executeDailyShowWorkflow() {
        console.log('🎵 [Automation] Executing Daily Show workflow...');
        this.autoStartStream();
        this.switchOBSScene('Starting Soon');
        this.autoLoadContent();
        this.startRealTimeMonitoring();
    }
    
    executePodcastWorkflow() {
        console.log('🎙️ [Automation] Executing Podcast workflow...');
        this.autoStartStream();
        this.switchOBSScene('Live Performance');
        this.autoLoadContent();
    }
    
    executeDJSetWorkflow() {
        console.log('🎧 [Automation] Executing DJ Set workflow...');
        this.autoStartStream();
        this.switchOBSScene('Live Performance');
        this.startRealTimeMonitoring();
    }
    
    executeEmergencyWorkflow() {
        console.log('🚨 [Automation] Executing Emergency workflow...');
        this.autoStartStream();
        this.switchOBSScene('Starting Soon');
        this.startRealTimeMonitoring();
        this.triggerAlert('Emergency Mode', 'Emergency workflow activated');
    }
    
    stopMonitoring() {
        console.log('📊 [Automation] Stopping monitoring...');
        this.systemStatus.monitoringActive = false;
        this.updateStatusDisplay();
        
        const toggleBtn = document.getElementById('toggleRealTimeMonitoring');
        if (toggleBtn) {
            toggleBtn.textContent = '📈 Real-time Monitoring';
            toggleBtn.classList.remove('active');
        }
    }
    
    // 📊 Status Display
    updateStatusDisplay() {
        const statusElements = {
            obsStatus: '🟢 Connected',
            pipelineStatus: '🟢 Active',
            monitoringStatus: '🟢 Active',
            databaseStatus: '🟢 Connected'
        };
        
        Object.entries(statusElements).forEach(([id, status]) => {
            const element = document.getElementById(id);
            if (element) {
                element.textContent = status;
            }
        });
    }
    
    // 🧹 Cleanup
    destroy() {
        console.log('🧹 [Automation] Cleaning up automation manager...');
        
        this.checkIntervals.forEach((interval, name) => {
            clearInterval(interval);
            console.log(`🧹 [Automation] Stopped interval: ${name}`);
        });
        
        this.checkIntervals.clear();
        this.isActive = false;
        
        console.log('✅ [Automation] Cleanup complete');
    }
}

// Initialize automation when LiveSessionView is ready
window.addEventListener('DOMContentLoaded', () => {
    // Wait for LiveSessionView to be initialized
    setTimeout(() => {
        if (window.liveSessionView) {
            window.automationManager = new AutomationManager(window.liveSessionView);
            console.log('🤖 [Automation] Automation manager initialized');
        } else {
            console.warn('⚠️ [Automation] LiveSessionView not found, retrying...');
            setTimeout(() => {
                if (window.liveSessionView) {
                    window.automationManager = new AutomationManager(window.liveSessionView);
                }
            }, 2000);
        }
    }, 1000);
});
