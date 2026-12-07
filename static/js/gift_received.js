// Gift received functionality - externalized from inline scripts

function selectOption(element, optionId) {
    // Remove selected class from all options in this gift
    const giftItem = element.closest('.gift-item');
    giftItem.querySelectorAll('.redemption-option').forEach(opt => {
        opt.classList.remove('selected');
    });
    
    // Add selected class to clicked option
    element.classList.add('selected');
    
    // Set the hidden input value
    const giftId = element.closest('.gift-item').querySelector('form').id.replace('redeemForm', '');
    document.getElementById('selectedOption' + giftId).value = optionId;
    
    // Enable the redeem button
    document.getElementById('redeemBtn' + giftId).disabled = false;
}

function declineGift(giftId) {
    if (confirm('Are you sure you want to decline this gift?')) {
        const form = document.createElement('form');
        form.method = 'POST';
        form.action = '/gift/decline/' + giftId; // Use direct URL instead of url_for
        
        // Add CSRF token
        const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute('content');
        if (csrfToken) {
            const csrfInput = document.createElement('input');
            csrfInput.type = 'hidden';
            csrfInput.name = 'csrf_token';
            csrfInput.value = csrfToken;
            form.appendChild(csrfInput);
        }
        
        document.body.appendChild(form);
        form.submit();
    }
}

// Auto-select first option when page loads for better UX
document.addEventListener('DOMContentLoaded', function() {
    const firstOptions = document.querySelectorAll('.redemption-option:first-child');
    firstOptions.forEach(option => {
        const optionId = option.getAttribute('onclick')?.match(/'([^']+)'/)?.[1];
        if (optionId) {
            selectOption(option, optionId);
        }
    });
});
