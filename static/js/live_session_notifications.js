// Live Session Notifications - CSP Compliant
class LiveSessionNotifications {
    constructor() {
        this.initializeEventListeners();
        this.addNotificationAnimations();
    }

    initializeEventListeners() {
        // Add event listeners to all notify buttons
        document.querySelectorAll('.btn-notify').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const sessionId = btn.dataset.sessionId;
                this.notifyMe(sessionId);
            });
        });
    }

    notifyMe(sessionId) {
        // Toggle notification for this session
        const btn = event.target;
        if (btn.textContent.includes('Notify')) {
            btn.textContent = '🔕 Notified';
            btn.classList.add('notified');
            this.showNotification('You\'ll be notified when this session starts!', 'success');
        } else {
            btn.textContent = '🔔 Notify';
            btn.classList.remove('notified');
            this.showNotification('Notification removed', 'info');
        }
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
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
            ${type === 'success' ? 'background: linear-gradient(135deg, #28a745, #20c997);' : ''}
            ${type === 'error' ? 'background: linear-gradient(135deg, #dc3545, #c82333);' : ''}
            ${type === 'info' ? 'background: linear-gradient(135deg, #17a2b8, #138496);' : ''}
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
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    new LiveSessionNotifications();
});
