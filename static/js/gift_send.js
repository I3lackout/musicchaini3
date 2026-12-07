document.addEventListener('DOMContentLoaded', function() {
    const giftCards = document.querySelectorAll('.gift-type-card');
    const giftTypeInput = document.getElementById('gift_type');
    const giftOptions = document.querySelectorAll('.gift-options');
    
    // Tier-based playtime hours
    const tierHours = {
        'basic': 1,
        'premium': 3,
        'diamond': 6,
        'saphir': 12
    };
    
    giftCards.forEach(card => {
        card.addEventListener('click', function() {
            // Remove selected class from all cards
            giftCards.forEach(c => c.classList.remove('selected'));
            
            // Add selected class to clicked card
            this.classList.add('selected');
            
            // Set gift type
            const giftType = this.dataset.giftType;
            giftTypeInput.value = giftType;
            
            // Hide all options
            giftOptions.forEach(option => option.classList.remove('active'));
            
            // Show relevant options
            const relevantOptions = document.getElementById(giftType + '-options');
            if (relevantOptions) {
                relevantOptions.classList.add('active');
            }
        });
    });
    
    // Handle membership tier changes for playtime
    const membershipTierSelect = document.getElementById('membership_tier');
    const hoursInput = document.getElementById('hours');
    
    if (membershipTierSelect && hoursInput) {
        membershipTierSelect.addEventListener('change', function() {
            const selectedTier = this.value;
            const tierHoursValue = tierHours[selectedTier];
            if (tierHoursValue) {
                hoursInput.value = tierHoursValue;
            }
        });
    }
    
    // Form validation
    document.getElementById('giftForm').addEventListener('submit', function(e) {
        if (!giftTypeInput.value) {
            e.preventDefault();
            alert('Please select a gift type!');
            return false;
        }
    });
});
