// Live Session Management - CSP Compliant
class LiveSessionManage {
    constructor() {
        this.initializeEventListeners();
        this.addNotificationAnimations();
    }

    initializeEventListeners() {
        // Refresh button
        document.querySelector('[data-action="refresh"]')?.addEventListener('click', () => {
            this.refreshSessions();
        });

        // Session action buttons
        document.querySelectorAll('[data-action="end"]').forEach(btn => {
            btn.addEventListener('click', () => {
                const sessionId = btn.dataset.sessionId;
                this.endSession(sessionId);
            });
        });

        document.querySelectorAll('[data-action="edit"]').forEach(btn => {
            btn.addEventListener('click', () => {
                const sessionId = btn.dataset.sessionId;
                this.editSession(sessionId);
            });
        });

        document.querySelectorAll('[data-action="duplicate"]').forEach(btn => {
            btn.addEventListener('click', () => {
                const sessionId = btn.dataset.sessionId;
                this.duplicateSession(sessionId);
            });
        });

        // Sidebar actions
        document.querySelector('[data-action="export"]')?.addEventListener('click', () => {
            this.exportSessions();
        });

        document.querySelector('[data-action="analytics"]')?.addEventListener('click', () => {
            this.showAnalytics();
        });
    }

    async endSession(sessionId) {
        if (!confirm('Are you sure you want to end this live session?')) return;

        try {
            const response = await fetch(`/live_session/${sessionId}/end-broadcast`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCsrfToken()
                }
            });
            
            const data = await response.json();
            if (data.success) {
                this.showNotification('Session ended successfully', 'success');
                setTimeout(() => location.reload(), 1500);
            } else {
                this.showNotification(data.error || 'Failed to end session', 'error');
            }
        } catch (error) {
            console.error('Error ending session:', error);
            this.showNotification('An error occurred', 'error');
        }
    }

    editSession(sessionId) {
        window.location.href = `/live_session/edit/${sessionId}`;
    }

    async duplicateSession(sessionId) {
        if (!confirm('Create a duplicate of this session?')) return;
        
        try {
            const response = await fetch(`/live_session/duplicate/${sessionId}`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCsrfToken()
                }
            });
            
            const data = await response.json();
            if (data.success) {
                this.showNotification('Session duplicated successfully', 'success');
                setTimeout(() => location.reload(), 1500);
            } else {
                this.showNotification(data.error || 'Failed to duplicate session', 'error');
            }
        } catch (error) {
            console.error('Error duplicating session:', error);
            this.showNotification('An error occurred', 'error');
        }
    }

    refreshSessions() {
        this.showNotification('Refreshing sessions...', 'info');
        setTimeout(() => location.reload(), 1000);
    }

    exportSessions() {
        this.showNotification('Preparing export...', 'info');
        // Implementation for exporting session data
    }

    showAnalytics() {
        window.location.href = '/live_session/analytics';
    }

    showNotification(message, type = 'info') {
        const notification = document.createElement('div');
        notification.className = `notification notification-${type}`;
        notification.textContent = message;
        notification.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            padding: 1rem 1.5rem;
            border-radius: 8px;
            color: white;
            font-weight: 600;
            z-index: 1000;
            animation: slideIn 0.3s ease;
            ${type === 'success' ? 'background: #28a745;' : ''}
            ${type === 'error' ? 'background: #dc3545;' : ''}
            ${type === 'info' ? 'background: #17a2b8;' : ''}
        `;
        
        document.body.appendChild(notification);
        
        setTimeout(() => {
            notification.style.animation = 'slideOut 0.3s ease';
            setTimeout(() => {
                if (notification.parentNode) {
                    document.body.removeChild(notification);
                }
            }, 300);
        }, 3000);
    }

    addNotificationAnimations() {
        const style = document.createElement('style');
        style.textContent = `
            @keyframes slideIn {
                from { transform: translateX(100%); opacity: 0; }
                to { transform: translateX(0); opacity: 1; }
            }
            @keyframes slideOut {
                from { transform: translateX(0); opacity: 1; }
                to { transform: translateX(100%); opacity: 0; }
            }
        `;
        document.head.appendChild(style);
    }

    getCsrfToken() {
        const token = document.querySelector('meta[name="csrf-token"]');
        return token ? token.getAttribute('content') : '';
    }
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    new LiveSessionManage();
});
