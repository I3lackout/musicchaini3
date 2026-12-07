// LIA Claiming functionality
async function claimLIA(playlistId) {
    try {
        const response = await fetch('/playlists/' + playlistId + '/claim-lia', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCSRFToken()
            }
        });
        
        if (response.ok) {
            const result = await response.json();
            if (result.success) {
                alert('🎁 Successfully claimed LIA rewards!\nMCCC: ' + result.claimed.mccc + '\nFuel: ' + result.claimed.fuel + '\nGas: ' + result.claimed.gas);
                updateUserBalance();
            } else {
                alert('❌ Error claiming LIA: ' + result.error);
            }
        } else {
            alert('❌ Failed to claim LIA. Please try again.');
        }
    } catch (error) {
        console.error('Error claiming LIA:', error);
        alert('❌ Network error while claiming LIA.');
    }
}

function getCSRFToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute('content') : '';
}

function updateUserBalance() {
    console.log('Updating user balance...');
    // You can implement balance update logic here
    // For example, refresh the page or update specific balance elements
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', function() {
    console.log('LIA functionality loaded');
});
