// ITC Epoch Visual Dashboard JavaScript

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

function closeEpoch(epochId) {
    if (!confirm('Are you sure you want to close this epoch? This will freeze inflow and enable governance allocations.')) {
        return;
    }
    fetch(`/itc-epoch/close-epoch/${encodeURIComponent(epochId)}`, {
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

function createAllocation() {
    window.location.href = '/itc-epoch/create-allocation';
}

function createEpoch() {
    window.location.href = '/itc-epoch/create-epoch';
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
    // Process pentablocks button
    const processBtn = document.querySelector('.process-pentablocks-btn');
    if (processBtn) {
        processBtn.addEventListener('click', processPentablocks);
    }
    
    // Close epoch buttons
    const closeBtns = document.querySelectorAll('.close-epoch-btn');
    closeBtns.forEach(btn => {
        btn.addEventListener('click', function() {
            const epochId = this.getAttribute('data-epoch-id');
            closeEpoch(epochId);
        });
    });
    
    // Create allocation button (only attach JS redirect if not an anchor)
    const createAllocBtn = document.querySelector('.create-allocation-btn:not(a)');
    if (createAllocBtn) {
        createAllocBtn.addEventListener('click', createAllocation);
    }
    
    // Create epoch buttons (only attach JS redirect if not an anchor)
    const createEpochBtns = document.querySelectorAll('.create-epoch-btn:not(a)');
    createEpochBtns.forEach(btn => {
        btn.addEventListener('click', createEpoch);
    });
    
    // View epoch buttons (only attach JS redirect if not an anchor)
    const viewBtns = document.querySelectorAll('.view-epoch-btn:not(a)');
    viewBtns.forEach(btn => {
        btn.addEventListener('click', function() {
            const epochId = this.getAttribute('data-epoch-id');
            viewEpoch(epochId);
        });
    });
    
    console.log('ITC Epoch Visual Dashboard loaded');
});

// Auto-refresh every 30 seconds
setInterval(() => {
    location.reload();
}, 30000);
