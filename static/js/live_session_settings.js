// Live Session Settings - Premium Edition
class LiveSessionSettings {
    constructor() {
        this.initializeEventListeners();
        this.addPremiumEffects();
        this.initializeTooltips();
        this.addFormValidation();
    }

    initializeEventListeners() {
        // Settings action buttons
        document.querySelector('[data-action="reset"]')?.addEventListener('click', () => {
            this.resetSettings();
        });

        document.querySelector('[data-action="export"]')?.addEventListener('click', () => {
            this.exportSettings();
        });

        document.querySelector('[data-action="import"]')?.addEventListener('click', () => {
            this.importSettings();
        });

        // Add premium interactions for form elements
        this.addFormInteractions();
    }

    addPremiumEffects() {
        // Add glow effects to cards on hover
        document.querySelectorAll('.card').forEach(card => {
            card.addEventListener('mouseenter', () => {
                card.style.boxShadow = '0 15px 40px rgba(0, 0, 0, 0.4), 0 0 30px rgba(255, 215, 0, 0.5), inset 0 1px 0 rgba(255, 255, 255, 0.2)';
            });
            
            card.addEventListener('mouseleave', () => {
                card.style.boxShadow = '0 8px 32px rgba(0, 0, 0, 0.3), 0 0 1px rgba(255, 215, 0, 0.3), inset 0 1px 0 rgba(255, 255, 255, 0.1)';
            });
        });

        // Add ripple effect to buttons
        document.querySelectorAll('.btn').forEach(button => {
            button.addEventListener('click', (e) => {
                this.createRipple(e, button);
            });
        });
    }

    createRipple(event, button) {
        const ripple = document.createElement('span');
        const rect = button.getBoundingClientRect();
        const size = Math.max(rect.width, rect.height);
        const x = event.clientX - rect.left - size / 2;
        const y = event.clientY - rect.top - size / 2;
        
        ripple.style.cssText = `
            position: absolute;
            width: ${size}px;
            height: ${size}px;
            left: ${x}px;
            top: ${y}px;
            background: rgba(255, 255, 255, 0.5);
            border-radius: 50%;
            transform: scale(0);
            animation: ripple 0.6s linear;
            pointer-events: none;
        `;
        
        button.style.position = 'relative';
        button.style.overflow = 'hidden';
        button.appendChild(ripple);
        
        setTimeout(() => {
            ripple.remove();
        }, 600);
    }

    initializeTooltips() {
        // Add premium tooltips to form elements
        const tooltips = {
            'default_quality': 'Choose your default streaming quality for optimal performance',
            'max_duration': 'Set maximum session length to prevent fatigue',
            'auto_record': 'Automatically save all live sessions for later viewing',
            'enable_chat': 'Allow viewers to interact during live sessions',
            'enable_tips': 'Enable monetization through viewer tips',
            'tip_minimum': 'Set the minimum tip amount viewers can send',
            'tip_suggestions': 'Provide quick tip amount options for viewers'
        };

        Object.keys(tooltips).forEach(id => {
            const element = document.getElementById(id);
            if (element) {
                element.title = tooltips[id];
                element.style.cursor = 'help';
            }
        });
    }

    addFormInteractions() {
        // Add premium focus effects to form controls
        document.querySelectorAll('.form-control').forEach(control => {
            control.addEventListener('focus', () => {
                control.parentElement.style.transform = 'scale(1.02)';
                control.parentElement.style.transition = 'transform 0.3s ease';
            });
            
            control.addEventListener('blur', () => {
                control.parentElement.style.transform = 'scale(1)';
            });
        });

        // Add checkbox animations
        document.querySelectorAll('.form-check-input').forEach(checkbox => {
            checkbox.addEventListener('change', () => {
                if (checkbox.checked) {
                    this.showNotification('✅ Setting enabled', 'success');
                } else {
                    this.showNotification('❌ Setting disabled', 'info');
                }
            });
        });
    }

    addFormValidation() {
        const form = document.querySelector('form');
        if (form) {
            form.addEventListener('submit', (e) => {
                e.preventDefault();
                
                // Validate form
                if (this.validateForm()) {
                    this.showNotification('🎉 Settings saved successfully!', 'success');
                    // Submit form after validation
                    setTimeout(() => {
                        form.submit();
                    }, 1000);
                }
            });
        }
    }

