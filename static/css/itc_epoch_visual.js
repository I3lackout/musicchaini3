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

function createAllocation() {
    window.location.href = '/itc-epoch/create-allocation';
}

function createEpoch() {
    window.location.href = '/itc-epoch/create-epoch';
}

function viewEpoch(epochId) {
    window.location.href = `/itc-epoch/epoch/${epochId}`;
}

// Helper function to get CSRF token
function getCsrfToken() {
    const token = document.querySelector('meta[name="csrf-token"]');
    if (token) {
        return token.getAttribute('content');
    }
    
    // Fallback for templates without meta tag
    const csrfInput = document.querySelector('input[name="csrf_token"]');
    if (csrfInput) {
        return csrfInput.value;
    }
    
    // Return empty string if no token found (will be handled by backend)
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
    
    // Create allocation button
    const createAllocBtn = document.querySelector('.create-allocation-btn');
    if (createAllocBtn) {
        createAllocBtn.addEventListener('click', createAllocation);
    }
    
    // Create epoch buttons
    const createEpochBtns = document.querySelectorAll('.create-epoch-btn');
    createEpochBtns.forEach(btn => {
        btn.addEventListener('click', createEpoch);
    });
    
    // View epoch buttons
    const viewBtns = document.querySelectorAll('.view-epoch-btn');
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
