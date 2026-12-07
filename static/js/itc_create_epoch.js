// ITC Create Epoch Page JavaScript

// Helper function to format datetime for input
function formatDateTime(date) {
    return new Date(date.getTime() - date.getTimezoneOffset() * 60000)
        .toISOString()
        .slice(0, 16);
}

// Set default values for datetime inputs
document.addEventListener('DOMContentLoaded', function() {
    const now = new Date();
    const timeStartInput = document.getElementById('time_start');
    const timeEndInput = document.getElementById('time_end');
    
    // Set default start time to current time
    if (timeStartInput) {
        const localDateTime = formatDateTime(now);
        timeStartInput.value = localDateTime;
    }
    
    // Set default end time to 24 hours from now
    if (timeEndInput) {
        const endTime = new Date(now.getTime() + 24 * 60 * 60 * 1000);
        timeEndInput.value = formatDateTime(endTime);
    }
    
    // Validate that end time is after start time
    if (timeStartInput && timeEndInput) {
        timeStartInput.addEventListener('change', function() {
            const startTime = new Date(this.value);
            const endTime = new Date(timeEndInput.value);
            
            if (endTime <= startTime) {
                const newEndTime = new Date(startTime.getTime() + 24 * 60 * 60 * 1000);
                timeEndInput.value = formatDateTime(newEndTime);
            }
        });
        
        timeEndInput.addEventListener('change', function() {
            const startTime = new Date(timeStartInput.value);
            const endTime = new Date(this.value);
            
            if (endTime <= startTime) {
                alert('End time must be after start time');
                const newEndTime = new Date(startTime.getTime() + 24 * 60 * 60 * 1000);
                this.value = formatDateTime(newEndTime);
            }
        });
    }
    
    // Form submission with loading state
    const createForm = document.getElementById('createEpochForm');
    if (createForm) {
        createForm.addEventListener('submit', function(e) {
            const submitBtn = this.querySelector('button[type="submit"]');
            const originalText = submitBtn.innerHTML;
            
            submitBtn.innerHTML = '⏳ Creating Epoch...';
            submitBtn.disabled = true;
            
            // Re-enable after 5 seconds in case of error
            setTimeout(() => {
                submitBtn.innerHTML = originalText;
                submitBtn.disabled = false;
            }, 5000);
        });
    }
    
    console.log('ITC Create Epoch page loaded');
});
