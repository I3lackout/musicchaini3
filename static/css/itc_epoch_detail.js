// ITC Epoch Detail Page JavaScript

function closeCurrentEpoch(epochId) {
    if (confirm('Are you sure you want to close this epoch? This will freeze inflow and enable governance allocations.')) {
        fetch('/itc-epoch/close-epoch/' + epochId, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCsrfToken()
            }
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                alert(`✅ ${data.message}`);
                location.reload();
            } else {
                alert(`❌ ${data.message}`);
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('❌ Error closing epoch');
        });
    }
}

// Helper function to get CSRF token
function getCsrfToken() {
    // Try meta tag first
    const token = document.querySelector('meta[name="csrf-token"]');
    if (token) {
        return token.getAttribute('content');
    }
    
    // Try hidden input field
    const csrfInput = document.querySelector('input[name="csrf_token"]');
    if (csrfInput) {
        return csrfInput.value;
    }
    
    // Try to get from Flask's csrf_token() in page
    if (typeof window.csrfToken !== 'undefined') {
        return window.csrfToken;
    }
    
    // Return empty string if no token found
    console.warn('CSRF token not found');
    return '';
}

// Initialize event listeners
document.addEventListener('DOMContentLoaded', function() {
    // Close epoch button
    const closeBtn = document.querySelector('.close-current-epoch-btn');
    if (closeBtn) {
        closeBtn.addEventListener('click', function() {
            const epochId = this.getAttribute('data-epoch-id');
            closeCurrentEpoch(epochId);
        });
    }
    
    console.log('ITC Epoch Detail page loaded');
});
