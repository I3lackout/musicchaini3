// ITC Create Allocation Page JavaScript

let selectedEpoch = null;
let selectedType = null;

function selectEpoch(epochId, available) {
    selectedEpoch = {
        id: epochId,
        available: available
    };
    
    // Update hidden input
    document.getElementById('selected_epoch_id').value = epochId;
    
    // Update display
    document.getElementById('epoch_display').value = epochId;
    document.getElementById('available_itc').value = available.toFixed(8) + ' ITC';
    
    // Show allocation form
    document.getElementById('allocationForm').classList.remove('hidden-form');
    
    // Scroll to form
    document.getElementById('allocationForm').scrollIntoView({ behavior: 'smooth' });
}

function selectAllocationType(typeKey, typeName) {
    selectedType = typeKey;
    
    // Update hidden input
    document.getElementById('allocation_type').value = typeKey;
    
    // Update UI to show selection
    document.querySelectorAll('.allocation-type').forEach(el => {
        el.classList.remove('selected');
    });
    document.querySelector(`[data-type="${typeKey}"]`).classList.add('selected');
}

// Form validation
document.addEventListener('DOMContentLoaded', function() {
    const createForm = document.getElementById('createAllocationForm');
    if (createForm) {
        createForm.addEventListener('submit', function(e) {
            const amount = parseFloat(document.getElementById('amount_itc').value);
            const available = parseFloat(selectedEpoch ? selectedEpoch.available : 0);
            
            if (amount > available) {
                e.preventDefault();
                alert(`Amount (${amount} ITC) exceeds available ITC (${available.toFixed(8)} ITC)`);
                return;
            }
            
            if (!selectedType) {
                e.preventDefault();
                alert('Please select an allocation type');
                return;
            }
            
            // Show loading state
            const submitBtn = this.querySelector('button[type="submit"]');
            const originalText = submitBtn.innerHTML;
            
            submitBtn.innerHTML = '⏳ Creating Allocation...';
            submitBtn.disabled = true;
            
            // Re-enable after 5 seconds in case of error
            setTimeout(() => {
                submitBtn.innerHTML = originalText;
                submitBtn.disabled = false;
            }, 5000);
        });
    }
    
    // Auto-format amount input
    const amountInput = document.getElementById('amount_itc');
    if (amountInput) {
        amountInput.addEventListener('input', function(e) {
            const max = parseFloat(selectedEpoch ? selectedEpoch.available : 0);
            const value = parseFloat(e.target.value);
            
            if (value > max) {
                e.target.value = max.toFixed(8);
            }
        });
    }
    
    // Epoch selection buttons
    const epochBtns = document.querySelectorAll('.select-epoch-btn');
    epochBtns.forEach(btn => {
        btn.addEventListener('click', function() {
            const epochId = this.getAttribute('data-epoch-id');
            const available = parseFloat(this.getAttribute('data-available'));
            selectEpoch(epochId, available);
        });
    });
    
    // Allocation type selection
    const allocationTypes = document.querySelectorAll('.allocation-type');
    allocationTypes.forEach(type => {
        type.addEventListener('click', function() {
            const typeKey = this.getAttribute('data-type');
            const typeName = this.querySelector('h4').textContent;
            selectAllocationType(typeKey, typeName);
        });
    });
    
    console.log('ITC Create Allocation page loaded');
});