    validateForm() {
        let isValid = true;
        const errors = [];

        // Validate max duration
        const maxDuration = document.getElementById('max_duration');
        if (maxDuration && (maxDuration.value < 1 || maxDuration.value > 24)) {
            errors.push('Max duration must be between 1 and 24 hours');
            isValid = false;
        }

        // Validate tip minimum
        const tipMinimum = document.getElementById('tip_minimum');
        if (tipMinimum && tipMinimum.value < 0.1) {
            errors.push('Minimum tip must be at least 0.1 MCCC');
            isValid = false;
        }

        // Validate reminder time
        const reminderTime = document.getElementById('reminder_time');
        if (reminderTime && (reminderTime.value < 5 || reminderTime.value > 60)) {
            errors.push('Reminder time must be between 5 and 60 minutes');
            isValid = false;
        }

        if (!isValid) {
            errors.forEach(error => {
                this.showNotification(error, 'error');
            });
        }

        return isValid;
    }

    resetSettings() {
        if (!confirm('Reset all settings to default values?')) return;
        
        // Reset all form fields to defaults
        const defaults = {
            'default_quality': 'auto',
            'max_duration': '4',
            'auto_record': false,
            'enable_chat': true,
            'enable_tips': true,
            'notify_start': true,
            'notify_reminder': true,
            'reminder_time': '15',
            'tip_minimum': '1',
            'tip_suggestions': '1,5,10,25,50',
            'enable_super_likes': true,
            'enable_virtual_gifts': true
        };

        Object.keys(defaults).forEach(key => {
            const element = document.getElementById(key);
            if (element) {
                if (element.type === 'checkbox') {
                    element.checked = defaults[key];
                } else {
                    element.value = defaults[key];
                }
            }
        });

        this.showNotification('Settings reset to defaults', 'info');
    }

    exportSettings() {
        const settings = {
            default_quality: document.getElementById('default_quality')?.value || 'auto',
            max_duration: document.getElementById('max_duration')?.value || '4',
            auto_record: document.getElementById('auto_record')?.checked || false,
            enable_chat: document.getElementById('enable_chat')?.checked || true,
            enable_tips: document.getElementById('enable_tips')?.checked || true,
            notify_start: document.getElementById('notify_start')?.checked || true,
            notify_reminder: document.getElementById('notify_reminder')?.checked || true,
            reminder_time: document.getElementById('reminder_time')?.value || '15',
            tip_minimum: document.getElementById('tip_minimum')?.value || '1',
            tip_suggestions: document.getElementById('tip_suggestions')?.value || '1,5,10,25,50',
            enable_super_likes: document.getElementById('enable_super_likes')?.checked || true,
            enable_virtual_gifts: document.getElementById('enable_virtual_gifts')?.checked || true
        };
        
        try {
            const blob = new Blob([JSON.stringify(settings, null, 2)], {type: 'application/json'});
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = 'live_session_settings.json';
            a.click();
            URL.revokeObjectURL(url);
            
            this.showNotification('Settings exported successfully', 'success');
        } catch (error) {
            console.error('Error exporting settings:', error);
            this.showNotification('Failed to export settings', 'error');
        }
    }

    importSettings() {
        const input = document.createElement('input');
        input.type = 'file';
        input.accept = '.json';
        input.onchange = (e) => {
            const file = e.target.files[0];
            if (!file) return;
            
            const reader = new FileReader();
            reader.onload = (event) => {
                try {
                    const settings = JSON.parse(event.target.result);
                    
                    // Apply settings to form
                    Object.keys(settings).forEach(key => {
                        const element = document.getElementById(key);
                        if (element) {
                            if (element.type === 'checkbox') {
                                element.checked = settings[key];
                            } else {
                                element.value = settings[key];
                            }
                        }
                    });
                    
                    this.showNotification('Settings imported successfully!', 'success');
                } catch (error) {
                    console.error('Error importing settings:', error);
                    this.showNotification('Error importing settings: ' + error.message, 'error');
                }
            };
            
            reader.onerror = () => {
                this.showNotification('Failed to read file', 'error');
            };
            
            reader.readAsText(file);
        };
        input.click();
    }

    showNotification(message, type = 'info') {
        // Create notification element
        const notification = document.createElement('div');
        notification.className = `alert alert-${type === 'error' ? 'danger' : type} alert-dismissible fade show`;
        notification.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            z-index: 1050;
            min-width: 300px;
            animation: slideIn 0.3s ease;
        `;
        notification.innerHTML = `
            ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;
        
        document.body.appendChild(notification);
        
        // Auto-remove after 5 seconds
        setTimeout(() => {
            if (notification.parentNode) {
                notification.style.animation = 'slideOut 0.3s ease';
                setTimeout(() => {
                    if (notification.parentNode) {
                        document.body.removeChild(notification);
                    }
                }, 300);
            }
        }, 5000);
        
        // Add close button functionality
        const closeBtn = notification.querySelector('.btn-close');
        if (closeBtn) {
            closeBtn.addEventListener('click', () => {
                if (notification.parentNode) {
                    document.body.removeChild(notification);
                }
            });
        }
    }
}

// Add notification animations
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

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    new LiveSessionSettings();
});
