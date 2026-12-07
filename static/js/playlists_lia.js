// LIA (Listener Incentive Algorithm) functionality for Playlists

// LIA Claiming functionality
async function claimLIA(playlistId) {
    try {
        // Find the LIA button and add loading state
        const liaButton = document.querySelector(`[onclick="claimLIA(${playlistId})"]`);
        if (liaButton) {
            liaButton.classList.add('loading');
            liaButton.disabled = true;
            const originalText = liaButton.innerHTML;
            liaButton.innerHTML = '⏳ Claiming...';
        }

        const response = await fetch(`/playlists/${playlistId}/claim-lia`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCSRFToken()
            }
        });
        
        if (response.ok) {
            const result = await response.json();
            if (result.success) {
                // Show success notification
                showLIANotification('success', '🎁 LIA Rewards Claimed!', {
                    mccc: result.claimed.mccc,
                    fuel: result.claimed.fuel,
                    gas: result.claimed.gas
                });

                // Update button to success state
                if (liaButton) {
                    liaButton.classList.remove('loading');
                    liaButton.classList.add('success');
                    liaButton.innerHTML = '✅ Claimed';
                    
                    // Reset after 3 seconds
                    setTimeout(() => {
                        liaButton.classList.remove('success');
                        liaButton.disabled = false;
                        liaButton.innerHTML = originalText;
                    }, 3000);
                }

                // Update user balance if function exists
                if (typeof updateUserBalance === 'function') {
                    updateUserBalance();
                }
            } else {
                throw new Error(result.error || 'Failed to claim LIA');
            }
        } else {
            throw new Error('Server error while claiming LIA');
        }
    } catch (error) {
        console.error('Error claiming LIA:', error);
        
        // Show error notification
        showLIANotification('error', '❌ LIA Claim Failed', {
            message: error.message
        });

        // Reset button to original state
        const liaButton = document.querySelector(`[onclick="claimLIA(${playlistId})"]`);
        if (liaButton) {
            liaButton.classList.remove('loading');
            liaButton.disabled = false;
            liaButton.innerHTML = '🎁 Claim LIA';
        }
    }
}

function getCSRFToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute('content') : '';
}

function showLIANotification(type, title, data) {
    // Create notification element
    const notification = document.createElement('div');
    notification.className = `lia-notification ${type}`;
    
    let content = `<div class="lia-notification-title">${title}</div>`;
    
    if (type === 'success' && data.mccc !== undefined) {
        content += `
            <div class="lia-notification-details">
                <div class="lia-reward-item">
                    <span class="lia-reward-icon">💰</span>
                    <span class="lia-reward-label">MCCC:</span>
                    <span class="lia-reward-value">${data.mccc}</span>
                </div>
                <div class="lia-reward-item">
                    <span class="lia-reward-icon">⛽</span>
                    <span class="lia-reward-label">Fuel:</span>
                    <span class="lia-reward-value">${data.fuel}</span>
                </div>
                <div class="lia-reward-item">
                    <span class="lia-reward-icon">🔥</span>
                    <span class="lia-reward-label">Gas:</span>
                    <span class="lia-reward-value">${data.gas}</span>
                </div>
            </div>
        `;
    } else if (type === 'error') {
        content += `<div class="lia-notification-error">${data.message}</div>`;
    }
    
    notification.innerHTML = content;
    
    // Style the notification
    Object.assign(notification.style, {
        position: 'fixed',
        top: '20px',
        right: '20px',
        background: type === 'success' 
            ? 'linear-gradient(135deg, #667eea, #764ba2)' 
            : 'linear-gradient(135deg, #dc3545, #c82333)',
        borderRadius: '12px',
        padding: '20px',
        color: '#ffffff',
        zIndex: '3000',
        maxWidth: '350px',
        boxShadow: '0 15px 35px rgba(0, 0, 0, 0.3)',
        animation: 'liaSlideIn 0.4s cubic-bezier(0.68, -0.55, 0.265, 1.55)',
        border: `2px solid ${type === 'success' ? 'rgba(102, 126, 234, 0.5)' : 'rgba(220, 53, 69, 0.5)'}`
    });

    document.body.appendChild(notification);

    // Add styles for the notification content
    const notificationStyles = `
        .lia-notification-title {
            font-weight: 700;
            font-size: 16px;
            margin-bottom: 12px;
        }
        .lia-notification-details {
            display: flex;
            flex-direction: column;
            gap: 8px;
        }
        .lia-reward-item {
            display: flex;
            align-items: center;
            gap: 8px;
            font-size: 14px;
        }
        .lia-reward-icon {
            font-size: 16px;
        }
        .lia-reward-label {
            opacity: 0.8;
        }
        .lia-reward-value {
            font-weight: 600;
            margin-left: auto;
        }
        .lia-notification-error {
            font-size: 14px;
            opacity: 0.9;
        }
        @keyframes liaSlideIn {
            from {
                transform: translateX(100%) rotateY(90deg);
                opacity: 0;
            }
            to {
                transform: translateX(0) rotateY(0);
                opacity: 1;
            }
        }
    `;

    // Add styles if not already added
    if (!document.getElementById('lia-notification-styles')) {
        const styleElement = document.createElement('style');
        styleElement.id = 'lia-notification-styles';
        styleElement.textContent = notificationStyles;
        document.head.appendChild(styleElement);
    }

    // Remove after 5 seconds
    setTimeout(() => {
        if (notification.parentNode) {
            notification.style.animation = 'liaSlideIn 0.3s ease-out reverse';
            setTimeout(() => {
                if (notification.parentNode) {
                    notification.parentNode.removeChild(notification);
                }
            }, 300);
        }
    }, 5000);
}

