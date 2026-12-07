// ITC Epoch Dashboard Page JavaScript

function closeEpoch(epochId) {
    if (confirm('Are you sure you want to close this epoch? This will freeze inflow and enable governance allocations.')) {
        fetch(`/itc-epoch/close-epoch/${epochId}`, {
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

function processPentablocks() {
    fetch('/itc-epoch/process-pentablocks', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/x-www-form-urlencoded',
            'X-CSRFToken': getCsrfToken()
        },
        body: 'hours_back=24'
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
        alert('❌ Error processing pentablocks');
    });
}

function viewEpoch(epochId) {
    window.location.href = `/itc-epoch/epoch/${encodeURIComponent(epochId)}`;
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
    // Close epoch buttons
    document.querySelectorAll('.close-epoch-btn').forEach(closeBtn => {
        closeBtn.addEventListener('click', function() {
            const epochId = this.getAttribute('data-epoch-id');
            closeEpoch(epochId);
        });
    });
    
    // Process pentablocks buttons
    document.querySelectorAll('.process-pentablocks-btn').forEach(processBtn => {
        processBtn.addEventListener('click', processPentablocks);
    });
    
    // Non-anchor epoch item clicks (anchor tags navigate natively)
    document.querySelectorAll('.epoch-item:not(a)').forEach(item => {
        item.addEventListener('click', function() {
            const epochId = this.getAttribute('data-epoch-id');
            viewEpoch(epochId);
        });
    });
    
    console.log('ITC Epoch Dashboard page loaded');
});
