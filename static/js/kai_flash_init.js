// KAI Flash Messages Initialization
window.__KAI_FLASH__ = [];

// Process flash messages from the data script tag
document.addEventListener('DOMContentLoaded', function() {
    const flashDataElement = document.getElementById('kai-flash-data');
    if (flashDataElement) {
        const flashData = flashDataElement.textContent.trim();
        if (flashData) {
            try {
                // Parse each line as a separate JSON object
                const messages = flashData.split('\n').filter(line => line.trim());
                messages.forEach(message => {
                    if (message.trim()) {
                        try {
                            window.__KAI_FLASH__.push(JSON.parse(message));
                        } catch (e) {
                            console.warn('Failed to parse flash message:', message);
                        }
                    }
                });
            } catch (e) {
                console.warn('Failed to process flash messages:', e);
            }
        }
    }
});