function updateUserBalance() {
    console.log('🔄 Updating user balance...');
    // You can implement balance update logic here
    // For example:
    // - Refresh specific balance elements
    // - Make an API call to get updated balance
    // - Update localStorage or state management
    
    // Example implementation:
    fetch('/api/user/balance')
        .then(response => response.json())
        .then(data => {
            // Update balance elements in the UI
            const balanceElements = document.querySelectorAll('.user-balance');
            balanceElements.forEach(element => {
                element.textContent = data.balance || '0';
            });
        })
        .catch(error => {
            console.error('Error updating balance:', error);
        });
}

// LIA Status checker - can be called periodically to check LIA availability
async function checkLIAStatus(playlistId) {
    try {
        const response = await fetch(`/playlists/${playlistId}/lia-status`);
        const status = await response.json();
        
        // Update LIA button state based on status
        const liaButton = document.querySelector(`[onclick="claimLIA(${playlistId})"]`);
        if (liaButton) {
            liaButton.disabled = !status.available;
            
            if (status.available) {
                liaButton.classList.add('pulse');
                liaButton.title = `LIA available: ${status.pending_rewards} MCCC pending`;
            } else {
                liaButton.classList.remove('pulse');
                liaButton.title = status.reason || 'LIA not available';
            }
        }
        
        return status;
    } catch (error) {
        console.error('Error checking LIA status:', error);
        return null;
    }
}

// Initialize LIA functionality when DOM is loaded
document.addEventListener('DOMContentLoaded', function() {
    console.log('🎁 LIA functionality loaded');
    
    // Check LIA status for all playlist cards on the page
    const playlistCards = document.querySelectorAll('.playlist-card[data-playlist-id]');
    playlistCards.forEach(card => {
        const playlistId = card.dataset.playlistId;
        if (playlistId) {
            checkLIAStatus(parseInt(playlistId));
        }
    });
    
    // Set up periodic status checks (every 30 seconds)
    setInterval(() => {
        playlistCards.forEach(card => {
            const playlistId = card.dataset.playlistId;
            if (playlistId) {
                checkLIAStatus(parseInt(playlistId));
            }
        });
    }, 30000);
});

// Export functions for global access
window.claimLIA = claimLIA;
window.checkLIAStatus = checkLIAStatus;
window.updateUserBalance = updateUserBalance;
