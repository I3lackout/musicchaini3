// ITC Epochs Page JavaScript

function filterEpochs() {
    const statusFilter = document.getElementById('statusFilter').value.toLowerCase();
    const searchFilter = document.getElementById('searchFilter').value.toLowerCase();
    const rows = document.querySelectorAll('tbody tr');
    
    rows.forEach(row => {
        const status = row.querySelector('td:nth-child(2)')?.textContent.toLowerCase() || '';
        const epochId = row.querySelector('td:nth-child(1)')?.textContent.toLowerCase() || '';
        
        const statusMatch = !statusFilter || status.includes(statusFilter);
        const searchMatch = !searchFilter || epochId.includes(searchFilter);
        
        row.style.display = statusMatch && searchMatch ? '' : 'none';
    });
}

function clearFilters() {
    document.getElementById('statusFilter').value = '';
    document.getElementById('searchFilter').value = '';
    filterEpochs();
}

function closeEpoch(epochId) {
    if (!confirm('Are you sure you want to close this epoch? This action cannot be undone.')) {
        return;
    }
    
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

function finalizeEpoch(epochId) {
    if (!confirm('Are you sure you want to finalize this epoch? This action cannot be undone.')) {
        return;
    }
    
    fetch(`/itc-epoch/finalize-epoch/${epochId}`, {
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
        alert('❌ Error finalizing epoch');
    });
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
    // Search filter
    const searchInput = document.getElementById('searchFilter');
    if (searchInput) {
        searchInput.addEventListener('keyup', filterEpochs);
    }
    
    // Status filter
    const statusSelect = document.getElementById('statusFilter');
    if (statusSelect) {
        statusSelect.addEventListener('change', filterEpochs);
    }
    
    // Clear filters button
    const clearBtn = document.querySelector('.clear-filters-btn');
    if (clearBtn) {
        clearBtn.addEventListener('click', clearFilters);
    }
    
    // Close epoch buttons
    const closeBtns = document.querySelectorAll('.close-epoch-btn');
    closeBtns.forEach(btn => {
        btn.addEventListener('click', function() {
            const epochId = this.getAttribute('data-epoch-id');
            closeEpoch(epochId);
        });
    });
    
    // Finalize epoch buttons
    const finalizeBtns = document.querySelectorAll('.finalize-epoch-btn');
    finalizeBtns.forEach(btn => {
        btn.addEventListener('click', function() {
            const epochId = this.getAttribute('data-epoch-id');
            finalizeEpoch(epochId);
        });
    });
    
    console.log('ITC Epochs page loaded');
});
