document.addEventListener('DOMContentLoaded', function() {
    // Select the flash messages container
    var flashMessagesContainer = document.querySelector('.flashes');

    // If the container exists
    if (flashMessagesContainer) {
        // Hide the flash messages after 5 seconds
        setTimeout(function() {
            flashMessagesContainer.style.display = 'none';
        }, 5000);
    }
});